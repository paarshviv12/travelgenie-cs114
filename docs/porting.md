# TravelGenie: moving it to another computer and running it

This guide takes you from this Mac to a working copy on any computer: the website, live planning, and
re-running the experiments. Nothing needs to be installed with pip; the project uses Python's
standard library only.

## 1. What you need on the new computer

| Need | Why | Check it with |
|---|---|---|
| **Python 3.9 or newer** | Runs the engine, the server and the scripts | `python3 --version` (Windows: `python --version`) |
| **Claude Code**, recent enough to have `--safe-mode` (built on 2.1.336) | Runs Claude Haiku and the Opus judge, using your Claude login (no Anthropic API key) | `claude --version` |
| **A Gemini API key** | Runs Gemini Flash-Lite (see section 4) | `python3 tools/list_gemini_models.py` |
| **A web browser** | Opens the website | – |

## 2. Make the zip (on this machine)

Make sure no runs are going (`ps aux | grep run.py` shows nothing). Then, from the folder **above** the
project:

```bash
zip -r travelgenie.zip travelgenie-cs114 -x "travelgenie-cs114/.env" "*/__pycache__/*" "travelgenie-cs114/.claude/*"
```

- **`.env` is left out on purpose.** It holds your Gemini key. Never send it to anyone or put it in a
  shared zip.
- **`results/` is included.** It holds every finished run, so the website's saved plans, the demo replay
  and the report numbers all work straight away.

What's inside the project:

| Folder or file | What it is |
|---|---|
| `site/` | The website (index.html, app.js, content.js, art). `site/data.js` is generated; don't edit it |
| `travelgenie/` | The engine: prompts, pre-filter, model clients, checker, rendering |
| `data/` | Ledger (40 experiences), travel table, 30 profiles, pricing |
| `prompts/` | Prompt files grounded v1–v3, raw, judge, addenda |
| `results/` | Every saved run, judge scores, metrics, validation sheet |
| `run.py`, `judge.py`, `analyze.py`, `server.py` | Run experiments, judge, build numbers, serve the website |
| `tools/` | Build the website data, fill expected answers, list Gemini models |
| `docs/` | Report, summaries, this guide |
| `.env.example` | Template for your `.env` |

## 3. Set it up on the new computer

**Step 1.** **Unzip** the file anywhere and open a terminal in the `travelgenie-cs114` folder.

**Step 2.** **Sign in to Claude Code** (once per computer). A browser window opens; finish the sign-in there:

```bash
claude auth login
```

Check that it worked:

```bash
claude auth status
```

**Step 3.** **Create `.env`** from the template, then put your Gemini key in it (section 4):

```bash
cp .env.example .env
```

On Windows use `copy .env.example .env`.

## 4. The Gemini API key

### Where it lives

- In one place only: the file **`.env`** in the project folder (`travelgenie-cs114/.env`), on the line
  `GEMINI_API_KEY=`.
- The code reads it from there when a script or the server starts (`travelgenie/config.py`). It is never
  written into the code, the results or the website.
- `.env` is listed in `.gitignore` and is left out of the zip, so it stays on your computer.
- `.env` starts with a dot, so file browsers hide it. On a Mac press **Cmd + Shift + .** in Finder to
  show hidden files, or open it from the terminal (below).

What `.env` looks like (the key is shortened here):

```
GEMINI_API_KEY=AIzaSy...your-key...
GEMINI_MODEL=gemini-3.5-flash
GEMINI_LITE_MODEL=gemini-3.5-flash-lite
HAIKU_MODEL=haiku
JUDGE_MODEL=opus
TEMPERATURE=0.2
MAX_OUTPUT_TOKENS=4096
CALL_DELAY_S=4
CLAUDE_BIN=claude
```

### How to get a key

**Step 1.** Go to **Google AI Studio** (aistudio.google.com) and sign in with a Google account.

**Step 2.** Choose **Get API key**, then **Create API key**. Pick an existing Google Cloud project or let it
create a new one.

**Step 3.** Copy the key. It's a long string that usually starts with `AIza`.

Free-tier limits are **per Google project and per model**:

- On our account, Gemini Flash allowed only **20 requests per day**. Flash-Lite had its own, separate
  allowance.
- A key from a new project gets fresh limits.
- A second key from the same project shares the old limits.
- Daily limits reset at midnight Pacific time, about 1:30 PM in India.

### How to replace the key

**Step 1.** Open `.env` in a text editor:

```bash
open -e .env
```

On Windows use `notepad .env`. Any text editor works.

**Step 2.** Replace everything after `GEMINI_API_KEY=` with the new key:

- no quotes, no spaces;
- keep it on one line;
- save the file.

**Step 3.** **Restart anything that's running.** The server reads the key when it starts. Stop it with
**Ctrl + C**, then start it again:

```bash
python3 server.py
```

**Step 4.** Check the new key works. This lists the models it can use:

```bash
python3 tools/list_gemini_models.py
```

If this prints an error, the key is wrong or not yet active. Copy it again from AI Studio.

**If a key leaks**, delete it in AI Studio (API keys → delete) and create a new one. Then replace it as
above.

**Changing the model:** edit `GEMINI_LITE_MODEL` (used in the comparison) or `GEMINI_MODEL`. Pick names
from `python3 tools/list_gemini_models.py`. Keep `gemini-3.5-flash-lite` if you want your numbers to
match the report.

### Claude needs no key

Claude Haiku and the Opus judge run through Claude Code and use your Claude login. If you see
*"Failed to authenticate: OAuth session expired"*, the login has expired. Run `claude auth login` again.

## 5. Run the website

```bash
python3 server.py
```

Then open **http://localhost:8765**.

- **Website** (`/`):
    - **Planner:** replay any of the 30 travellers, or change budget, days or needs and press
      **Plan live**.
    - **Experiment:** both models side by side.
    - **Validation:** the 7 checks on every plan.
    - **Findings / Research:** all the numbers.
    - **Report:** the deliverables checklist.
- **Lab view** (`/lab`): the plain engine view, for quick side-by-side replays.
- **Stop the server:** press **Ctrl + C** in the terminal.
- **Port already in use:** run `python3 server.py 8800`, then open http://localhost:8800.
- **Without the server:** opening `site/index.html` directly works for everything except **Plan live**.

**Viva demo in four steps:**

**Step 1.** Open P07 in the planner and show the saved plan with all 7 checks.

**Step 2.** Change the budget to ₹4,000 and press Plan live. The code flags anything that no longer fits.

**Step 3.** Open P30 (the trap) and show Haiku vs Flash-Lite side by side.

**Step 4.** Open Findings for the answer to the business question.

## 6. Run the experiments again (optional)

Every result is appended to `results/runs*.jsonl` as it arrives. Re-running a command skips anything
already saved, so a crash or a used-up quota never costs a rerun.

```bash
# offline test, no API calls
python3 run.py --models mock-a --profiles first3 --out runs_zztest.jsonl
```

```bash
# Claude Haiku, 4 calls in parallel, one results file per job
python3 run.py --models haiku --mode grounded --prompt v3 --workers 4 --out runs_haiku_v3.jsonl
```

```bash
# Gemini Flash-Lite, one call at a time (free-tier limits)
python3 run.py --models gemini-lite --mode grounded --prompt v3 --out runs_gemini_lite_v3.jsonl
```

```bash
# blind judge, then the numbers, then the website data
python3 judge.py --models haiku,gemini-lite --mode grounded --prompt v3 --workers 6
```

```bash
python3 analyze.py
```

```bash
python3 tools/build_site_data.py
```

Always run `analyze.py` and then `tools/build_site_data.py` after new runs. Otherwise the website keeps
showing the old numbers. Delete `results/runs_zztest.jsonl` after the offline test.

**Don't run the same jobs on two computers at once.** Both would fill the same gaps, and you'd have to
merge two `results/` folders by hand.

## 7. Troubleshooting

| What you see | What it means | Fix |
|---|---|---|
| `Failed to authenticate: OAuth session expired` | Claude Code login expired | `claude auth login` |
| `claude CLI not found` | Claude Code isn't installed or isn't on the PATH | Install Claude Code, or put its full path in `.env` as `CLAUDE_BIN=...` (find it with `which claude`; Windows: `where claude`) |
| `GEMINI_API_KEY missing in .env` | No key, or `.env` isn't in the project folder | Section 4 |
| `STOPPED: daily quota used up` | Free tier's requests-per-day for that model are used up | Wait for the reset (about 1:30 PM IST), or use a key from another Google project. Then re-run the same command |
| `gemini 503, retry in …` | Google's servers are busy | Nothing: it retries by itself |
| `HTTP 404 … no longer available to new users` | That model name is closed for your account | Pick another from `python3 tools/list_gemini_models.py` and set it in `.env` |
| `Address already in use` | Port 8765 is taken | `python3 server.py 8800` |
| Website shows old numbers | Site data wasn't rebuilt | `python3 analyze.py && python3 tools/build_site_data.py`, then reload |
| Windows: `python3` not found | Windows names it `python` | Use `python` in every command |
