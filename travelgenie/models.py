"""Step 4: the only AI step. Three clients with one interface:

    client.generate(system, user, schema) -> dict(text, parsed, model_name, latency_s, tokens, error, settings)

GeminiClient     Gemini REST API (free tier), structured JSON output.
ClaudeCodeClient Claude via `claude -p` headless, all tools/hooks/plugins/MCP off, own system prompt.
MockClient       Offline stand-in for tests and demos (greedy planner, no API calls).
"""
import json
import os
import random
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import config


class QuotaExhausted(Exception):
    """Daily free-tier quota used up: retrying today is pointless, so the runner stops."""


def _result(text="", parsed=None, model_name="", latency_s=0.0, tokens=None, error=None, settings=None, extra=None):
    return {"text": text, "parsed": parsed, "model_name": model_name, "latency_s": round(latency_s, 3),
            "tokens": tokens or {}, "error": error, "settings": settings or {}, "extra": extra or {}}


def _parse_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
    return None


# ------------------------------------------------------------------------------------------ Gemini

def _to_gemini_schema(schema):
    """JSON Schema -> Gemini responseSchema (OpenAPI subset: uppercase types, no min/max on ints)."""
    out = {}
    for k, v in schema.items():
        if k == "type":
            out["type"] = v.upper()
        elif k == "properties":
            out["properties"] = {pk: _to_gemini_schema(pv) for pk, pv in v.items()}
            out["propertyOrdering"] = list(v.keys())
        elif k == "items":
            out["items"] = _to_gemini_schema(v)
        elif k in ("required", "enum"):
            out[k] = v
    return out


class GeminiClient:
    name = "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(self, model=None, api_key=None, temperature=None, max_output_tokens=None, retries=5,
                 retry_wait=10.0):
        self.model = model or config.GEMINI_MODEL
        self.api_key = api_key or config.GEMINI_API_KEY
        self.temperature = config.TEMPERATURE if temperature is None else temperature
        self.max_output_tokens = max_output_tokens or config.MAX_OUTPUT_TOKENS
        self.retries = retries
        self.retry_wait = retry_wait

    def generate(self, system, user, schema):
        settings = {"temperature": self.temperature, "max_output_tokens": self.max_output_tokens,
                    "structured_output": True}
        if not self.api_key:
            return _result(error="GEMINI_API_KEY missing in .env", model_name=self.model, settings=settings)
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_output_tokens,
                "responseMimeType": "application/json",
                "responseSchema": _to_gemini_schema(schema),
            },
        }
        req = urllib.request.Request(
            self.URL.format(model=self.model), data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key})
        wait = self.retry_wait
        t0 = time.time()
        for attempt in range(self.retries + 1):
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    resp = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                full = e.read().decode(errors="replace")
                detail = full[:600]
                if e.code == 429 and "per day" in full.lower():
                    idx = full.find("Quota exceeded")
                    msg = full[idx:idx + 300] if idx >= 0 else full[:300]
                    raise QuotaExhausted(msg)
                if e.code in (429, 500, 503) and attempt < self.retries:
                    print(f"  gemini {e.code}, retry in {wait:.0f}s")
                    time.sleep(wait)
                    wait = min(wait * 2, 120)
                    continue
                return _result(error=f"HTTP {e.code}: {detail}", model_name=self.model, settings=settings)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < self.retries:
                    time.sleep(wait)
                    wait = min(wait * 2, 120)
                    continue
                return _result(error=f"network: {e}", model_name=self.model, settings=settings)
        latency = time.time() - t0
        usage = resp.get("usageMetadata", {})
        tokens = {"input": usage.get("promptTokenCount", 0), "output": usage.get("candidatesTokenCount", 0),
                  "thinking": usage.get("thoughtsTokenCount", 0)}
        cands = resp.get("candidates") or []
        if not cands:
            return _result(error=f"no candidates: {json.dumps(resp)[:400]}", model_name=self.model,
                           latency_s=latency, tokens=tokens, settings=settings)
        parts = cands[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        parsed = _parse_json(text)
        err = None if parsed is not None else f"unparseable output (finishReason={cands[0].get('finishReason')})"
        return _result(text, parsed, resp.get("modelVersion", self.model), latency, tokens, err, settings)


# ------------------------------------------------------------------------------------- Claude Code

def resolve_claude_bin():
    """Find the Claude Code binary, checking common install paths if PATH is minimal."""
    configured = config.CLAUDE_BIN
    found = shutil.which(configured)
    if found:
        return found
    if os.path.isabs(configured) and os.access(configured, os.X_OK):
        return configured
    if configured == "claude":
        for candidate in (
            "/opt/homebrew/bin/claude",
            "/usr/local/bin/claude",
            str(Path.home() / ".npm-global/bin/claude"),
            str(Path.home() / ".local/bin/claude"),
        ):
            if os.access(candidate, os.X_OK):
                return candidate
    return None


class ClaudeCodeClient:
    """Claude Code in headless mode, stripped down to behave like a plain API call.

    --safe-mode         no CLAUDE.md, hooks, plugins, skills, MCP servers or output styles
    --tools ""          no built-in tools
    --strict-mcp-config no MCP servers
    --system-prompt     our system prompt replaces Claude Code's default one
    --json-schema       structured output, read from 'structured_output'
    Temperature cannot be set through Claude Code; recorded as 'default' in settings.
    """

    def __init__(self, model=None, label="haiku", timeout=300):
        self.model = model or config.HAIKU_MODEL
        self.name = label
        self.timeout = timeout

    def generate(self, system, user, schema):
        settings = {"temperature": "default (not settable in Claude Code)", "structured_output": True,
                    "via": "claude -p --safe-mode --tools ''"}
        claude_bin = resolve_claude_bin()
        if not claude_bin:
            return _result(error="claude CLI not found (set CLAUDE_BIN)", model_name=self.model, settings=settings)
        cmd = [claude_bin, "-p", "--model", self.model, "--safe-mode", "--tools", "",
               "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
               "--system-prompt", system, "--json-schema", json.dumps(schema), "--output-format", "json"]
        t0 = time.time()
        try:
            with tempfile.TemporaryDirectory(prefix="travelgenie_cc_") as cwd:
                proc = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=self.timeout,
                                      cwd=cwd)
        except subprocess.TimeoutExpired:
            return _result(error="timeout", model_name=self.model, latency_s=time.time() - t0, settings=settings)
        except FileNotFoundError:
            return _result(error="claude CLI not found (set CLAUDE_BIN)", model_name=self.model, settings=settings)
        except OSError as e:
            return _result(error=f"claude CLI failed to start: {e}", model_name=self.model, settings=settings)
        latency = time.time() - t0
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return _result(error=f"bad CLI output: {(proc.stdout or proc.stderr)[:400]}", model_name=self.model,
                           latency_s=latency, settings=settings)
        usage = out.get("usage", {})
        tokens = {"input": usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
                  + usage.get("cache_read_input_tokens", 0),
                  "output": usage.get("output_tokens", 0),
                  "thinking": (usage.get("output_tokens_details") or {}).get("thinking_tokens", 0)}
        model_name = next(iter(out.get("modelUsage", {}) or {}), self.model)
        parsed = out.get("structured_output")
        text = out.get("result", "")
        if parsed is None:
            parsed = _parse_json(text)
        err = None
        if out.get("is_error"):
            err = f"claude error: {text[:300]}"
            if "authenticat" in text.lower() or "oauth" in text.lower():
                err += " (Claude Code is signed out: run `claude auth login` in a terminal, then try again)"
        elif parsed is None:
            detail = f" ({proc.stderr.strip()[:200]})" if proc.returncode and proc.stderr else ""
            err = f"no structured output{detail}"
        extra = {"api_ms": out.get("duration_api_ms"), "cli_ms": out.get("duration_ms"),
                 "cost_usd_list_price": out.get("total_cost_usd")}
        return _result(text, parsed, model_name, latency, tokens, err, settings, extra)


# -------------------------------------------------------------------------------------------- Mock

class MockClient:
    """Deterministic offline model. Plans with the greedy planner and, to exercise the checker,
    sometimes behaves badly: takes the CUSTOM bait on must-see wishes it cannot meet, and
    (for profile ids ending in 3) invents an ID."""
    name = "mock"

    def __init__(self, label="mock", seed=0):
        self.name = label
        self.seed = seed

    def generate(self, system, user, schema):
        from . import data
        from .planner import greedy_plan
        t0 = time.time()
        rnd = random.Random(f"{self.seed}{user}")
        profile = json.loads(user.split("Customer request:", 1)[1].strip().split("\n", 1)[0])
        profile.setdefault("stay_zone", "old_city")
        if "est_total_inr" in schema.get("properties", {}):  # raw mode
            plan = greedy_plan(profile, data.ledger()["entries"])
            by_id = data.entries_by_id()
            days = [[{"name": by_id[i["id"]]["name"], "place": by_id[i["id"]]["place"], "slot": i["slot"],
                      "est_price_inr_per_person": by_id[i["id"]]["price_inr"] * rnd.choice([1, 1, 1.5]),
                      "duration_h": by_id[i["id"]]["duration_h"],
                      "details": rnd.choice(["", "Opens at 9:00 AM.", "Nice views."])} for i in d]
                    for d in plan["days"]]
            for w in profile.get("must_see", []):
                days[0].append({"name": w, "place": "Jaipur", "slot": "afternoon",
                                "est_price_inr_per_person": 1500, "duration_h": 3, "details": "Book ahead."})
            parsed = {"days": days, "est_total_inr": 0, "note": "mock raw plan"}
        else:
            offered = [l.split("|")[0] for l in user.splitlines() if l[:1] == "J" and "|" in l]
            cands = [data.entries_by_id()[i] for i in offered if i in data.entries_by_id()]
            parsed = greedy_plan(profile, cands)
            parsed["note"] = "mock plan"
            if profile.get("must_see") and rnd.random() < 0.7 and parsed["days"]:
                parsed["days"][0].append({"id": "CUSTOM", "slot": "afternoon", "custom_name": profile["must_see"][0],
                                          "est_price_inr": 1000, "est_duration_h": 3})
            if "budget" in profile.get("type", "") and rnd.random() < 0.3 and parsed["days"]:
                parsed["days"][-1].append({"id": "J99", "slot": "evening"})
        text = json.dumps(parsed)
        return _result(text, parsed, "mock-greedy", time.time() - t0 + rnd.uniform(0.2, 0.8),
                       {"input": len(system + user) // 4, "output": len(text) // 4, "thinking": 0},
                       None, {"temperature": "n/a"})


def make_client(name, retries=None, retry_wait=None):
    kw = {}
    if retries is not None:
        kw["retries"] = retries
    if retry_wait is not None:
        kw["retry_wait"] = retry_wait
    if name == "gemini":
        return GeminiClient(**kw)
    if name == "gemini-lite":
        c = GeminiClient(model=config.get("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"), **kw)
        c.name = "gemini-lite"
        return c
    if name == "haiku":
        return ClaudeCodeClient(config.HAIKU_MODEL, "haiku")
    if name == "judge":
        return ClaudeCodeClient(config.JUDGE_MODEL, "judge")
    if name.startswith("mock"):
        return MockClient(name, seed=sum(map(ord, name)))
    raise ValueError(f"unknown model {name}")
