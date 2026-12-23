"""Fill the 'expected' block of every profile in data/profiles.json.

must_include / must_avoid / budget_cap_inr / max_per_day / needs come straight from the profile.
ideal_picks comes from the greedy planner the first time; after that, hand edits are kept
unless you pass --reset.

    python3 tools/build_expected.py           # fill missing ideal_picks only
    python3 tools/build_expected.py --reset   # recompute all ideal_picks
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from travelgenie import data  # noqa: E402
from travelgenie.config import DATA  # noqa: E402
from travelgenie.planner import greedy_plan  # noqa: E402
from travelgenie.checker import check_grounded  # noqa: E402

reset = "--reset" in sys.argv
path = DATA / "profiles.json"
doc = json.loads(path.read_text())
for p in doc["profiles"]:
    old = p.get("expected", {})
    exp = {
        "must_include": p["interests"],
        "must_avoid": p.get("avoid", []),
        "budget_cap_inr": p["budget_inr"],
        "max_per_day": data.pace_rules(p)[0],
        "needs": p.get("needs", []),
        "ideal_picks": old.get("ideal_picks") if (old.get("ideal_picks") and not reset) else None,
    }
    if exp["ideal_picks"] is None:
        plan = greedy_plan(p)
        exp["ideal_picks"] = [i["id"] for d in plan["days"] for i in d]
    p["expected"] = exp
    chk = check_grounded(p, {"days": [[{"id": i, "slot": data.entries_by_id()[i]["slots"][0]} for i in exp["ideal_picks"]]]})
    print(f'{p["id"]:4} {p["label"][:42]:42} picks={",".join(exp["ideal_picks"]) or "-"}')

# Write back with one profile per line for readable diffs.
lines = ['{', f'  "_about": {json.dumps(doc["_about"])},', '  "profiles": [']
body = [ "    " + json.dumps(p, ensure_ascii=False) for p in doc["profiles"]]
lines.append(",\n".join(body))
lines += ["  ]", "}"]
path.write_text("\n".join(lines) + "\n")
print(f"updated {path}")
