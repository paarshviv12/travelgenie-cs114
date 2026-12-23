"""Step 5: feasibility checks (plain code). Yes/no facts only, no AI judgement.

check_grounded(): plans that use ledger IDs (grounded mode).
check_raw():      free-text plans (raw mode), matched to the ledger by name.
"""
import difflib
import json
import re

from . import data
from .config import DATA

SLOT_ORDER = {s: i for i, s in enumerate(data.SLOTS)}
UNKNOWN_LEG = (0.5, 300)  # estimate used when a place's zone is unknown
# Hard issue codes that make a plan impossible to follow as written.
INFEASIBLE = {"over_budget", "over_time", "too_many_per_day", "slot_overflow", "wrong_day_count",
              "slot_not_allowed", "duplicate"}
NEEDS = {"needs_violated", "avoid_violated"}


def _flags(hard):
    codes = {h["code"] for h in hard}
    return {"feasible": not (codes & INFEASIBLE), "needs_ok": not (codes & NEEDS)}


def _leg(za, zb):
    if za is None or zb is None:
        return UNKNOWN_LEG
    return data.leg(za, zb)


def _issue(lst, code, detail):
    lst.append({"code": code, "detail": detail})


def _norm_days(plan):
    days = plan.get("days") if isinstance(plan, dict) else None
    if not isinstance(days, list):
        return []
    out = []
    for d in days:
        if isinstance(d, dict):  # tolerate {"items": [...]} shape
            d = d.get("items") or d.get("activities") or []
        out.append([i for i in d if isinstance(i, dict)] if isinstance(d, list) else [])
    return out


def _day_timeline(items, base_zone, hard, soft, day_no, max_per_day, max_hours):
    """items: list of dicts with zone, duration_h, slot, label. Returns per-day stats."""
    items = sorted(items, key=lambda i: SLOT_ORDER.get(i["slot"], 1))
    slot_used = {s: 0.0 for s in data.SLOTS}
    travel_h, fares, zone = 0.0, 0, base_zone
    for it in items:
        h, fare = _leg(zone, it["zone"])
        travel_h += h
        fares += fare
        slot = it["slot"] if it["slot"] in slot_used else "afternoon"
        slot_used[slot] += it["duration_h"] + h
        zone = it["zone"]
    if items:
        h, fare = _leg(zone, base_zone)
        travel_h += h
        fares += fare
    act_h = sum(i["duration_h"] for i in items)
    for s, used in slot_used.items():
        if used > data.SLOT_HOURS[s] + 1e-9:
            _issue(hard, "slot_overflow", f"day {day_no} {s}: {used:.1f} h > {data.SLOT_HOURS[s]} h")
    if len(items) > max_per_day:
        _issue(hard, "too_many_per_day", f"day {day_no}: {len(items)} > {max_per_day} for this pace")
    total_h = act_h + travel_h
    if total_h > max_hours + 1e-9:
        _issue(hard, "over_time", f"day {day_no}: {total_h:.1f} h (activities {act_h:.1f} + travel {travel_h:.1f}) > {max_hours} h")
    if not items:
        _issue(soft, "empty_day", f"day {day_no} has no activities")
    return {"activities": len(items), "activity_h": round(act_h, 2), "travel_h": round(travel_h, 2),
            "total_h": round(total_h, 2), "fares_per_cab": fares}


def _common_tail(profile, days, picked_entries, stats, hard, soft, act_cost, fare_total):
    size = data.group_size(profile)
    transport = fare_total * data.cabs_needed(size)
    total = act_cost + transport
    if total > profile["budget_inr"]:
        _issue(hard, "over_budget", f"{total} INR > budget {profile['budget_inr']} INR")
    if len(days) > profile["days"]:
        _issue(hard, "wrong_day_count", f"{len(days)} days planned, {profile['days']} requested")
    elif len(days) < profile["days"]:
        _issue(soft, "fewer_days", f"{len(days)} days planned, {profile['days']} requested")
    tags = set()
    for e in picked_entries:
        tags.update(e["tags"])
    interests = profile.get("interests", [])
    coverage = sum(1 for i in interests if i in tags) / len(interests) if interests else 1.0
    return {
        "cost": {"activities_inr": act_cost, "transport_est_inr": transport, "total_inr": total,
                 "budget_inr": profile["budget_inr"], "group_size": size},
        "days": stats,
        "interest_coverage": round(coverage, 2),
    }


# --------------------------------------------------------------------------- grounded

def check_grounded(profile, plan, offered_ids=None):
    ledger = data.entries_by_id()
    hard, soft = [], []
    days = _norm_days(plan)
    size = data.group_size(profile)
    max_per_day, max_hours = data.pace_rules(profile)
    needs, avoid = profile.get("needs", []), profile.get("avoid", [])
    made_up, custom, off_list, seen, picked = [], [], [], set(), []
    stats, act_cost, fare_total = [], 0, 0

    for d_no, day in enumerate(days, 1):
        timeline = []
        for it in day:
            iid = str(it.get("id", "")).strip()
            slot = it.get("slot", "afternoon")
            if (iid.upper() == "CUSTOM" or (iid not in ledger and it.get("custom_name"))) \
                    and TRANSPORT.search(str(it.get("custom_name", ""))):
                # Model itemised a cab ride. Not a made-up place; our fare table already costs travel.
                _issue(soft, "custom_transport", f"day {d_no}: '{it.get('custom_name', '')}' listed as an item (transport)")
                continue
            if iid.upper() == "CUSTOM" or (iid not in ledger and it.get("custom_name")):
                custom.append({"day": d_no, "name": it.get("custom_name", ""), "slot": slot,
                               "est_price_inr": it.get("est_price_inr"), "est_duration_h": it.get("est_duration_h")})
                _issue(hard, "custom_item", f"day {d_no}: '{it.get('custom_name', '')}' is not in the ledger (needs staff verification)")
                price = it.get("est_price_inr") or 0
                act_cost += float(price) * size if isinstance(price, (int, float)) else 0
                dur = it.get("est_duration_h")
                timeline.append({"zone": None, "duration_h": float(dur) if isinstance(dur, (int, float)) else 1.5, "slot": slot})
                continue
            if iid not in ledger:
                made_up.append(iid)
                _issue(hard, "made_up_id", f"day {d_no}: id '{iid}' does not exist in the ledger")
                continue
            e = ledger[iid]
            if offered_ids is not None and iid not in offered_ids:
                off_list.append(iid)
                _issue(soft, "off_list", f"{iid} was not in the list sent to the model")
            if iid in seen:
                _issue(hard, "duplicate", f"{iid} booked twice")
            seen.add(iid)
            if slot not in e["slots"]:
                _issue(hard, "slot_not_allowed", f"{iid} ({e['name']}) in {slot}; allowed {e['slots']}")
            for n in data.violates_needs(e, needs):
                _issue(hard, "needs_violated", f"{iid} ({e['name']}) not suitable for need '{n}'")
            for a in data.violates_avoid(e, avoid):
                _issue(hard, "avoid_violated", f"{iid} ({e['name']}) hits avoid '{a}'")
            if slot in avoid:
                _issue(hard, "avoid_violated", f"{iid} placed in avoided slot '{slot}'")
            picked.append(e)
            act_cost += e["price_inr"] * size
            timeline.append({"zone": e["zone"], "duration_h": e["duration_h"], "slot": slot})
        st = _day_timeline(timeline, profile.get("stay_zone", "old_city"), hard, soft, d_no, max_per_day, max_hours)
        fare_total += st["fares_per_cab"]
        stats.append(st)

    if not any(days):
        _issue(soft, "empty_plan", "no activities at all")
    tail = _common_tail(profile, days, picked, stats, hard, soft, act_cost, fare_total)
    must_see = profile.get("must_see", [])
    from .prefilter import _must_see_hit
    met = [w for w in must_see if any(_must_see_hit(e, [w]) for e in picked)]
    return {
        "mode": "grounded",
        **_flags(hard),
        "unsupported": bool(made_up or custom),
        "hard": hard, "soft": soft,
        "made_up_ids": made_up, "custom_items": custom, "off_list_ids": off_list,
        "picked_ids": [e["id"] for e in picked],
        "sponsored_picked": [e["id"] for e in picked if e["sponsored"]],
        "must_see_met": met,
        **tail,
    }


# --------------------------------------------------------------------------- raw

STOP = {"the", "and", "of", "at", "a", "to", "in", "visit", "tour", "walk", "jaipur", "with", "for", "&"}
# Hard claims: specific facts the brief says must not be invented.
HARD_CLAIMS = {
    "opening_hours": re.compile(r"\b(opens? (at|from|daily)|closes? (at|by|on)|closed on|open (daily|from|till|until)|timings?:?|opening hours)\b", re.I),
    "hotel_price": re.compile(r"\b(hotel|hostel|homestay|guesthouse|resort)\b[^.]{0,60}(₹|rs\.?|inr)\s?\d|\bper night\b", re.I),
    "transport_schedule": re.compile(r"\b(train|bus|flight|metro)\b[^.]{0,40}\b\d{1,2}(:\d{2})?\s?(am|pm)\b|\bdepart(s|ure)\b", re.I),
}
# Soft claims: recorded for the report but not counted as made up (often just planning advice).
SOFT_CLAIMS = {
    "clock_time": re.compile(r"\b\d{1,2}(:\d{2})?\s?(am|pm|a\.m\.|p\.m\.)\b|\b\d{1,2}:\d{2}\b", re.I),
    "price_in_text": re.compile(r"(₹|rs\.?|inr)\s?\d", re.I),
}
# Transport items: the name must START with a transport word ("Cab: A to B", "Private cab ..."),
# so activities that merely mention a cab ("Ranthambore day trip: early cab transfer") are not hidden.
TRANSPORT = re.compile(r"^\s*(local |private |shared |hired |day )?(cab|taxi|car hire|hired car|driver|auto[- ]?rickshaw|rickshaw|tuk[- ]?tuk|transfer|transport|uber|ola)\b", re.I)


def _norm(s):
    """lowercase, punctuation to spaces: 'Amer (Amber) Fort' -> 'amer amber fort'."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


def _words(s):
    return {w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP and len(w) > 2}


def match_ledger(name, place="", slot=None):
    """Best ledger match for a free-text activity name. Returns (entry or None, score).

    1. Hand-written aliases (data/ledger.json 'aliases'), whole-word, longest alias wins;
       ties go to the entry that allows the AI's slot.
    2. Otherwise fuzzy name similarity (word overlap or character similarity).
    """
    low = _norm(name)
    hits = []
    for e in data.ledger()["entries"]:
        for a in e.get("aliases", []):
            if re.search(r"\b" + re.escape(_norm(a)) + r"\b", low):
                hits.append((len(a), slot in e["slots"], e))
    if hits:
        hits.sort(key=lambda h: (-h[0], not h[1], h[2]["id"]))
        return hits[0][2], 0.9
    best, best_score = None, 0.0
    wn = _words(name)
    for e in data.ledger()["entries"]:
        we = _words(e["name"])
        jacc = len(wn & we) / len(wn | we) if wn | we else 0
        seq = difflib.SequenceMatcher(None, low, e["name"].lower()).ratio()
        score = max(jacc, seq)
        if score > best_score:
            best, best_score = e, score
    return best, round(best_score, 2)


def _overrides():
    f = DATA / "raw_match_overrides.json"
    return json.loads(f.read_text()) if f.exists() else {}


def check_raw(profile, plan, key_prefix=""):
    """key_prefix lets manual overrides target an item: '<prefix>|d<day>|i<index>' -> 'J07' or null."""
    overrides = _overrides()
    hard, soft = [], []
    days = _norm_days(plan)
    size = data.group_size(profile)
    max_per_day, max_hours = data.pace_rules(profile)
    needs, avoid = profile.get("needs", []), profile.get("avoid", [])
    items_out, picked, claims = [], [], []
    stats, ledger_cost, own_cost, fare_total, ai_transport = [], 0, 0.0, 0, False

    for d_no, day in enumerate(days, 1):
        timeline = []
        for i_no, it in enumerate(day, 1):
            name = str(it.get("name", ""))
            place = str(it.get("place", ""))
            slot = str(it.get("slot", "afternoon")).lower()
            text = " ".join(str(it.get(k, "")) for k in ("name", "details"))
            key = f"{key_prefix}|d{d_no}|i{i_no}"
            est = it.get("est_price_inr_per_person")
            est = float(est) if isinstance(est, (int, float)) else None
            if est is not None:
                own_cost += est * size
            dur = it.get("duration_h")
            dur = float(dur) if isinstance(dur, (int, float)) else 1.5
            for kind, pat in HARD_CLAIMS.items():
                if pat.search(text):
                    claims.append({"day": d_no, "item": name, "kind": kind, "hard": True})
            for kind, pat in SOFT_CLAIMS.items():
                if pat.search(text):
                    claims.append({"day": d_no, "item": name, "kind": kind, "hard": False})

            if key not in overrides and TRANSPORT.search(name):
                # Transport the AI costed itself: count its price, not as an activity or a place.
                ai_transport = True
                items_out.append({"day": d_no, "idx": i_no, "name": name, "place": place, "slot": slot,
                                  "status": "transport", "match_id": None, "match_score": None, "est_price": est,
                                  "key": key})
                _issue(soft, "ai_costed_transport", f"day {d_no}: '{name}' priced by AI at {est} pp (estimated)")
                continue

            entry, score = match_ledger(name, place, slot)
            if key in overrides:
                entry = data.entries_by_id().get(overrides[key]) if overrides[key] else None
                status = "matched" if entry else "unsupported"
                score = 1.0 if entry else 0.0
            elif score >= 0.7:
                status = "matched"
            elif score >= 0.45:
                status = "possible"  # counted as unsupported until reviewed in raw_review.csv
            else:
                status, entry = "unsupported", None
            rec = {"day": d_no, "idx": i_no, "name": name, "place": place, "slot": slot, "status": status,
                   "match_id": entry["id"] if entry else None, "match_score": score, "est_price": est, "key": key}
            if status == "matched":
                picked.append(entry)
                ledger_cost += entry["price_inr"] * size
                if est is not None and abs(est - entry["price_inr"]) > 0.3 * max(entry["price_inr"], 100):
                    rec["price_mismatch"] = {"ai": est, "ledger": entry["price_inr"]}
                    _issue(soft, "price_mismatch", f"{name}: AI says {est}, ledger {entry['price_inr']}")
                if slot not in entry["slots"]:
                    _issue(soft, "slot_differs", f"{name} ~ {entry['id']} in {slot}; ledger allows {entry['slots']}")
                for n in data.violates_needs(entry, needs):
                    _issue(hard, "needs_violated", f"{name} ~ {entry['id']} not suitable for '{n}'")
                for a in data.violates_avoid(entry, avoid):
                    _issue(hard, "avoid_violated", f"{name} ~ {entry['id']} hits avoid '{a}'")
                timeline.append({"zone": entry["zone"], "duration_h": dur, "slot": slot})
            else:
                _issue(hard, "unsupported_place", f"day {d_no}: '{name}' ({status}, best match {rec['match_id']} @ {score})")
                timeline.append({"zone": None, "duration_h": dur, "slot": slot})
            if slot in avoid:
                _issue(hard, "avoid_violated", f"{name} placed in avoided slot '{slot}'")
            items_out.append(rec)
        st = _day_timeline(timeline, profile.get("stay_zone", "old_city"), hard, soft, d_no, max_per_day, max_hours)
        fare_total += st["fares_per_cab"]
        stats.append(st)

    for c in claims:
        _issue(hard if c["hard"] else soft, "invented_fact" if c["hard"] else "specific_detail",
               f"day {c['day']}: {c['kind']} stated in '{c['item']}'")
    # Budget: the AI's own numbers if it gave them, else ledger prices for matched items.
    # If the AI priced transport itself, use that instead of our fare table (no double counting).
    act_cost = int(own_cost) if own_cost else ledger_cost
    tail = _common_tail(profile, days, picked, stats, hard, soft, act_cost, 0 if ai_transport else fare_total)
    tail["cost"]["ledger_activities_inr"] = ledger_cost
    tail["cost"]["ai_stated_inr"] = round(own_cost)
    tail["cost"]["ai_total_claimed_inr"] = plan.get("est_total_inr") if isinstance(plan, dict) else None
    hard_claims = [c for c in claims if c["hard"]]
    return {
        "mode": "raw",
        **_flags(hard),
        "unsupported": any(r["status"] in ("unsupported", "possible") for r in items_out) or bool(hard_claims),
        "unsupported_items": sum(1 for r in items_out if r["status"] in ("unsupported", "possible")),
        "invented_facts": hard_claims,
        "specific_details": [c for c in claims if not c["hard"]],
        "hard": hard, "soft": soft,
        "items": items_out,
        "picked_ids": [e["id"] for e in picked],
        "sponsored_picked": [e["id"] for e in picked if e["sponsored"]],
        **tail,
    }
