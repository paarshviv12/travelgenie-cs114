"""Local web server (Python standard library only).

    python3 server.py            # then open http://localhost:8765

/        the TravelGenie website (site/): replays saved results, and plans live through /api/plan
/lab     the engine's plain lab view (ui/index.html)
Live plans are saved to results/live.jsonl. After new runs: python3 analyze.py && python3 tools/build_site_data.py
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from run import load_runs
from travelgenie import config, data
from travelgenie.engine import render, run_one
from travelgenie.models import QuotaExhausted, make_client, resolve_claude_bin

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 8765))
LIVE = config.RESULTS / "live.jsonl"
SITE = (config.ROOT / "site").resolve()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css",
         ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".png": "image/png", ".json": "application/json"}


def with_view(rec, profile):
    rec = dict(rec)
    rec["view"] = render(profile, rec.get("plan"), rec["mode"])
    rec.pop("output_text", None)
    return rec


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/lab", "/lab/"):  # the engine's plain lab view
            return self._send(200, (config.UI / "index.html").read_bytes(), "text/html; charset=utf-8")
        if not path.startswith("/api/"):  # the website
            return self._static(path)
        if path == "/api/bootstrap":
            has_gemini = bool(config.GEMINI_API_KEY)
            has_haiku = resolve_claude_bin() is not None
            return self._send(200, {
                "ledger": data.ledger(), "travel": data.travel(), "profiles": data.load_profiles(),
                "live_models": {"gemini": has_gemini, "gemini-lite": has_gemini,
                                "haiku": has_haiku, "mock": True},
                "pace_rules": data.PACE_RULES,
            })
        if path == "/api/runs":
            profiles = {p["id"]: p for p in data.load_profiles()}
            out = [with_view(r, profiles[r["profile_id"]]) for r in load_runs().values()
                   if r["profile_id"] in profiles]
            return self._send(200, out)
        if path == "/api/metrics":
            f = config.RESULTS / "metrics.json"
            return self._send(200, json.loads(f.read_text()) if f.exists() else {"groups": [], "judge": []})
        self._send(404, {"error": "not found"})

    def _static(self, path):
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        f = (SITE / rel).resolve()
        if SITE not in f.parents and f != SITE or not f.is_file():  # stay inside site/
            return self._send(404, {"error": "not found"})
        return self._send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

    def do_POST(self):
        if self.path != "/api/plan":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError) as e:
            return self._send(400, {"error": f"invalid request body: {e}"})
        profile = body.get("profile") if isinstance(body, dict) else None
        if not isinstance(profile, dict):
            return self._send(400, {"error": "missing or invalid profile"})
        profile.setdefault("stay_zone", "old_city")
        profile.setdefault("expected", {"ideal_picks": []})
        try:
            client = make_client(body.get("model", "mock"), retries=1, retry_wait=2.0)
            rec = run_one(profile, client, body.get("mode", "grounded"), body.get("prompt", "v3"))
        except QuotaExhausted as e:
            return self._send(429, {"error": f"Gemini daily quota exhausted: {e}"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:  # show the error in the UI instead of crashing the server
            return self._send(500, {"error": str(e)})
        rec["live"] = True
        if not rec.get("error"):
            config.RESULTS.mkdir(exist_ok=True)
            with LIVE.open("a") as f:
                f.write(json.dumps({**rec, "profile": profile}, ensure_ascii=False) + "\n")
        self._send(200, with_view(rec, profile))


if __name__ == "__main__":
    print(f"TravelGenie UI on http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
