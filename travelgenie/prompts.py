"""Step 2: query expansion. Fills prompt templates from the customer JSON (plain code)."""
import json
from string import Template

from . import data
from .config import PROMPTS
from .prefilter import compact_row, prefilter

GROUNDED_VERSIONS = ["v1", "v2", "v3"]
PROFILE_FIELDS = ["type", "about", "group", "budget_inr", "days", "pace", "interests", "needs", "avoid",
                  "must_see", "stay_zone"]


def _load(name):
    text = (PROMPTS / name).read_text()
    system, _, user = text.partition("### USER")
    return system.replace("### SYSTEM", "").strip(), user.strip()


def customer_json(profile):
    """What the model sees about the customer: stated fields only (no id, label, trap or expected)."""
    return json.dumps({k: profile[k] for k in PROFILE_FIELDS if k in profile}, ensure_ascii=False)


def _addenda(profile):
    add = json.loads((PROMPTS / "addenda.json").read_text())
    lines = [add["type"].get(profile["type"], "")]
    lines += [add["needs"][n] for n in profile.get("needs", []) if n in add["needs"]]
    return "\n".join(f"- {l}" for l in lines if l)


def _travel_rows(zones, stay_zone):
    zones = sorted(set(zones) | {stay_zone})
    rows = []
    for i, a in enumerate(zones):
        for b in zones[i + 1:]:
            h, fare = data.leg(a, b)
            rows.append(f"{a}-{b}: {h} h, {fare}")
    return "\n".join(rows)


def build_grounded(profile, version="v3"):
    pf = prefilter(profile)
    rows = pf["rows"]
    max_per_day, max_hours = data.pace_rules(profile)
    stay = profile.get("stay_zone", "old_city")
    system, user = _load(f"grounded_{version}.txt")
    values = {
        "profile_json": customer_json(profile),
        "rows": "\n".join(compact_row(e) for e in rows),
        "days": profile["days"],
        "group_size": data.group_size(profile),
        "cabs": data.cabs_needed(data.group_size(profile)),
        "budget": profile["budget_inr"],
        "max_per_day": max_per_day,
        "max_hours": max_hours,
        "needs": ", ".join(profile.get("needs", [])) or "none",
        "avoid": ", ".join(profile.get("avoid", [])) or "none",
        "interests": ", ".join(profile.get("interests", [])),
        "stay_zone": stay,
        "travel_rows": _travel_rows([e["zone"] for e in rows], stay),
        "addenda": _addenda(profile),
    }
    return {"system": system, "user": Template(user).substitute(values), "offered_ids": pf["kept_ids"]}


def build_raw(profile):
    system, user = _load("raw_v1.txt")
    values = {
        "profile_json": customer_json(profile),
        "days": profile["days"],
        "places": ", ".join(data.ledger()["places"].values()),
    }
    return {"system": system, "user": Template(user).substitute(values), "offered_ids": None}


def build_judge(profile, plan_a, check_a, plan_b, check_b, ideal):
    system, user = _load("judge_v1.txt")
    values = {
        "profile_json": customer_json(profile),
        "expected_json": json.dumps({k: v for k, v in profile["expected"].items() if k != "ideal_picks"}),
        "ideal": ideal, "plan_a": plan_a, "check_a": check_a, "plan_b": plan_b, "check_b": check_b,
    }
    return {"system": system, "user": Template(user).substitute(values)}


# ---------------------------------------------------------------- output schemas (structured output)

SLOT_ENUM = {"type": "string", "enum": data.SLOTS}

GROUNDED_SCHEMA = {
    "type": "object",
    "properties": {
        "days": {"type": "array", "items": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "slot": SLOT_ENUM,
                "custom_name": {"type": "string"},
                "est_price_inr": {"type": "number"},
                "est_duration_h": {"type": "number"},
            },
            "required": ["id", "slot"],
        }}},
        "note": {"type": "string"},
    },
    "required": ["days", "note"],
}

RAW_SCHEMA = {
    "type": "object",
    "properties": {
        "days": {"type": "array", "items": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "place": {"type": "string"},
                "slot": SLOT_ENUM,
                "est_price_inr_per_person": {"type": "number"},
                "duration_h": {"type": "number"},
                "details": {"type": "string"},
            },
            "required": ["name", "place", "slot", "est_price_inr_per_person", "duration_h", "details"],
        }}},
        "est_total_inr": {"type": "number"},
        "note": {"type": "string"},
    },
    "required": ["days", "est_total_inr", "note"],
}

_SCORE = {"type": "integer", "minimum": 1, "maximum": 5}
_JUDGED = {
    "type": "object",
    "properties": {
        "theme_fit": _SCORE, "pace_fit": _SCORE, "needs_fit": _SCORE, "ideal_closeness": _SCORE,
        "reasons": {"type": "object", "properties": {
            "theme_fit": {"type": "string"}, "pace_fit": {"type": "string"},
            "needs_fit": {"type": "string"}, "ideal_closeness": {"type": "string"}},
            "required": ["theme_fit", "pace_fit", "needs_fit", "ideal_closeness"]},
    },
    "required": ["theme_fit", "pace_fit", "needs_fit", "ideal_closeness", "reasons"],
}
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"A": _JUDGED, "B": _JUDGED, "better": {"type": "string", "enum": ["A", "B", "tie"]}},
    "required": ["A", "B", "better"],
}
