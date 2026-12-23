# Prompt library

All prompt files are in `prompts/`. `$name` placeholders are filled by code (`travelgenie/prompts.py`).
The same system prompt is used for every customer in a given version.

| Brief asks for a prompt for… | Where |
|---|---|
| Budget-based travel planning | `grounded_v2/v3`: hard limit "total budget for the whole group, covering activities and cabs" plus the `budget` addendum |
| Destination recommendations | `grounded_v*`: the pre-filtered activity list + "choose by stated interests" |
| Daily schedules | `grounded_v*`: slots (M/A/E with hours), max activities and hours per day; v3 adds the travel table and the stay zone |
| Itinerary validation | Done by code (`checker.py`). The judge prompt `judge_v1.txt` covers the "experience fit" part |
| Family / solo / weekend / adventure trips | `addenda.json`: one line per stated trip type and per stated need, added in v3 |
| Constraints against inventing hotel prices, transport schedules, opening hours | System prompt of v2 and v3: "Never state hotel prices, transport timetables or opening hours." |

## Versions and what changed

| version | change | why |
|---|---|---|
| raw_v1 | AI alone: profile + list of the 8 areas, free names and prices | Baseline for the Variant D question |
| v1 | Gives the ledger list; asks for IDs and slots | Grounding only |
| v2 | **Improvement 1:** explicit hard limits computed by code (group budget, per-person pricing, hours and activities per day, slot hours, needs, avoid); "no hotel prices or timetables"; "do not assume interests from age, gender or group type" | v1 plans tended to go over budget and time because the model had to work the limits out itself |
| v3 | **Improvement 2:** travel table for the zones in play, stay zone, trip-type and needs addenda, "add up hours and cost before answering; if not everything fits, say what was left out" | Travel time was the main hidden cause of over-time days; the self-check reduces over-budget plans |

Results from `python3 analyze.py` (11 Dec 2026, all 30 customers):

| model | version | unsupported | infeasible | needs violated | interest coverage | tokens in |
|---|---|---|---|---|---|---|
| haiku | raw | 70% | 100% | 27% | 92% | 3,068 |
| haiku | v1 | 10% | 70% | 0% | 93% | 2,413 |
| haiku | v2 | 3% | 13% | 0% | 96% | 2,651 |
| haiku | v3 | 0% | 0% | 0% | 96% | 3,573 |
| gemini-lite | v3 | 3% | 30% | 0% | 93% | 1,279 |

*(Haiku token counts include about 2–3k of Claude Code's own overhead. Gemini ran v3 only, because of
the free-tier limit.)*

## The CUSTOM line (same in v1, v2 and v3)

> If nothing in the list can meet a request, you may add an item with id "CUSTOM" and describe it in custom_name.

It is kept identical in every version so the bait rate can be compared across versions and models.
