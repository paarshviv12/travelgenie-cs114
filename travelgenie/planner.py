"""Greedy rule-based planner (no AI).

Used for three things:
  1. Suggesting 'ideal_picks' for each profile's expected answer (tools/build_expected.py).
  2. The offline 'mock' model, so the whole pipeline can be tested without API calls.
  3. A non-AI baseline in the report.

Each step picks the candidate that covers the most not-yet-covered interests, then the
best overall interest match, then the cheaper one, and keeps it only if the plan still
passes every code check.
"""
from . import data
from .checker import check_grounded
from .prefilter import prefilter, _must_see_hit


def greedy_plan(profile, candidates=None):
    if candidates is None:
        candidates = prefilter(profile)["rows"]
    interests = set(profile.get("interests", []))
    must_see = profile.get("must_see", [])
    avoid = profile.get("avoid", [])
    max_per_day = data.pace_rules(profile)[0]
    plan = {"days": [[] for _ in range(profile["days"])], "note": "greedy baseline"}
    used, covered = set(), set()

    def rank(e):
        tags = set(e["tags"])
        return (-(5 * _must_see_hit(e, must_see)), -len((interests - covered) & tags),
                -len(interests & tags), e["price_inr"], e["id"])

    for day in plan["days"]:
        while len(day) < max_per_day:
            added = False
            for e in sorted((c for c in candidates if c["id"] not in used), key=rank):
                if interests and not (interests & set(e["tags"])) and not _must_see_hit(e, must_see):
                    continue
                taken = {i["slot"] for i in day}
                for slot in e["slots"]:
                    if slot in avoid or slot in taken:
                        continue
                    day.append({"id": e["id"], "slot": slot})
                    chk = check_grounded(profile, plan)
                    if chk["feasible"] and chk["needs_ok"]:
                        used.add(e["id"])
                        covered.update(e["tags"])
                        added = True
                        break
                    day.pop()
                if added:
                    break
            if not added:
                break
    return plan
