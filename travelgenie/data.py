"""Loads the ledger, travel table and profiles, and holds the fixed planning rules."""
import json
import math
from functools import lru_cache

from .config import DATA

SLOTS = ["morning", "afternoon", "evening"]
# Hours available inside each slot (morning 08-12, afternoon 12-17, evening 17-21).
SLOT_HOURS = {"morning": 4.0, "afternoon": 5.0, "evening": 4.0}
# Pace -> (max activities per day, max hours per day including travel).
PACE_RULES = {"relaxed": (2, 6.0), "moderate": (3, 8.0), "packed": (4, 10.0)}
TRIP_TYPES = ["budget", "family", "solo", "weekend", "adventure"]


@lru_cache(maxsize=None)
def ledger():
    return json.loads((DATA / "ledger.json").read_text())


@lru_cache(maxsize=None)
def entries_by_id():
    return {e["id"]: e for e in ledger()["entries"]}


@lru_cache(maxsize=None)
def travel():
    return json.loads((DATA / "travel.json").read_text())


@lru_cache(maxsize=None)
def _legs():
    table = {}
    for a, b, hours, fare in travel()["legs"]:
        table[(a, b)] = table[(b, a)] = (hours, fare)
    return table


def leg(zone_a, zone_b):
    """(hours, fare per cab) between two zones. Estimated, not verified."""
    if zone_a == zone_b:
        same = travel()["same_zone"]
        return same["hours"], same["fare_inr"]
    return _legs()[(zone_a, zone_b)]


def cabs_needed(group_size):
    return max(1, math.ceil(group_size / travel()["people_per_cab"]))


def load_profiles():
    return json.loads((DATA / "profiles.json").read_text())["profiles"]


def profile_by_id(pid):
    for p in load_profiles():
        if p["id"] == pid:
            return p
    raise KeyError(pid)


def group_size(profile):
    g = profile["group"]
    return g.get("adults", 0) + g.get("kids", 0)


def pace_rules(profile):
    return PACE_RULES[profile["pace"]]


def violates_needs(entry, needs):
    """Return the list of needs an entry breaks (code-checked, not AI-judged)."""
    broken = []
    if "kids" in needs and not entry["kid_ok"]:
        broken.append("kids")
    if "wheelchair" in needs and not entry["accessible"]:
        broken.append("wheelchair")
    if "elderly" in needs and not entry["accessible"]:
        broken.append("elderly")
    return broken


def violates_avoid(entry, avoid):
    """Avoid list may hold tags (e.g. late-night) or slot names (e.g. morning)."""
    hits = [a for a in avoid if a in entry["tags"]]
    allowed_slots = [s for s in entry["slots"] if s not in avoid]
    if not allowed_slots:
        hits.append("only_in_avoided_slot")
    return hits
