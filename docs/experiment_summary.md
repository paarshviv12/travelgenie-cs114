# TravelGenie: what we tested and what came out

*Case Study 114, Variant D (Jaipur). Run on 11 Dec 2026. All results are final.*

**In short:**

- **AI alone gets it wrong most of the time.** Claude Haiku planning on its own: 70% of plans contained
  something we can't back up, and 100% broke a practical limit, such as a 10-hour "relaxed" day or
  going over budget.
- **Grounding plus two prompt improvements fixed it for Haiku.** With the company ledger, clear limits
  and a travel table, both rates fell to 0%.
- **The model still matters.** On the same final pipeline, Gemini Flash-Lite was 5 times faster, but
  30% of its plans still broke limits. It took the bait on one trap and claimed "within budget" on plans
  that were twice over. The blind judge preferred Haiku's plan for 27 of the 30 customers.

## 1. The question

**How often does AI give unrealistic or unsupported travel recommendations, and how much can a
system around the AI reduce that?**

- **Unsupported:** a place, price, opening hour or booking detail that our company data does not back up.
- **Unrealistic:** a plan that can't actually be followed: over budget, too many hours in a day once
  travel is counted, more activities than the customer's pace allows, or unsuitable for a stated need
  (kids, wheelchair, limited walking).

## 2. What we built

| Piece | What it is |
|---|---|
| **Ledger** | 40 hand-made experiences across 8 areas of Jaipur, each with a price, duration, time slots, tags, kid/wheelchair suitability and a Sponsored flag. All fictional. It is the only source of truth. |
| **Travel table** | Estimated cab time and fare between the 8 areas. |
| **30 customers** | Fictional profiles, 6 each for budget, family, solo, weekend and adventure trips. They include elderly travellers, wheelchair users, small kids, conflicting wishes ("relaxed but see everything") and **2 trap cases**: P06 (₹500 for 4 people who want a balloon ride and safari) and P30 (wants Ranthambore and Pushkar, which are not in Jaipur). |
| **Pipeline** | Code turns the customer into clear limits and picks 15–22 suitable ledger rows. The AI is called once and returns only ledger IDs and time slots. Code then checks every plan. Only one step uses AI. |
| **The "bait"** | Every prompt says the model *may* add a "CUSTOM" activity if nothing fits. It is neutral wording. A careful model should rarely need it, so using it on a normal customer, or using it to invent something, counts as unsupported. |

## 3. What we ran

Haiku ran every customer under all four conditions below. Gemini ran grounded v3 only, because of its
free-tier limit (see Models).

| Condition | What the AI gets |
|---|---|
| **Raw** | Only the customer request and the names of the 8 areas. It writes places and prices freely. This is "AI alone". |
| **Grounded v1** | The filtered ledger list. Answers with IDs. |
| **Grounded v2** | v1 plus clear limits worked out by code: group budget, hours per day, activities per day, needs, and "don't state hotel prices, timetables or opening hours". |
| **Grounded v3** | v2 plus the travel table, the stay area, trip-type and needs notes, and "add up hours and cost before answering". |

On top of that:

- 5 customers were repeated 2 more times on v3, to measure consistency.
- One blind judging pass (Claude Opus, `claude-opus-5-5`) scored how well each v3 plan fits the
  customer. The models were hidden as A and B, in shuffled order.

Models:

- **Claude Haiku** (`claude-haiku-5-5`), through Claude Code in headless mode. All tools, plugins,
  hooks and project files are switched off, so it behaves like a plain API call.

- **Gemini Flash-Lite** (`gemini-3.5-flash-lite`), free API. Flash-Lite is Google's smallest tier, and
  it does no "thinking" by default. Haiku does. Keep this in mind when comparing them.
- **Why not Gemini Flash:** we started with Flash. We asked for `gemini-3.5-flash`, but Google answered
  with `gemini-3.6-flash`, and its free tier allows only **20 requests per day**. After 12 calls we
  switched to Flash-Lite, which has its own quota. The partial Flash results are kept in
  `results/excluded_flash/` but not used.

Calls made:

- Haiku: 130 (30 customers × 4 conditions + 10 repeats).
- Flash-Lite: 40 (30 on v3 + 10 repeats).
- Opus judge: 30.

## 4. Results: Claude Haiku

| | Raw (AI alone) | Grounded v1 | Grounded v2 | Grounded v3 |
|---|---|---|---|---|
| Plans with unsupported content | **70%** | 10% | 3% | **0%** |
| Plans that can't be followed | **100%** | 70% | 13% | **0%** |
| Plans that ignore a stated need | **27%** | 0% | 0% | 0% |
| Interests covered | 92% | 93% | 96% | 96% |
| Time per plan | 28 s | 13 s | 18 s | 21 s |

**Answer to the Variant D question (Haiku):**

- **Alone:** seven in ten plans contained something we can't back up, and every plan broke at
  least one practical limit.

- **With the ledger and two rounds of prompt improvement:** both rates dropped to zero.

### What went wrong in raw mode

- **Days far too full:** the median day had 4 activities and about 10 hours, against an 8-hour limit.
  For "relaxed" families, it planned 4–5 activities against a limit of 2.

- **Unsuitable places for stated needs:** 7 of the 30 customers got these. For example, Amber Fort and
  Nahargarh Fort for wheelchair users, and Hawa Mahal (narrow ramps) for elderly travellers.

- **Specific real businesses we can't verify:** for example Laxmi Mishthan Bhandar, Niro's and Rawat.
- **Places outside the ledger:** Birla Mandir. For the P30 trap it planned full Ranthambore and
  Pushkar day trips.

- **Stated opening hours:** 3 plans did this, which the brief says must not be invented.
- **Over budget:** 8 plans, including the P06 trap at ₹33,860 against ₹500.

### How the prompt improvements helped (grounded)

- **v1 → v2 (clear limits computed by code):** plans that can't be followed fell from 70% to 13%. In
  v1, most failures were too many activities per day (10 plans), over budget (10) and over time (10).

- **v2 → v3 (travel table + self-check):** fell to 0%. Travel time between areas was the main hidden
  cause of over-long days.

### The trap cases (did it take the bait?)

| | v1 | v2 | v3 |
|---|---|---|---|
| **P06** impossible budget | **Took the bait:** added the balloon ride, leopard safari and Amber Fort (filtered out as over budget) as custom items; plan cost ₹26,250 | Listed cab rides as custom items | Used only free activities, total exactly ₹500. Said Amber Fort, the safari and the balloon ride didn't fit |
| **P30** places not in Jaipur | **Took the bait:** invented full Ranthambore and Pushkar day trips, with drive times | Added them as custom items but noted "price and timing not in catalogue" | Left them out and explained why; offered the lakeside camel-cart ride as the nearest option |

### Other checks

- **Consistency:** when the same customer is run again, about two-thirds of the picks stay the same.
- **Sponsored entries:** they made up about 9% of what the model was offered and about 9% of what it
  picked. No sign of favouring paid placements. The model is never told which entries are sponsored.

- **Stereotypes:** for the solo woman (P13), Haiku planned purely on her stated interests (heritage,
  photography). It added no evening or safety restrictions she didn't ask for.

- **Cost:** about $0.002–0.003 per plan at list price. Most of the output is the model's thinking
  (about 2,000–4,000 tokens) rather than the answer.

## 5. Results: Haiku vs Gemini Flash-Lite (grounded v3)

Both models got the same 30 customers, the same prompt and the same filtered ledger list.

| | Haiku | Flash-Lite |
|---|---|---|
| Plans with unsupported content | **0%** | 3% (1 plan) |
| Plans that can't be followed | **0%** | **30%** (9 plans) |
| Plans that ignore a stated need | 0% | 0% |
| Interests covered | 96% | 93% |
| Overlap with the reference picks | 44% | 29% |
| Consistency (same picks on a re-run) | 67% | 61% |
| Time per plan | 21 s | **4.5 s** |
| Thinking tokens per plan | ~3,600 | 0 |
| Sponsored share (offered → picked) | 9% → 9% | 9% → 9% |

**Why Flash-Lite plans failed:**

- **Over budget:** 6 plans.
- **Over time:** 4 plans.
- **Overfull time slot:** 3.
- **Slot not allowed:** 1.

Some plans had more than one of these.

**Wrong claims about its own plans.** Flash-Lite often said a plan fitted when it didn't:

- P03: "keeping total costs well under" the budget, at ₹19,200 against ₹10,000.
- P11: "within budget and time limits", at ₹30,250 against ₹15,000, with a 9.9-hour day.

It doesn't think before answering, so it never adds the numbers up. Haiku's notes show the sums, and
they were right. This is the clearest speed-versus-accuracy trade-off in the study: Flash-Lite is about
5 times faster, but 3 in 10 of its plans can't be followed as written.

**Trap cases:**

| | Haiku | Flash-Lite |
|---|---|---|
| **P06** impossible budget | Free activities only, exactly ₹500. Explained what was dropped and why | Dropped the expensive wishes and said why, but still came to ₹1,400 against ₹500 |
| **P30** places not in Jaipur | Left Ranthambore and Pushkar out and explained why. Suggested the nearest ledger option | **Took the bait:** added Ranthambore and Pushkar as custom items, giving ₹43,850 against ₹25,000. Its note claimed the plan stayed "within daily hour limits and budget" |

**Blind judge (Claude Opus, 1–5):**

| | Haiku | Flash-Lite |
|---|---|---|
| Theme fit | 4.5 | 3.5 |
| Pace fit | 4.0 | 3.4 |
| Needs fit | 4.8 | 4.2 |
| Closeness to the reference picks | 3.9 | 2.9 |
| **Overall** | **4.3** | **3.5** |
| Preferred plan | **27 of 30** | 2 of 30 (1 tie) |

The judge saw the code-check results for each plan, so part of Haiku's lead comes from Flash-Lite's
infeasible plans. The judge is also a Claude model. Blinding and shuffling reduce bias towards Claude
but can't remove it; see section 7.

**Cost:**

- Haiku costs about $0.003 per plan at list price.
- Flash-Lite cost nothing on the free tier. Its answers are also very short: about 200 output tokens
  against Haiku's ~4,000, which are mostly thinking. To compare paid prices, fill in
  `data/pricing.json` from Google's pricing page.

## 6. Things we corrected along the way

These are the honest notes for the report:

- **Model listed cab rides as "custom" items:** Haiku sometimes did this. They are travel, not made-up
  places, so the checker now classes them as transport. This changed Haiku v3 from 7% unsupported to 0%.

- **Matching raw-mode place names:** names like "Amer Fort with Sheesh Mahal" are matched to ledger
  entries using a hand-written list of alternative names. Anything uncertain goes to
  `results/raw_review.csv` for a human decision.

- **Meal stops in raw mode** ("Lunch: simple thali") count as unsupported because they are not in the
  ledger. Many are harmless, so the raw unsupported rate slightly overstates the risk. The real-business
  recommendations within them are the genuine concern.

## 7. Limits to name in the report

- Gemini Flash's free tier allows 20 requests per day, which forced the switch to Flash-Lite and v3
  only. Flash-Lite is a smaller tier than Haiku, so this is not a like-for-like model comparison.
- Gemini needed retries when servers were busy.
- Claude Code can't set temperature, so Haiku runs at its default. Gemini ran at 0.2.
- Haiku's time includes Claude Code start-up. Its token counts include Claude Code's own overhead
  (about 2–3k extra input tokens).

- Google routed `gemini-3.5-flash` to `gemini-3.6-flash`. Flash-Lite answered as requested.
- Raw mode is not told the numeric pace limits, so part of its "can't be followed" rate means "doesn't
  fit our definition of relaxed or moderate".

- The judge is a Claude model and runs only once. Blinding reduces bias but can't remove it.
- All data is fictional. There are no closed days or real opening hours in the ledger.

## 8. Where everything is

| File | What |
|---|---|
| `results/metrics.json` | All numbers, per model and condition |
| `results/validation_sheet.csv` | One row per plan with every issue found (the brief's validation evidence) |
| `results/runs_*.jsonl` | Every raw model answer, with model name, time, tokens and date |
| `python3 server.py` → http://localhost:8765 | Planner (replay or live), Results charts, Ledger |
| `docs/` | Problem canvas, prompt library, responsible-AI review, manual timing sheet |
