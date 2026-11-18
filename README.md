# Job Search Copilot

[![CI](https://github.com/mehulp/job-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/mehulp/job-copilot/actions/workflows/ci.yml)

A command-line tool that helps an engineering manager prepare for one specific job. It reads a job description
and a CV, scores the fit two ways (by keywords and by meaning), finds the interview stories that match the role
best, and runs a small tool-using agent that drafts tailored CV bullets and a recruiter message using only
facts already in the CV. It is built to be inexpensive, checkable and safe to run: every model call goes through
one wrapper, a price list, task routing and an answer cache keep the cost visible, guardrails and a golden-set
eval check the results, the agent's file access is fenced to `data/`, and the whole flow runs offline on sample
data with no API key.

## Quickstart (2 minutes)

```bash
git clone https://github.com/mehulp/job-copilot.git
cd job-copilot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 -m copilot demo
```

That runs the whole flow on invented sample data. It needs no API key, no `.env` file and no model download,
and bills nothing. To see the guardrails, and the tests:

```bash
python3 -m copilot demo --guardrails
pip install -r requirements-dev.txt
python3 -m pytest
```

To use the commands that call the model (`summarise`, `extract`, `compare`, `agent`, `--live`), add your API key.
`.env.example` shows the one setting needed. Copy it, then type your key after the `=`:

```bash
cp .env.example .env
```

`.env` is git-ignored, so the key stays on your machine. `.env.example` holds only the name, never a value.

## What the demo shows

`python3 -m copilot demo` runs six labelled steps. This is the real output, trimmed with `...`:

```text
JOB COPILOT DEMO: offline replay of recorded sample answers
No API key used, nothing billed. Answers marked (recorded) are hand-written sample output.
Embeddings: stand-in embedder (hashed character n-grams: lexical, not semantic)

STEP 2/6  Keyword fit score
  Fit 14%: 24 of 171 job keywords appear in the CV
  Biggest gaps: accountable, apis, applications, architects, assisted, availability, azure, bachelor ...

STEP 3/6  Semantic fit: requirements against CV bullets
  7 must-have requirements (recorded extraction)
  0.52  Experience leading teams that build and operate cloud-native,...
        best bullet: Led 12 engineers building a multi-tenant platform on AWS.
  ...
  Covered at 0.25: 29% of the must-haves

STEP 4/6  Best matching interview stories (retrieval)
  Searched 5 stories, using the whole job description as the query
  0.49  Passing a security audit without freezing delivery  [sample-security-audit]
  0.45  Handling friction between two senior engineers  [sample-team-conflict]
  0.43  Helping a senior engineer step up to staff level  [sample-growing-senior-engineer]

STEP 5/6  An agent picks tools and drafts the application
  2 model turns, tools run: score_fit, best_stories, list_cv_bullets
  ...
  CV bullets, reworded for this job
  - Led 12 engineers building a multi-tenant cloud platform on AWS, the kind of shared platform this role owns.
  ...
  Grounding check: every number in the answer comes from the CV or a tool result.

STEP 6/6  Spend
  nothing billed. If run live: about 2,756 tokens in, 894 out, around $0.0065 (estimated from text size) | 0.02s offline
```

Offline mode is a **replay**. The model's answers for requirement extraction and story advice come from a
hand-written file, `data/sample/demo_recording.json`, replayed through the same `CachedAsk` layer the real
code uses. The agent's tool-use turns are scripted, but its three tools run for real. The embedder is a small
stand-in that compares spelling, not meaning. All of this is labelled on screen. With `--live` and an
`ANTHROPIC_API_KEY` in `.env`, the demo calls the real model and the local embedding model instead; without a
key, `--live` says so and falls back to the replay.

## Architecture

```mermaid
flowchart TD
    JD[/job description/] --> CLI
    CV[/CV, JSON/] --> CLI
    ST[/stories, JSON/] --> CLI

    CLI["cli.py<br/>score, extract, semantic, index, match-stories,<br/>compare, agent, eval, demo, metrics, tracker"]

    CLI --> KW["keywords.py + scoring.py<br/>keyword fit"]
    CLI --> EX["extract.py<br/>requirements as validated JSON"]
    CLI --> EM["embeddings.py<br/>cosine similarity, best matches, coverage"]
    CLI --> VS["vectorstore.py + rag.py<br/>story index, retrieval, advice"]
    CLI --> AG["agent.py<br/>tool loop"]
    CLI --> DB["db.py + models.py<br/>SQLite application tracker"]
    CLI --> DM["demo.py + offline.py + metrics.py<br/>recorded answers, stand-in embedder"]

    AG --> TL["tools.py<br/>score_fit, best_stories, list_cv_bullets<br/>paths checked by safe_path"]
    MCP["mcp_server.py<br/>the same tools over MCP"] --> TL

    EX --> LLM["llm.py<br/>the only code that calls the model"]
    VS --> LLM
    AG --> LLM
    CO["cost.py<br/>prices, task routing, CachedAsk"] -. wraps ask .-> LLM
    EV["evals.py<br/>golden set, grounding check,<br/>safe_path, redaction"] -. checks .-> TL
    DM --> CO
```

## Guardrails

`python3 -m copilot demo --guardrails` shows all three. They live in `copilot/evals.py` and `copilot/tools.py`.

- **File access stays inside `data/`.** The agent's and the MCP server's tools resolve every path and refuse
  anything outside `data/`. This one is wired in: `../.env` is blocked whichever client asks.
- **Contact details are redacted.** `redact_contact` turns emails and phone numbers into `[email]` and `[phone]`.
- **Invented numbers are flagged.** `ungrounded_numbers` lists numbers in an answer that are not in the evidence
  (for example, "cut cycle time by 40%" when nothing says 40).

Redaction and the grounding check are building blocks. The demo applies the grounding check to the agent's
answer; the older `agent` command does not yet.

## MCP

The three tools are also an MCP server, so any MCP client can call them. `demo/mcp_demo.md` has the exact
commands for Claude Code and other clients, using a sample-data server (`demo/mcp_sample_server.py`) so
your private CV is never exposed. A small client, `python3 demo/mcp_client_demo.py`, lists the tools, calls
two of them and shows the path guard refusing `../.env` over real stdio.

## Results

Measured on the invented sample data, offline, by `python3 -m copilot metrics`. **These are sample-data
results, not benchmarks.**

| What | Result |
| --- | --- |
| Fit scorer on the golden set (4 hand-labelled cases) | 3 of 4 pass (75%) |
| The failing case | `python go rust java`: 1 of 4 words match (25%), labelled "partial", scored "weak" at the 40% cut |
| Keyword fit, sample CV against sample job | 14% (24 of 171 job keywords) |
| Semantic coverage, 7 must-haves at 0.25 | 29% (stand-in embedder, so this is lexical) |
| Estimated cost of one demo run if run live | about $0.0065 (2,756 tokens in, 894 out; estimated at 4 characters per token; haiku for the text calls, sonnet for the agent) |
| Grounding check on the agent's answer | passes: every number comes from the CV or a tool result |
| Time for one offline demo run | about 20 ms on one machine, one run (replay and local computation only, no model time) |
| Tests | 130 offline tests, plus 1 slow test that runs the MCP client over real stdio |

The failing golden case is kept as it is. It is an open question about the label or the scorer, and moving the
cut to make it pass would only change the yardstick.

## Commands

All commands: `python3 -m copilot <command>`. Run `python3 -m copilot <command> --help` for options.

| Command | What it does | Needs |
| --- | --- | --- |
| `demo [--live] [--guardrails]` | The whole flow on sample data | nothing (a key for `--live`) |
| `metrics` | Golden-set result, estimated cost and latency of one demo run | nothing |
| `score --jd FILE [--cv FILE] [--top N]` | Keyword fit between a CV and a job description | nothing |
| `eval [--golden FILE]` | Check the fit scorer against hand-labelled cases | nothing |
| `stories [--file FILE] [--theme T]` | List your stories | nothing |
| `add`, `list`, `status` | Track applications in a local SQLite database | nothing |
| `summarise --jd FILE` | Five-line summary of a job description | API key |
| `extract --jd FILE [--out FILE]` | The job's requirements as validated JSON | API key |
| `compare --jd FILE [--models ...]` | The same task on several models, with tokens and time | API key |
| `agent --jd FILE` | The tool-using agent, on your own CV and stories | API key |
| `semantic --requirements FILE [--cv FILE]` | Match requirements to CV bullets by meaning | local embedding model |
| `index [--stories FILE]` | Build a search index of your stories | local embedding model |
| `match-stories --requirements FILE [--explain]` | Your best stories for a job | local embedding model (`--explain`: API key too) |

The MCP server runs with `python3 -m copilot.mcp_server`.

Commands that need a key read `ANTHROPIC_API_KEY` from a `.env` file, which is git-ignored (start from
`.env.example`, see the quickstart). The local embedding
model (`BAAI/bge-small-en-v1.5`) downloads the first time it is used.

## Limits and next steps

- **The keyword score is crude.** It counts shared words. The golden set shows it: one of four cases fails, and
  it is not clear yet whether the label or the cut is wrong.
- **The demo's offline mode is a replay**, not a measurement of model quality. Its answers are hand-written,
  and its embedder compares spelling, not meaning. `--live` is implemented and tested with fake clients, but it
  was not exercised against the real API while the demo was built.
- **Searching with a whole job description favours people stories** (conflict, mentoring) over delivery
  stories. The real model showed the same pattern on real data. Searching per requirement may do better.
- **The guardrails are narrow.** The grounding check reads digits only, so "fifty" passes. The redaction patterns
  cover common email and phone formats. Redaction is not applied to any command's output yet.
- **Routing and caching are not wired into the older commands.** `cost.py` provides a price list, task
  routing and `CachedAsk`. The demo uses them; `summarise`, `extract`, `compare` and `agent` still call the
  default model directly.
- **The thresholds are uncalibrated.** 0.6 for the real embedding model and 0.25 for the stand-in were chosen by
  hand, from very little data.
- **Small samples.** One CV, five stories, four golden cases.
- **Two early practice scripts predate the CLI.** `show_stories.py` lists stories with their themes, and
  `try_models.py` shows the `Job` and `Application` classes (it ends with an error on purpose, to show an invalid
  status being refused). Both now read the sample data. A third early script was removed: the `score` command
  does the same thing. The `check*.py` and `try_*.py` scripts that use only fakes or sample data still run, and
  their checks are now tests.

Next steps worth doing: more golden cases and a calibrated cut; search per requirement; route and cache every
command; apply redaction and the grounding check to command output; handle spelled-out numbers in the
grounding check; try the MCP server in a real client.

## How I built it

<!-- The numbering of these 16 steps is inferred from the code and file dates, not from a record. Confirm before publishing. -->

1. Keyword extraction and a fit score (`keywords.py`, `scoring.py`).
2. CV and story data as JSON, with clear errors for bad files (`storage.py`, `cvdata.py`).
3. A command-line interface (`cli.py`).
4. A SQLite application tracker (`models.py`, `db.py`).
5. One wrapper for model calls, with readable errors (`llm.py`).
6. Job-description summaries with the model (`summarise.py`).
7. Structured extraction: JSON from the model, validated, with a retry (`extract.py`).
8. Embeddings and cosine similarity, with a local model (`embeddings.py`).
9. Semantic matching of requirements to CV bullets, with a coverage score (`semantic`).
10. A searchable story index (`vectorstore.py`, `index`).
11. Retrieval of the best stories for a job (`retrieve`, `match-stories`).
12. Retrieval-augmented advice, and side-by-side model comparison (`rag.py`, `compare.py`).
13. A tool-using agent loop with three tools (`agent.py`, `tools.py`).
14. The same tools as an MCP server (`mcp_server.py`).
15. Evals and guardrails: golden set, grounding check, path guard, redaction (`evals.py`).
16. Cost control: a price list, task routing and an answer cache (`cost.py`).

Then the polish: offline tests, CI, a one-command demo, and metrics. Design choices are in
[docs/DECISIONS.md](docs/DECISIONS.md). A timed demo script is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Project layout

- `copilot/` the package: scoring, model wrapper, extraction, embeddings, retrieval, agent, tools, MCP server,
  evals, cost, demo and metrics, and the command line
- `data/sample/` invented sample data (CV, job description, stories, golden cases, the demo recording)
- `tests/` the offline test suite. `check*.py` and `try_*.py` are the original step-by-step check scripts
- `demo/` the MCP demo, and the script that regenerates the recorded answers
- `docs/` the demo script, design decisions, the polish plan, and notes

## Privacy

The repository contains only invented sample data. Your CV, stories, job descriptions, database, story index and
API key stay out of git through `.gitignore` (`data/*` except `data/sample/`, and `.env`). The tests and the
demo read only `data/sample/`, and the tests block any call to the real API.
