"""Run customers through the pipeline and save every result as it arrives.

Examples
    python3 run.py --models mock-a,mock-b                       # offline test, no API calls
    python3 run.py --models haiku,gemini --mode grounded --prompt v3
    python3 run.py --models haiku,gemini --mode raw --profiles first10
    python3 run.py --models haiku,gemini --prompt v3 --profiles P01,P07,P13,P19,P25 --repeat 3   # consistency

Results go to results/runs.jsonl (one JSON per line). Re-running skips anything already
done without error, so a crash or a used-up quota never costs a rerun. Both models get the
same customer at the same moment (run in parallel).
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from travelgenie import config, data
from travelgenie.engine import run_one
from travelgenie.models import QuotaExhausted, make_client

RUNS = config.RESULTS / "runs.jsonl"


def load_runs(folder=None):
    """Latest record per key, across results/runs*.jsonl (parallel jobs each write their own file)."""
    out = {}
    for path in sorted((folder or config.RESULTS).glob("runs*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                old = out.get(rec["key"])
                if old is None or rec["timestamp"] >= old["timestamp"]:
                    out[rec["key"]] = rec
    return out


def pick_profiles(spec):
    profiles = data.load_profiles()
    if spec == "all":
        return profiles
    if spec.startswith("first"):
        return profiles[: int(spec[5:])]
    wanted = spec.split(",")
    return [p for p in profiles if p["id"] in wanted]


def short(rec):
    if rec["error"]:
        return f"ERROR {rec['error'][:80]}"
    c = rec["check"]
    flags = []
    flags.append("feasible" if c["feasible"] else "INFEASIBLE")
    if not c["needs_ok"]:
        flags.append("NEEDS")
    if c["unsupported"]:
        flags.append("UNSUPPORTED")
    codes = sorted({h["code"] for h in c["hard"]})
    return f"{' '.join(flags):32} {rec['latency_s']:6.1f}s  {','.join(codes)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="haiku,gemini")
    ap.add_argument("--mode", default="grounded", choices=["grounded", "raw"])
    ap.add_argument("--prompt", default="v3", choices=["v1", "v2", "v3"])
    ap.add_argument("--profiles", default="all", help="all | firstN | P01,P02")
    ap.add_argument("--repeat", type=int, default=1, help="runs per customer (reps 0..N-1)")
    ap.add_argument("--reps", default=None, help="explicit rep numbers, e.g. 1,2 (overrides --repeat)")
    ap.add_argument("--workers", type=int, default=1, help="parallel calls (use >1 for Claude only; Gemini free tier is rate-limited)")
    ap.add_argument("--out", default="runs.jsonl", help="file name in results/ (use a different one per parallel job)")
    ap.add_argument("--delay", type=float, default=config.CALL_DELAY_S, help="seconds between customers")
    ap.add_argument("--redo", action="store_true", help="ignore saved results and run again")
    args = ap.parse_args()

    clients = [make_client(m) for m in args.models.split(",")]
    done = load_runs()
    config.RESULTS.mkdir(exist_ok=True)
    version = args.prompt if args.mode == "grounded" else "raw_v1"
    todo = []
    reps = [int(r) for r in args.reps.split(",")] if args.reps else list(range(args.repeat))
    out_path = config.RESULTS / args.out
    for p in pick_profiles(args.profiles):
        for rep in reps:
            pending = [c for c in clients
                       if args.redo or done.get(f"{c.name}|{args.mode}|{version}|{p['id']}|{rep}", {}).get("error", "x") is not None]
            if pending:
                todo.append((p, rep, pending))
    print(f"{len(todo)} customer runs to do ({args.mode}, {version}); results -> {out_path}")
    if args.workers > 1:
        return run_parallel(todo, args, out_path)
    with ThreadPoolExecutor(max_workers=len(clients)) as pool, out_path.open("a") as f:
        for n, (p, rep, pending) in enumerate(todo, 1):
            futures = [pool.submit(run_one, p, c, args.mode, args.prompt, rep) for c in pending]
            for fut in futures:
                try:
                    rec = fut.result()
                except QuotaExhausted as e:
                    print(f"STOPPED: daily quota used up. Re-run the same command after the reset.\n  {e}")
                    return 2
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                print(f"[{n}/{len(todo)}] {p['id']} r{rep} {rec['model']:7} {short(rec)}")
            if n < len(todo) and not all(c.name.startswith("mock") for c in pending):
                time.sleep(args.delay)


def run_parallel(todo, args, out_path):
    """Every (customer, rep, model) call in a pool of N workers; one writer, so lines never interleave."""
    tasks = [(p, rep, c) for p, rep, pending in todo for c in pending]
    total = len(tasks)
    with ThreadPoolExecutor(max_workers=args.workers) as pool, out_path.open("a") as f:
        futures = {pool.submit(run_one, p, c, args.mode, args.prompt, rep): (p, rep) for p, rep, c in tasks}
        for n, fut in enumerate(as_completed(futures), 1):
            p, rep = futures[fut]
            try:
                rec = fut.result()
            except QuotaExhausted as e:
                print(f"STOPPED: daily quota used up. Re-run the same command after the reset.\n  {e}")
                for other in futures:
                    other.cancel()
                return 2
            except Exception as e:  # keep going; the run is retried next time
                print(f"[{n}/{total}] {p['id']} r{rep} crashed: {e}")
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{n}/{total}] {p['id']} r{rep} {rec['model']:7} {short(rec)}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
