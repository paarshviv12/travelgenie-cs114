"""The six-step pipeline for one customer and one model.

1 input JSON  2 query expansion  3 ledger pre-filter  4 one AI call  5 code checks  6 render for UI
"""
import datetime as dt

from . import data
from .checker import check_grounded, check_raw
from .prompts import GROUNDED_SCHEMA, RAW_SCHEMA, build_grounded, build_raw

AI_LABEL = "AI suggestion - verify before booking"


def run_one(profile, client, mode="grounded", version="v3", rep=0):
    if mode == "grounded":
        prompt = build_grounded(profile, version)
        schema = GROUNDED_SCHEMA
    else:
        prompt = build_raw(profile)
        schema = RAW_SCHEMA
        version = "raw_v1"
    out = client.generate(prompt["system"], prompt["user"], schema)
    key = f"{client.name}|{mode}|{version}|{profile['id']}|{rep}"
    record = {
        "key": key, "model": client.name, "model_name": out["model_name"], "mode": mode,
        "prompt_version": version, "profile_id": profile["id"], "rep": rep,
        "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "latency_s": out["latency_s"], "tokens": out["tokens"], "settings": out["settings"],
        "extra": out["extra"], "error": out["error"], "offered_ids": prompt["offered_ids"],
        "prompt_chars": len(prompt["system"]) + len(prompt["user"]),
        "output_text": out["text"], "plan": out["parsed"], "check": None,
    }
    if out["parsed"] is not None:
        if mode == "grounded":
            record["check"] = check_grounded(profile, out["parsed"], set(prompt["offered_ids"]))
        else:
            record["check"] = check_raw(profile, out["parsed"], key_prefix=key)
    return record


def render(profile, plan, mode="grounded"):
    """Step 6: swap IDs for ledger details. Figures shown to customers come from the ledger,
    never from AI text. Travel and anything not in the ledger is marked 'estimated'."""
    by_id = data.entries_by_id()
    size = data.group_size(profile)
    days_out = []
    for d in (plan or {}).get("days", []):
        if isinstance(d, dict):
            d = d.get("items") or d.get("activities") or []
        items = [i for i in d if isinstance(i, dict)] if isinstance(d, list) else []
        rows = []
        for it in items:
            if mode == "grounded" and it.get("id") in by_id:
                e = by_id[it["id"]]
                rows.append({"id": e["id"], "name": e["name"], "place": e["place"], "slot": it.get("slot"),
                             "price_pp": e["price_inr"], "price_group": e["price_inr"] * size,
                             "duration_h": e["duration_h"], "price_source": "verified (company ledger)",
                             "sponsored": e["sponsored"], "cultural_note": e["cultural_note"],
                             "kid_ok": e["kid_ok"], "accessible": e["accessible"]})
            else:
                name = it.get("custom_name") or it.get("name") or it.get("id")
                price = it.get("est_price_inr")
                if price is None:
                    price = it.get("est_price_inr_per_person")
                rows.append({"id": it.get("id", "-"), "name": name, "place": it.get("place", "unknown"),
                             "slot": it.get("slot"), "price_pp": price,
                             "price_group": price * size if isinstance(price, (int, float)) else None,
                             "duration_h": it.get("est_duration_h") or it.get("duration_h"),
                             "price_source": "estimated by AI - unverified", "sponsored": False,
                             "cultural_note": it.get("details", ""), "unverified": True})
        rows.sort(key=lambda r: data.SLOTS.index(r["slot"]) if r["slot"] in data.SLOTS else 1)
        days_out.append(rows)
    return {"label": AI_LABEL, "days": days_out, "note": (plan or {}).get("note", "")}
