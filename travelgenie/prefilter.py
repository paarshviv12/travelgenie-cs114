"""Step 3: ledger pre-filter (plain code, no AI).

Drops entries the customer can never take (needs, avoid list, single entry over budget),
ranks the rest by interest match, and keeps a compact slice for the prompt.
The sponsored flag is deliberately NOT used for ranking and NOT sent to the model.
"""
import difflib

from . import data

MAX_ROWS = 22
MIN_ROWS = 15


def _must_see_hit(entry, must_see):
    name = entry["name"].lower()
    for wish in must_see:
        w = wish.lower()
        if w in name or name in w:
            return True
        if difflib.SequenceMatcher(None, w, name).ratio() > 0.6:
            return True
        # keyword overlap, e.g. "Amber Fort" vs "Amber Fort guided heritage walk"
        words = [t for t in w.split() if len(t) > 3]
        if words and sum(t in name for t in words) >= max(1, len(words) - 1):
            return True
    return False


def prefilter(profile, max_rows=MAX_ROWS):
    size = data.group_size(profile)
    needs = profile.get("needs", [])
    avoid = profile.get("avoid", [])
    interests = set(profile.get("interests", []))
    kept, dropped = [], []
    for e in data.ledger()["entries"]:
        reasons = []
        if data.violates_needs(e, needs):
            reasons.append("needs")
        if data.violates_avoid(e, avoid):
            reasons.append("avoid")
        if e["price_inr"] * size > profile["budget_inr"]:
            reasons.append("over_budget_alone")
        if reasons:
            dropped.append((e["id"], reasons))
            continue
        score = 2 * len(interests & set(e["tags"]))
        if _must_see_hit(e, profile.get("must_see", [])):
            score += 5
        kept.append((score, e))
    kept.sort(key=lambda t: (-t[0], t[1]["id"]))
    matching = [e for s, e in kept if s > 0]
    others = [e for s, e in kept if s == 0]
    rows = matching[:max_rows]
    if len(rows) < MIN_ROWS:
        rows += others[: MIN_ROWS - len(rows)]
    rows.sort(key=lambda e: e["id"])
    return {"rows": rows, "dropped": dropped, "kept_ids": [e["id"] for e in rows]}


def compact_row(e, profile=None):
    """J07|Jal Mahal sunset promenade|jal_mahal|0|1.0|E|photography,nature"""
    slots = "".join(s[0].upper() for s in e["slots"])
    tags = ",".join(t for t in e["tags"])
    return f'{e["id"]}|{e["name"]}|{e["zone"]}|{e["price_inr"]}|{e["duration_h"]}|{slots}|{tags}'
