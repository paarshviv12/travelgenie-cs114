# Problem canvas and workflow

## Problem canvas

| | |
|---|---|
| **Customer** | TravelGenie (Jaipur) consultants, and the travellers they plan for |
| **Problem** | Making a personalised itinerary by hand is slow. AI drafts can contain plans that don't work (too long, over budget) or claims that aren't backed by anything (invented places, prices, timings) |
| **Question (Variant D)** | How often does AI give unrealistic or unsupported travel recommendations, and how much can a grounded pipeline reduce that? |
| **Input** | Customer JSON: budget, days, pace, group, interests, needs, things to avoid, must-see wishes. 30 fictional profiles |
| **Knowledge** | Company ledger: 40 experiences across 8 places in Jaipur (fictional prices and durations), plus an estimated zone-to-zone travel table |
| **AI's job** | Choose and order experiences (one call per customer). Nothing else |
| **Code's job** | Prompt filling, pre-filter, all checks (budget, time, pace, slots, needs, made-up IDs), rendering ledger facts |
| **Output** | Day-by-day itinerary JSON, labelled "AI suggestion, verify before booking". Every price is marked verified (ledger) or estimated |
| **Success measures** | Unsupported rate, infeasible rate, needs violations, interest coverage, closeness to ideal picks, judge fit score, latency, tokens, cost, consistency |
| **Constraints** | Free-tier limits, fictional data only, no real personal data sent to any API |
| **Risks** | Made-up places, prices and timings; stereotyping; ignoring accessibility; hidden paid placement |

## Workflow

```mermaid
flowchart LR
    A[Customer preferences<br/>JSON from UI] --> B[Query expansion<br/>prompt template - code]
    B --> C[Destination selection<br/>ledger pre-filter - code]
    C --> D[Itinerary generation<br/>ONE AI call - IDs + slots]
    D --> E{Feasibility check<br/>code}
    E -->|pass| F[Final itinerary<br/>ledger details + labels]
    E -->|issues| G[Validation sheet<br/>issues recorded]
    G --> F
```

How this maps to the brief's chain (preferences, destination selection, itinerary generation,
feasibility check, final itinerary):
- **Preference analysis** is step 2: code turns the JSON into explicit limits (budget for the group,
  hours per day, activities per day, needs).
- **Destination selection** is step 3: code narrows 40 experiences to the 15–22 that fit.
- **Itinerary generation** is step 4: the only AI step.
- **Budget estimation and feasibility validation** is step 5: code. These are yes/no facts, so an LLM
  adds cost and error without adding value. The prompt chain is therefore one LLM link inside a
  deterministic chain.
