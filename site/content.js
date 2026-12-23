/* TravelGenie site copy. Hand-written text only; every number on the site comes from data.js,
   which tools/build_site_data.py generates from the engine's results. */
window.TG = {};

TG.TYPES = { budget: "Budget", family: "Family", solo: "Solo", weekend: "Weekend", adventure: "Adventure" };
TG.PACE_LABEL = { relaxed: "Relaxed", moderate: "Moderate", packed: "Packed" };
TG.MODEL_LABEL = { haiku: "Claude Haiku", "gemini-lite": "Gemini Flash-Lite" };
TG.PRESETS = ["P07", "P13", "P15", "P24", "P06", "P30"];

TG.WORDS = [
  { h: "What it is", items: [
    ["An itinerary engine for a Jaipur travel company", "A consultant enters a traveller's budget, days, group, interests and needs, and gets a day-by-day plan built only from the company's own ledger of 40 experiences."],
    ["One AI call, everything else in code", "Code turns the request into hard limits and a short list of suitable experiences. The AI only chooses and orders them by ID. Code then checks budget, time, pace and needs."],
    ["A ledger, not the open web", "Names, prices and durations always come from the ledger. Anything the AI invents is caught, because an unknown ID or a custom item stands out immediately."] ] },
  { h: "Who it's for", items: [
    ["Consultants preparing quotes", "They get a checked first draft in seconds and spend their time confirming, not building from scratch."],
    ["Travellers comparing options", "Changing the budget, days or pace shows straight away what is realistic."],
    ["Reviewers checking AI output", "Every plan lists the checks it passed and failed, and marks every figure as ledger, estimate or unverified."] ] },
  { h: "What it takes care of", items: [
    ["Plans that fit the money", "Activity prices are multiplied by group size and cab fares are added before the total is compared with the budget."],
    ["Days that fit the clock", "Activity hours plus travel between areas must fit the pace: 6, 8 or 10 hours, with 2, 3 or 4 activities a day."],
    ["Needs respected", "Children, wheelchair users and limited walking remove unsuitable entries before the AI sees them, and the check confirms it after."],
    ["Nothing made up", "Unknown IDs, custom activities, invented opening hours and hotel prices are flagged, never hidden."],
    ["Clear AI labels", "Every plan is marked as an AI suggestion to verify before booking. Sponsored entries are always labelled."] ] }
];

/* Bookshelf problems. pts = the spine outline in the 1338 x 736 bookshelf picture. */
TG.PROBLEMS = [
  { t: "Unrealistic travel itineraries", pts: "188,146 273,146 279,706 194,706",
    p: "Plans that read well but ignore the clock: five sights in a 'relaxed' day, or a fort, a museum and a safari with no time to get between them.",
    fix: "Each day's activity hours plus travel between zones must fit the pace limit, and the time check fails any day that runs over." },
  { t: "Budget overruns", pts: "283,2 368,3 373,706 289,706",
    p: "A ₹12,000 family weekend quietly becomes ₹19,000 once four entry tickets and the cabs are added up.",
    fix: "Code multiplies every ledger price by the group size and adds estimated cab fares, then compares the total with the budget. Over budget fails." },
  { t: "Time-consuming planning", pts: "378,0 516,0 526,706 386,706",
    p: "Consultants rebuild every itinerary from notes and browser tabs, for every single enquiry.",
    fix: "One AI call returns a checked draft in seconds; the consultant reviews the flagged checks instead of starting from a blank page." },
  { t: "Generic travel recommendations", pts: "518,112 600,97 713,690 637,701",
    p: "A solo photographer and a family with a five-year-old get the same top-ten list of attractions.",
    fix: "The pre-filter ranks ledger entries by the traveller's own interests, so two travellers get different shortlists before the AI even starts." },
  { t: "Unverified costs & timings", pts: "858,99 951,127 851,527 763,498",
    p: "Ticket prices, opening hours and restaurant names stated with total confidence, even when they are made up.",
    fix: "The AI returns ledger IDs only. Prices shown always come from the ledger; anything outside it is marked unverified and fails the ledger check." },
  { t: "Unfeasible daily schedules", pts: "955,40 1060,40 1086,516 979,516",
    p: "A sunset viewpoint at 11 am, or a four-hour show squeezed into a two-hour evening.",
    fix: "Every entry has allowed slots (morning, afternoon, evening) and every slot has a fixed number of hours. Wrong or overfull slots fail." },
  { t: "Ignored traveller preferences", pts: "1087,119 1164,117 1169,519 1089,519",
    p: "A wheelchair user sent up fort ramparts, or a late-night show for a family whose kids sleep early.",
    fix: "Kids, wheelchair and limited-walking needs remove unsuitable entries before the AI sees them; the avoid list does the same for late nights and early mornings." },
  { t: "Unplanned expenses", pts: "1172,119 1223,117 1227,513 1180,513",
    p: "Cab rides between sights that never appear in the plan but always appear on the bill.",
    fix: "Estimated cab fares between zones are part of every total, one cab per four people, shown separately from the activity costs." }
];

TG.STATIONS = [
  { n: "Input", what: "The traveller's budget, days, group, pace, interests, needs, things to avoid and must-see wishes arrive as one JSON object from the form.", check: "Every traveller has the same shape, so the same code serves the website and the 30-traveller test file.", prompt: "None yet: this is the raw request." },
  { n: "Query expansion", what: "Code fills the prompt template: group budget, per-person pricing, hours and activities per day, slot hours, needs, avoid list and the exact output format.", check: "Limits are computed by code, not left for the AI to work out.", prompt: "Grounded v3 template, plus one line per stated trip type and need." },
  { n: "Ledger pre-filter", what: "Entries that break a need, hit the avoid list or cost more than the budget on their own are dropped. The rest are ranked by interest and 15 to 22 go to the AI as compact rows.", check: "The model can only pick suitable, affordable entries. The sponsored flag is never sent.", prompt: "None: plain code." },
  { n: "One AI call", what: "The model returns ledger IDs and a time slot for each, day by day, as structured JSON. This is the only AI step.", check: "Output must match the JSON schema. A CUSTOM item is allowed but always flagged.", prompt: "Grounded v3 (system + user), identical for both models." },
  { n: "Feasibility check", what: "Code checks every plan: unknown IDs and custom items, total cost against budget, hours per day with travel, activities per day, slots, needs and the avoid list.", check: "Yes-or-no facts, so code is exact and costs nothing.", prompt: "None: plain code (checker.py)." },
  { n: "Final output", what: "IDs become ledger names, places, prices and notes. Every plan carries the AI-suggestion label, Sponsored tags and the result of every check.", check: "Figures shown come from the ledger, never from AI-written text.", prompt: "None: rendering only." }
];

TG.PROMPT_INFO = [
  { id: "grounded_v3", group: "Prompts the engine sends", title: "Grounded v3 (final)", purpose: "The prompt both models received for the final comparison: hard limits computed by code, the travel table for the zones in play, trip-type and needs lines, a self-check, and the ledger rows to pick from." },
  { id: "grounded_v2", group: "Prompts the engine sends", title: "Grounded v2", purpose: "Improvement 1 over v1: the limits are worked out by code and stated explicitly, plus rules against inventing hotel prices, timetables or opening hours." },
  { id: "grounded_v1", group: "Prompts the engine sends", title: "Grounded v1", purpose: "The first grounded version: the ledger list and the output format, with no explicit limits." },
  { id: "raw_v1", group: "Baseline", title: "Raw: AI alone", purpose: "No ledger and no limits: the request and the names of the 8 areas only. This answers the Variant D question about AI on its own." },
  { id: "judge_v1", group: "Evaluation", title: "Blind judge", purpose: "One pass by Claude Opus scoring theme, pace, needs and closeness to a reference answer. The two models are hidden as A and B in shuffled order." },
  { id: "type", group: "Trip-type and needs lines", title: "Trip types", purpose: "One line per stated trip type, added in v3. Chosen from what the traveller stated, never from age or gender." },
  { id: "needs", group: "Trip-type and needs lines", title: "Needs", purpose: "One line per stated need, added in v3." }
];

TG.IMPROVEMENTS = [
  { title: "From a bare list to limits computed by code (v1 → v2)",
    before: "Make a $days-day itinerary. For each activity give its id and slot (morning, afternoon or evening).",
    after: "Hard limits (all must hold):\n- Days: exactly $days.\n- Group size: $group_size people. Prices are per person, so an activity costs price x $group_size.\n- Total budget for the whole group: INR $budget …\n- At most $max_per_day activities per day and at most $max_hours hours per day including travel.\n- Use each activity once, only in a slot it allows …\n- Special needs: $needs. Avoid: $avoid.",
    why: "In v1 the model had to work out per-person pricing, pace limits and slot hours itself, and most failures were too many activities, over budget and over time.",
    from: "v1", to: "v2" },
  { title: "From limits to a plan that has to fit the map (v2 → v3)",
    before: "(no travel information; no self-check)",
    after: "Each day starts and ends at the customer's stay zone: $stay_zone. Keep each day's activities in nearby zones.\nTravel between zones (zone-zone: hours, INR per cab):\n$travel_rows\n…\nBefore answering, add up each day's hours and the total cost. If not everything fits, keep the plan inside the limits and say in note what was left out.",
    why: "Travel time between areas was the main hidden cause of over-long days, and the self-check stops the model claiming a plan fits when it doesn't.",
    from: "v2", to: "v3" }
];

TG.RULES = [
  ["ledger", "Ledger only", "Every activity must be a ledger ID. Unknown IDs, custom items, and (in raw mode) unmatched places or invented opening hours, hotel prices and timetables fail."],
  ["budget", "Budget", "Ledger price × group size, plus estimated cab fares between zones, must not exceed the budget."],
  ["time", "Hours per day", "Activity hours plus travel from and back to the stay zone must fit the pace: 6, 8 or 10 hours."],
  ["pace", "Activities per day", "At most 2, 3 or 4 activities a day for a relaxed, moderate or packed pace."],
  ["slots", "Time slots", "Each activity in a slot it allows; morning 4 h, afternoon 5 h, evening 4 h; nothing booked twice."],
  ["needs", "Needs", "Children, wheelchair users and limited walking only get suitable entries."],
  ["avoid", "Avoid list", "No late-night entries or early mornings for travellers who asked to avoid them."]
];
TG.RULE_OF = {
  made_up_id: "ledger", custom_item: "ledger", unsupported_place: "ledger", invented_fact: "ledger",
  over_budget: "budget", over_time: "time", wrong_day_count: "time", too_many_per_day: "pace",
  slot_overflow: "slots", slot_not_allowed: "slots", duplicate: "slots",
  needs_violated: "needs", avoid_violated: "avoid"
};

TG.RESPONSIBLE = [
  { h: "Cultural sensitivity", p: "Places are described by what visitors can do and see, never by stereotypes about the people who live there.", how: "Ledger entries carry cultural notes (temple dress codes, shoes off, photography limits, bargaining) shown on every plan." },
  { h: "Accessibility", p: "Many forts and old-city lanes involve steps, slopes and uneven stone.", how: "Wheelchair and limited-walking needs keep only step-free entries. In grounded mode no plan broke a need; AI alone did for 7 of 30 travellers." },
  { h: "Travel safety and welfare", p: "Late evenings, adventure activities and animal rides carry real risk.", how: "No elephant rides in the ledger. Adventure entries are excluded for young children, and late-night entries can be avoided." },
  { h: "Privacy", p: "Every traveller here is fictional. The engine needs no name, phone number or ID.", how: "Only the trip preferences are sent to the model. All 30 profiles are invented." },
  { h: "Transparency", p: "Each plan says which model made it, which figures come from the ledger and which are estimates.", how: "Sponsored entries are always tagged and the sponsored flag is never sent to the model: both models picked them at the rate they were offered." },
  { h: "Limits of the AI", p: "Models can be confidently wrong: one claimed 'within budget' on a plan nearly three times over.", how: "TravelGenie produces a draft for a consultant to confirm, not a booking. Every plan is labelled an AI suggestion to verify." }
];
