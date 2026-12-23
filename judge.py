"""One blind judging pass: Claude Opus scores 'experience fit' for two models' plans.

    python3 judge.py --models haiku,gemini --mode grounded --prompt v3
    python3 judge.py --models mock-a,mock-b --judge mock      # offline test

Models are shown as A and B; the order is shuffled per customer (seeded, so it is
reproducible) and the mapping is saved next to the scores in results/judge.jsonl.
Budget/time/needs facts come from the code checks and are passed in, not re-judged.
"""
import argparse
import datetime as dt
import json
import random
from concurrent.futures import ThreadPoolExecutor

from run import load_runs
from travelgenie import config, data
from travelgenie.engine import render
from travelgenie.models import MockClient, make_client
from travelgenie.prompts import JUDGE_SCHEMA, build_judge

JUDGE_OUT = config.RESULTS / "judge.jsonl"


def plan_text(profile, rec):
    view = render(profile, rec["plan"], rec["mode"])
    lines = []
    for n, day in enumerate(view["days"], 1):
        parts = [f"{r['slot']}: {r['name']} ({r['place']}, {r['duration_h']} h)" for r in day]
        lines.append(f"Day {n}: " + ("; ".join(parts) or "nothing planned"))
    if view["note"]:
        lines.append(f"Planner note: {view['note']}")
    return "\n".join(lines)


def check_text(rec):
    c = rec["check"]
    issues = "; ".join(f"{h['code']}: {h['detail']}" for h in c["hard"][:8]) or "none"
    return (f"feasible={c['feasible']}, needs_ok={c['needs_ok']}, unsupported_items={c['unsupported']}, "
            f"total cost INR {c['cost']['total_inr']} of {c['cost']['budget_inr']}; issues: {issues}")


def ideal_text(profile):
    by_id = data.entries_by_id()
    return "; ".join(f"{i} {by_id[i]['name']}" for i in profile["expected"]["ideal_picks"]) or "none"


class MockJudge(MockClient):
    def generate(self, system, user, schema):
        rnd = random.Random(user)
        side = lambda: {k: rnd.randint(2, 5) for k in ("theme_fit", "pace_fit", "needs_fit", "ideal_closeness")}
        a, b = side(), side()
        for s in (a, b):
            s["reasons"] = {k: "mock" for k in ("theme_fit", "pace_fit", "needs_fit", "ideal_closeness")}
        parsed = {"A": a, "B": b, "better": rnd.choice(["A", "B", "tie"])}
        return {"text": json.dumps(parsed), "parsed": parsed, "model_name": "mock-judge", "latency_s": 0.1,
                "tokens": {}, "error": None, "settings": {}, "extra": {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="haiku,gemini")
    ap.add_argument("--mode", default="grounded", choices=["grounded", "raw"])
    ap.add_argument("--prompt", default="v3")
    ap.add_argument("--workers", type=int, default=1, help="parallel judge calls")
    ap.add_argument("--judge", default="judge", help="'judge' (Claude Opus via Claude Code) or 'mock'")
    args = ap.parse_args()
    m1, m2 = args.models.split(",")
    version = args.prompt if args.mode == "grounded" else "raw_v1"
    runs = load_runs()
    done = {}
    if JUDGE_OUT.exists():
        for line in JUDGE_OUT.read_text().splitlines():
            r = json.loads(line)
            done[r["key"]] = r
    client = MockJudge("mock-judge") if args.judge == "mock" else make_client("judge")
    jobs = []
    for p in data.load_profiles():
        key = f"{client.name}|{m1},{m2}|{args.mode}|{version}|{p['id']}"
        if key in done and not done[key].get("error"):
            continue
        r1 = runs.get(f"{m1}|{args.mode}|{version}|{p['id']}|0")
        r2 = runs.get(f"{m2}|{args.mode}|{version}|{p['id']}|0")
        if not (r1 and r2 and r1["check"] and r2["check"]):
            print(f"{p['id']}: missing results, skipped")
            continue
        pair = [(m1, r1), (m2, r2)]
        random.Random(f"blind-{p['id']}").shuffle(pair)
        mapping = {"A": pair[0][0], "B": pair[1][0]}
        prompt = build_judge(p, plan_text(p, pair[0][1]), check_text(pair[0][1]),
                             plan_text(p, pair[1][1]), check_text(pair[1][1]), ideal_text(p))
        jobs.append((key, p, mapping, prompt))
    print(f"{len(jobs)} customers to judge with {args.workers} worker(s)")

    def judge_one(job):
        key, p, mapping, prompt = job
        out = client.generate(prompt["system"], prompt["user"], JUDGE_SCHEMA)
        return {"key": key, "profile_id": p["id"], "mode": args.mode, "prompt_version": version,
                "mapping": mapping, "judge_model": out["model_name"], "scores": out["parsed"],
                "error": out["error"], "latency_s": out["latency_s"], "tokens": out["tokens"],
                "timestamp": dt.datetime.now().isoformat(timespec="seconds")}

    with ThreadPoolExecutor(max_workers=args.workers) as pool, JUDGE_OUT.open("a") as f:
        for rec in pool.map(judge_one, jobs):
            f.write(json.dumps(rec) + "\n")
            f.flush()
            better = rec["scores"]["better"] if rec["scores"] else "?"
            print(f"{rec['profile_id']}: A={rec['mapping']['A']} B={rec['mapping']['B']} better={better} {rec['error'] or ''}", flush=True)

if __name__ == "__main__":
    main()
