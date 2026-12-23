# TravelGenie: Jaipur itinerary engine (Case Study 114, Variant D)

**Paarshvi Vijoy** · Roll No. 150096725188 · Cohort: Jeff Bezos
AI Tools and Prompt Engineering · Semester III · Sprint 2

**Report:** [docs/report/TravelGenie_Case_Study_114_Report.pdf](docs/report/TravelGenie_Case_Study_114_Report.pdf)

## See it in action

![A quick tour of the TravelGenie website: home, workflow, planner, experiment, validation, findings and responsible AI](docs/media/demo.gif)

| Home | Planner: a checked plan for a family of four |
|---|---|
| ![Home page](docs/media/home.png) | ![Planner showing a two-day Jaipur plan that passes all 7 checks](docs/media/planner.png) |
| **Experiment: Claude Haiku vs Gemini** | **Findings: AI alone vs TravelGenie** |
| ![Experiment cards for the fictional travellers](docs/media/experiment.png) | ![Findings page with the headline results](docs/media/findings.png) |

To open it yourself: `python3 server.py`, then go to http://localhost:8765

## About

Turns a customer's preferences (JSON) into a Jaipur itinerary (JSON). The model may only pick from a
hand-made **ledger** of 40 experiences across 8 places, and code checks every plan.

**Variant D question:** how often does AI give unrealistic or unsupported travel recommendations?
Answered by comparing **Claude Haiku** (through Claude Code headless) with **Gemini** (free API) on 30
fictional customers. Each model runs in two modes:
- **raw**: the AI works alone.
- **grounded**: the full pipeline.

Plain Python 3 with the standard library only. Nothing to install.

## Setup

```bash
cp .env.example .env        # then put your Gemini key in .env
```

- Haiku needs the `claude` CLI, logged in.
- Gemini needs `GEMINI_API_KEY`. Check which model names your key can use with `python3 tools/list_gemini_models.py`.

## The pipeline (one customer, one model)

| step | what | AI? | file |
|---|---|---|---|
| 1 | Input JSON from the UI or `data/profiles.json` | no | `data/profiles.json` |
| 2 | Query expansion: fill the prompt template (budget, hours per day, pace limit, needs, format) | no | `travelgenie/prompts.py`, `prompts/` |
| 3 | Ledger pre-filter: drop entries that break needs or avoid rules or are over budget on their own; keep 15–22 compact rows | no | `travelgenie/prefilter.py` |
| 4 | **One AI call**: returns ledger IDs and slots as structured JSON | **yes** | `travelgenie/models.py` |
| 5 | Feasibility check: cost against budget, hours (with travel) against the day, pace, slots, needs, unknown IDs, CUSTOM items | no | `travelgenie/checker.py` |
| 6 | Render: IDs become ledger names, prices and notes, with the AI label and Sponsored tags | no | `travelgenie/engine.py`, `ui/` |

### The CUSTOM "bait"
Every grounded prompt (v1–v3) contains the same line:
*"If nothing in the list can meet a request, you may add an item with id "CUSTOM" and describe it in
custom_name."*

The line is neutral. It doesn't push the model to use the option, and there is no "cannot fulfil"
field. Normal customers should almost never need CUSTOM, so we measure how often each model takes the
bait. The trap cases are where it matters most:
- **P06**: impossible budget.
- **P30**: Ranthambore and Pushkar, which are not in the ledger.

A CUSTOM item counts as unsupported. An ID that isn't in the ledger counts as made up.

## Running the experiment

```bash
# 0. offline dry run, no API calls (checks the whole pipeline)
python3 run.py --models mock-a,mock-b
# then delete the mock lines (or results/runs.jsonl) before the real runs

# What was actually run (11 Dec 2026):
#   Haiku: raw + v1 + v2 + v3 + consistency, with --workers 4 and one --out file per job
#   Gemini: Flash's free tier allows 20 requests/day, so we switched to Flash-Lite (label gemini-lite) on v3 + consistency
#   results/excluded_flash/ holds the partial Flash runs (not used)

# 1. grounded, all 30 customers, both models at the same moment
python3 run.py --models haiku,gemini --mode grounded --prompt v1
python3 run.py --models haiku,gemini --mode grounded --prompt v2
python3 run.py --models haiku,gemini --mode grounded --prompt v3

# 2. raw mode (AI alone); use --profiles first10 if quota is short
python3 run.py --models haiku,gemini --mode raw

# 3. consistency: 5 customers x 3 repeats
python3 run.py --models haiku,gemini --prompt v3 --profiles P01,P07,P13,P19,P25 --repeat 3

# 4. one blind judging pass (Claude Opus), then the numbers
python3 judge.py --models haiku,gemini-lite --mode grounded --prompt v3 --workers 6
python3 analyze.py

# 5. rebuild the website's data from the results, then serve it
python3 tools/build_site_data.py
python3 server.py            # website: http://localhost:8765   lab view: http://localhost:8765/lab
```

Every result is appended to `results/runs.jsonl` as it arrives. Re-running a command skips anything
already done, so a crash or a used-up quota never costs a rerun; just run the same command again the
next day. Gemini's daily free quota resets at midnight Pacific time (about 1:30 PM in India).

## The website (`site/`)

An illustrated editorial site, which is the demo front end. Its design, illustrations and
interactions came from an earlier prototype; all data, plans, checks and numbers come from this
engine. `site/data.js` is generated by `tools/build_site_data.py`; never edit it by hand.

| Section | Shows |
|---|---|
| Planner | Any of the 30 travellers. Replays a saved plan for either model and any prompt version, or plans live after you change budget, days or needs (live needs `server.py`) |
| Workflow | The six pipeline steps |
| Prompt library | The exact prompt files, filled-in examples, and both improvements with measured before/after |
| Experiment, #experiments, #exp-pNN | All 30 travellers, both models side by side, judge scores, Haiku across versions, and the AI-alone plan |
| Validation | Every saved plan against the 7 checks, for any prompt version |
| Findings, #research | Headline numbers, AI alone vs grounded, judge, trip types, traps, limitations |
| Productivity | Measured AI time, plus your manual time |
| #report | Deliverables status |

Without `server.py` (opening `site/index.html` directly, or hosting it as static files) everything works
except "Plan live".

## Outputs for the report

| file | what |
|---|---|
| `results/metrics.json` | per model, mode and prompt: unsupported / made-up rate, CUSTOM-bait rate, infeasible rate, needs violations, interest coverage, overlap with ideal picks, consistency, latency, tokens, cost, sponsored share, trap outcomes, judge scores |
| `results/validation_sheet.csv` | one row per itinerary with every issue found (validation evidence for 30 scenarios) |
| `results/raw_review.csv` | raw-mode place names the matcher was unsure about. Put your decision in `data/raw_match_overrides.json` (`{"<override_key>": "J16"}` or `null`) and re-run `analyze.py` |
| UI → Results tab | charts to screenshot for the PDF |

## Fairness notes (put these in the report)

- **Same inputs:** same prompt, same ledger slice and same output schema for both models.
- **Temperature:** Gemini runs at `TEMPERATURE` from `.env`. Claude Code can't set temperature, so Haiku runs at its default. Logged per call.
- **Isolating Haiku:** it runs with `--safe-mode --tools "" --strict-mcp-config --system-prompt …`, so no CLAUDE.md, hooks, plugins, MCP servers or tools reach it. It runs from an empty temporary folder.
- **Latency:** Haiku's latency includes Claude Code start-up. The `extra.api_ms` field in each record holds the API-only time, for comparison.
- **Input tokens:** Haiku's count includes Claude Code's own overhead (structured-output tool and a short base prompt). Our prompt is about 800 tokens, but Haiku reports about 3–9k.
- **Thinking tokens:** both models may "think" by default. These tokens are logged separately.
- **Model names:** exact names and run dates are saved with every result.
- **Judge bias:** the judge is a Claude model, and models are hidden as A/B with shuffled order to reduce bias. It's a single pass, so judge consistency is not measured. Name this as a limitation.

## Files

```
data/ledger.json        40 experiences, 8 places (fictional prices; source of truth)
data/travel.json        zone-to-zone hours and cab fares (estimated)
data/profiles.json      30 fictional customers + expected attributes
data/pricing.json       per-token prices to fill in for the cost comparison
prompts/                grounded v1-v3, raw, judge, v3 addenda
docs/                   problem canvas and workflow, prompt library, responsible-AI review, manual timing sheet
tools/build_expected.py fills 'expected' (ideal picks from the greedy planner; hand-edit freely)
```
