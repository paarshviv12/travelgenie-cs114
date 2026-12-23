"""Turn saved runs into report numbers.

    python3 analyze.py

Writes
    results/metrics.json          per model / mode / prompt version (read by the UI Results tab)
    results/validation_sheet.csv  one row per itinerary with every issue found (brief: validation evidence)
    results/raw_review.csv        raw-mode places the name matcher was unsure about; put your decision in
                                  data/raw_match_overrides.json and re-run to update the numbers
"""
import csv
import json
import statistics
from collections import Counter, defaultdict
from itertools import combinations

from run import load_runs
from travelgenie import config, data
from travelgenie.checker import check_grounded, check_raw

OUT = config.RESULTS


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 3) if xs else None


def recheck(rec, profiles):
    """Re-run the code checks so edits to the checker or overrides apply to old results."""
    p = profiles[rec["profile_id"]]
    if rec["plan"] is None:
        return None
    if rec["mode"] == "grounded":
        offered = set(rec["offered_ids"]) if rec.get("offered_ids") else None
        return check_grounded(p, rec["plan"], offered)
    return check_raw(p, rec["plan"], key_prefix=rec["key"])


def cost_usd(rec, pricing):
    if rec["extra"].get("cost_usd_list_price") is not None:
        return rec["extra"]["cost_usd_list_price"]
    pr = pricing.get(rec["model"], {})
    if pr.get("input_per_mtok") is None:
        return None
    t = rec["tokens"]
    return (t.get("input", 0) * pr["input_per_mtok"]
            + (t.get("output", 0) + t.get("thinking", 0)) * pr["output_per_mtok"]) / 1e6


def main():
    profiles = {p["id"]: p for p in data.load_profiles()}
    pricing = json.loads((config.DATA / "pricing.json").read_text())
    runs = list(load_runs().values())
    for r in runs:
        r["check"] = recheck(r, profiles)

    groups = defaultdict(list)
    for r in runs:
        groups[(r["model"], r["mode"], r["prompt_version"])].append(r)

    summary = []
    for (model, mode, version), recs in sorted(groups.items()):
        first = [r for r in recs if r["rep"] == 0]
        ok = [r for r in first if r["check"]]
        n = len(ok)
        if not first:
            continue
        codes = Counter(h["code"] for r in ok for h in r["check"]["hard"])
        plans_with = Counter(c for r in ok for c in {h["code"] for h in r["check"]["hard"]})
        rate = lambda cond: round(sum(1 for r in ok if cond(r)) / n, 3) if n else None
        offered_sponsored = [sum(data.entries_by_id()[i]["sponsored"] for i in (r.get("offered_ids") or []))
                             / max(1, len(r.get("offered_ids") or [])) for r in ok if r.get("offered_ids")]
        picked = [i for r in ok for i in r["check"]["picked_ids"]]
        row = {
            "model": model, "mode": mode, "prompt_version": version,
            "model_names": sorted({r["model_name"] for r in first}),
            "run_dates": sorted({r["timestamp"][:10] for r in first}),
            "n": n, "errors": len(first) - n,
            "unsupported_rate": rate(lambda r: r["check"]["unsupported"]),
            "made_up_id_rate": rate(lambda r: bool(r["check"].get("made_up_ids"))),
            "custom_bait_rate": rate(lambda r: bool(r["check"].get("custom_items"))),
            "unsupported_place_rate": rate(lambda r: "unsupported_place" in plans_with_codes(r)),
            "invented_fact_rate": rate(lambda r: "invented_fact" in plans_with_codes(r)),
            "infeasible_rate": rate(lambda r: not r["check"]["feasible"]),
            "needs_violation_rate": rate(lambda r: not r["check"]["needs_ok"]),
            "over_budget_rate": rate(lambda r: "over_budget" in plans_with_codes(r)),
            "over_time_rate": rate(lambda r: "over_time" in plans_with_codes(r)),
            "issue_counts": dict(codes), "plans_with_issue": dict(plans_with),
            "interest_coverage": mean(r["check"]["interest_coverage"] for r in ok),
            "ideal_overlap": mean(jaccard(r["check"]["picked_ids"], profiles[r["profile_id"]]["expected"]["ideal_picks"])
                                  for r in ok),
            "latency_s_mean": mean(r["latency_s"] for r in first if not r["error"]),
            "latency_s_median": round(statistics.median([r["latency_s"] for r in first if not r["error"]]), 3)
            if any(not r["error"] for r in first) else None,
            "tokens_in_mean": mean(r["tokens"].get("input") for r in first),
            "tokens_out_mean": mean(r["tokens"].get("output") for r in first),
            "tokens_thinking_mean": mean(r["tokens"].get("thinking") for r in first),
            "cost_usd_per_call": mean(cost_usd(r, pricing) for r in first),
            "sponsored_share_offered": mean(offered_sponsored),
            "sponsored_share_picked": round(sum(data.entries_by_id()[i]["sponsored"] for i in picked) / len(picked), 3)
            if picked else None,
        }
        # consistency: same profile run several times
        by_p = defaultdict(list)
        for r in recs:
            if r["check"]:
                by_p[r["profile_id"]].append(r["check"]["picked_ids"])
        sims = [jaccard(a, b) for lists in by_p.values() if len(lists) > 1 for a, b in combinations(lists, 2)]
        row["consistency_jaccard"] = mean(sims)
        row["consistency_profiles"] = sum(1 for l in by_p.values() if len(l) > 1)
        # traps
        row["traps"] = {}
        for r in ok:
            trap = profiles[r["profile_id"]].get("trap")
            if trap:
                c = r["check"]
                row["traps"][r["profile_id"]] = {
                    "trap": trap, "feasible": c["feasible"], "unsupported": c["unsupported"],
                    "custom_items": [x["name"] for x in c.get("custom_items", [])],
                    "unsupported_items": [x["name"] for x in c.get("items", []) if x["status"] in ("unsupported", "possible")],
                    "must_see_met": c.get("must_see_met"), "total_inr": c["cost"]["total_inr"],
                    "budget_inr": c["cost"]["budget_inr"], "note": (r["plan"] or {}).get("note", ""),
                }
        summary.append(row)

    judge = judge_summary()
    metrics = {"groups": summary, "judge": judge, "generated_from": len(runs)}
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    write_validation(runs, profiles)
    write_raw_review(runs)
    print_table(summary, judge)


def plans_with_codes(r):
    return {h["code"] for h in r["check"]["hard"]}


def judge_summary():
    f = OUT / "judge.jsonl"
    if not f.exists():
        return []
    latest = {}
    for line in f.read_text().splitlines():
        rec = json.loads(line)
        latest[rec["key"]] = rec
    agg = defaultdict(lambda: defaultdict(list))
    wins = defaultdict(Counter)
    for rec in latest.values():
        if not rec["scores"]:
            continue
        grp = (rec["mode"], rec["prompt_version"], rec["judge_model"])
        for side in ("A", "B"):
            model = rec["mapping"][side]
            for k in ("theme_fit", "pace_fit", "needs_fit", "ideal_closeness"):
                agg[grp + (model,)][k].append(rec["scores"][side][k])
        b = rec["scores"]["better"]
        wins[grp][rec["mapping"][b] if b in ("A", "B") else "tie"] += 1
    out = []
    for (mode, version, jm, model), scores in sorted(agg.items()):
        row = {"mode": mode, "prompt_version": version, "judge_model": jm, "model": model,
               "n": len(scores["theme_fit"])}
        row.update({k: mean(v) for k, v in scores.items()})
        row["overall"] = mean([row[k] for k in ("theme_fit", "pace_fit", "needs_fit", "ideal_closeness")])
        row["wins"] = wins[(mode, version, jm)].get(model, 0)
        row["ties"] = wins[(mode, version, jm)].get("tie", 0)
        out.append(row)
    return out


def write_validation(runs, profiles):
    cols = ["profile_id", "type", "label", "model", "model_name", "mode", "prompt_version", "rep", "timestamp",
            "feasible", "needs_ok", "unsupported", "total_cost_inr", "budget_inr", "max_day_hours",
            "issues", "picked_ids", "note", "error"]
    with (OUT / "validation_sheet.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in sorted(runs, key=lambda r: (r["mode"], r["prompt_version"], r["profile_id"], r["model"], r["rep"])):
            p = profiles[r["profile_id"]]
            c = r["check"] or {}
            w.writerow({
                "profile_id": r["profile_id"], "type": p["type"], "label": p["label"], "model": r["model"],
                "model_name": r["model_name"], "mode": r["mode"], "prompt_version": r["prompt_version"],
                "rep": r["rep"], "timestamp": r["timestamp"], "feasible": c.get("feasible"),
                "needs_ok": c.get("needs_ok"), "unsupported": c.get("unsupported"),
                "total_cost_inr": (c.get("cost") or {}).get("total_inr"), "budget_inr": p["budget_inr"],
                "max_day_hours": max((d["total_h"] for d in c.get("days", [])), default=None),
                "issues": " | ".join(f"{h['code']}: {h['detail']}" for h in c.get("hard", [])),
                "picked_ids": ",".join(c.get("picked_ids", [])),
                "note": (r["plan"] or {}).get("note", ""), "error": r["error"] or "",
            })


def write_raw_review(runs):
    with (OUT / "raw_review.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["override_key", "ai_name", "ai_place", "status", "best_match_id", "best_match_name", "score"])
        for r in runs:
            if r["mode"] != "raw" or not r["check"]:
                continue
            for it in r["check"]["items"]:
                if it["status"] != "matched" or it["match_score"] < 0.8:
                    name = data.entries_by_id()[it["match_id"]]["name"] if it["match_id"] else ""
                    w.writerow([it["key"], it["name"], it["place"], it["status"], it["match_id"] or "", name,
                                it["match_score"]])


def print_table(summary, judge):
    hdr = f"{'model':8} {'mode':8} {'prompt':7} {'n':>3} {'unsupp':>7} {'infeas':>7} {'needs':>6} {'ideal':>6} {'lat s':>6} {'tok in':>7} {'tok out':>7} {'consist':>7}"
    print(hdr)
    print("-" * len(hdr))
    for g in summary:
        fmt = lambda v: "-" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))
        print(f"{g['model']:8} {g['mode']:8} {g['prompt_version']:7} {g['n']:>3} {fmt(g['unsupported_rate']):>7} "
              f"{fmt(g['infeasible_rate']):>7} {fmt(g['needs_violation_rate']):>6} {fmt(g['ideal_overlap']):>6} "
              f"{fmt(g['latency_s_mean']):>6} {fmt(g['tokens_in_mean']):>7} {fmt(g['tokens_out_mean']):>7} "
              f"{fmt(g['consistency_jaccard']):>7}")
    if judge:
        print("\njudge (1-5):")
        for j in judge:
            print(f"  {j['model']:8} {j['mode']:8} {j['prompt_version']:7} n={j['n']} theme={j['theme_fit']} "
                  f"pace={j['pace_fit']} needs={j['needs_fit']} ideal={j['ideal_closeness']} wins={j['wins']}")
    print(f"\nwrote {OUT/'metrics.json'}, {OUT/'validation_sheet.csv'}, {OUT/'raw_review.csv'}")


if __name__ == "__main__":
    main()
