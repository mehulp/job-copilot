# Job Copilot: project guide

One reference page for understanding and using the project. First written on 2026-11-18 from the code on branch
`polish-demo`, and updated the same day after the cleanup commits listed in section 10. Where the code and your step
list disagree, this guide trusts the code and says so.

**How it was checked.** I read every tracked file, mapped every import with a script, read the git history, and ran
only offline commands and the check scripts that use fakes or sample data. I never opened `.env`. I looked at your
private files in `data/` only by structure (sizes, line counts, key names), never their values. Section 6 marks what I
ran and what I did not. The last section lists everything I could not verify.

---

## 1. What this is

Job Copilot is a command-line tool that helps you prepare for one specific job application.
You give it a job description and your CV. It tells you how well they match, which of your interview stories fit the role best, and it can draft tailored CV bullets and a recruiter message.
It checks the match two ways: by counting shared keywords, and by comparing *meaning* using embeddings (lists of numbers that stand for what a text says).
For the writing parts it calls an AI language model (Claude) through one wrapper, with guardrails, tests and cost tracking around it.
It is for an engineering manager applying to several roles, who is tired of re-reading each posting from scratch and does not want an AI to invent facts about their career.

---

## 2. The big picture

How one job description flows through the project. Boxes show the real file names.

```mermaid
flowchart LR
    JD[/"Job description (.txt)"/]
    CV[/"CV (.json)"/]
    ST[/"Stories (.json)"/]

    subgraph kw["Keyword path (works offline)"]
        KW["keywords.py<br/>text to a set of words"]
        SC["scoring.py<br/>fit_score: percent, matched, missing"]
    end

    subgraph meaning["Meaning path"]
        EX["extract.py (calls the model)<br/>job to a list of must-haves"]
        EM["embeddings.py<br/>text to numbers, cosine similarity"]
        VS["vectorstore.py<br/>story index and search"]
    end

    subgraph write["Writing path (calls the model)"]
        RG["rag.py<br/>advice on the best stories"]
        AG["agent.py + tools.py<br/>model picks tools, drafts the application"]
    end

    LLM["llm.py<br/>the only door to the model"]

    JD --> KW --> SC --> R1(["Fit percent and gaps"])
    CV -->|"cvdata.cv_to_text"| KW
    JD --> EX --> EM
    CV -->|"cvdata.cv_evidence"| EM --> R2(["Coverage of must-haves"])
    ST --> VS
    JD --> VS --> R3(["Best stories"])
    VS --> RG --> R4(["Advice text"])
    AG -->|"tool: score_fit"| SC
    AG -->|"tool: best_stories"| VS
    AG --> R5(["Tailored bullets and a recruiter message"])
    EX --> LLM
    RG --> LLM
    AG --> LLM
    CLI["cli.py<br/>every command starts here"] -.-> JD
    CLI -->|"add, list, status"| DB[("db.py + models.py<br/>SQLite tracker")]
    MCP["mcp_server.py<br/>same tools for other apps"] --> AG
```

Reading it: the keyword path needs nothing but your files. The meaning path needs a small embedding model on
your machine, plus the AI model for `extract.py`. The writing path needs the AI model.
(The MCP server reaches the same tools the agent uses, `tools.py`, not the agent itself.)

---

## 3. Build timeline

**How this is ordered.** Git only has three commits for your own work, so it cannot separate most steps:

| Commit | Date | Contains |
| --- | --- | --- |
| `ef64f67` "Week 1" | 2026-10-29 | steps 1 to 7 together |
| `41fd9d1` "Step 12 done" | 2026-11-16 | steps 8 to 12 together |
| `fb0d86f` | 2026-11-18 | steps 13 to 16 together (never committed until the polish work; it was committed unchanged) |

To separate the steps I used the dates of the small check and try scripts (`try_extract.py`, `try_rag.py`, and so on),
which are reliable, and file dates, which are only hints (saving a file again can reset its "created" date).

| Step | File(s) created or changed | What it does | New idea it taught |
| --- | --- | --- | --- |
| 1 Python basics: project setup and keyword fit checker | `copilot/keywords.py`, `scoring.py`, `textio.py` | Turns text into a set of meaningful words and scores how many job words appear in the CV | Sets and set maths (`&`, `-`), regular expressions, small functions |
| 2 Functions and modules: split into a package | `copilot/__init__.py` | Makes `copilot/` a package, so the pieces can import each other | Imports and packages |
| 3 Files and JSON: CV and stories as data | `copilot/storage.py`, `cvdata.py`, `show_stories.py`, `data/sample/cv.json`, `stories.json` (and an early `fit_score.py`, since removed: the `score` command replaces it) | Reads and writes JSON; flattens a CV into text; an early script that lists stories with their themes | JSON as data, dictionaries and lists, separating data from code |
| 4 Classes: Job and Application | `copilot/models.py`, `try_models.py` | `Job` and `Application` with rules on status | Dataclasses, methods, validating input |
| 5 Errors and command-line arguments: the CLI | `copilot/cli.py`, `__main__.py`, `storage.py` (custom error) | The `score` and `stories` commands, friendly error messages, and `python3 -m copilot` itself | `argparse` subcommands, exceptions, exit codes, running a package |
| 6 Persistence: SQLite tracker | `copilot/db.py`, `cli.py` (`add`, `list`, `status`) | Saves applications in a local database | SQL, `?` placeholders, transactions |
| 7 Git and README: publish week 1 | `.gitignore`, `README.md`, first commit | Keeps private data and secrets out of git | Version control, `.gitignore`. No Python code |
| 8 First LLM call: summarise a job description | `copilot/llm.py`, `summarise.py`, `requirements.txt` | One wrapper for model calls, and a five-line job summary | API key from the environment, system vs user prompt, tokens, error handling |
| 9 Structured output: extract requirements as JSON | `copilot/extract.py`, `try_extract.py` | Asks the model for JSON, checks it, retries once | Validating model output, code fences, retries |
| 10 Embeddings: semantic fit score | `copilot/embeddings.py`, `try_embeddings.py`, `cvdata.cv_evidence`, `cli.py` (`semantic`) | Turns text into numbers, compares by meaning, scores coverage | Vectors, cosine similarity, a local model, passing a fake function for testing |
| 11 Vector search and RAG: retrieve best stories | `copilot/vectorstore.py`, `rag.py`, `try_rag.py`, `cli.py` (`index`, `match-stories`) | Builds a story index, finds the closest stories, asks the model how to use them | Top-k search, building a prompt from retrieved text, citing by id |
| 12 Compare two models | `copilot/compare.py`, `try_compare.py`, `cli.py` (`compare`) | Runs one task on several models and shows tokens and time | Measuring cost and speed side by side |
| 13 Tool use and agent | `copilot/agent.py`, `tools.py`, `try_agent.py`, `cli.py` (`agent`) | The model chooses tools in a loop and writes the final answer | Tool schemas, the agent loop, errors returned as data, a step limit |
| 14 MCP server | `copilot/mcp_server.py`, `check14.py`, `check14_client.py` | Offers the same tools to any compatible app | A standard protocol, schema built from a function signature |
| 15 Evaluations and guardrails | `copilot/evals.py`, `check15.py`, `data/sample/golden_fit.json`, `cli.py` (`eval`), `tools.py` (path guard) | A hand-labelled test set, a number check, a path guard, redaction | Golden sets, not tuning to the test, grounding, safe paths |
| 16 Cost, caching and routing | `copilot/cost.py`, `check16.py` | Price list, task-to-model routing, an answer cache, prompt-cache maths | Cost per call, cheap-by-default, caching |
| After 16 (polish) | `tests/`, `.github/workflows/ci.yml`, `copilot/demo.py`, `offline.py`, `metrics.py`, `demo/`, README and `docs/` | Offline tests, CI, a one-command demo, metrics, docs | Testing without paying, replaying recorded answers |
| After 16 (cleanup) | `fit_score.py` removed; leftover exercise comments removed from `copilot/`; `copilot/llm.py` (cut-off replies now raise an error); `.env.example`; `tests/test_llm.py` | Closes the gaps this guide first listed | Failing loudly instead of returning partial text; a safe template for secrets |

**Where the code and your step list differ**

The step names above are the ones from your tracker. The README's "How I built it" list uses the same names.

- **The code follows your order.** Every step has matching files, in your order. The only differences are about
  git and dates.
- **Git lumps steps together** (table above), so git alone cannot give you the order within a commit.
- **`tools.py` has a later date than its step.** Its file date is 2026-11-17 (step 15), but `mcp_server.py` (step 14,
  2026-11-16) already imports it, so it was created for step 13 and edited again in step 15 (the `data_file` path guard).
- **Step 15 work in `cli.py`.** The `eval` command and `keyword_scorer` belong to step 15.
- **Step 7 has no code,** only `.gitignore` and the README.
- **Your step notes (tracker, project tab, day packs) are not in this repository.** `docs/` holds the polish
  documents and `training-from-scratch.md`, which is marked as an ideas note and not part of the project.

---

## 4. File-by-file reference

"Imports" means imports from this project. "Called by" means which project files use it (tests are listed separately
in section 8). A **model call** below means a request to the AI model, which costs money and needs a key.

### The package: `copilot/`

#### `copilot/__init__.py`
- **Purpose:** marks the folder as a Python package. Holds one docstring, no code.
- **Imports:** nothing. **Called by:** Python itself, whenever anything imports `copilot`.

#### `copilot/__main__.py`
- **Purpose:** makes `python3 -m copilot ...` work. It runs `cli.main()` and exits with its return code.
- **Imports:** `cli`. **Called by:** Python, when you type `python3 -m copilot`.

#### `copilot/keywords.py`
- **Purpose:** turns text into a set of meaningful lowercase words. It drops common words and very short ones.
- **Main contents:** `extract_keywords(text)`; the word lists `GRAMMAR_WORDS`, `FILLER_WORDS`, `STOPWORDS`; `WORD_PATTERN`, `MIN_LENGTH`.
- **Imports:** nothing. **Called by:** `cli`, `demo`, `models`, `offline`, `tools`.

#### `copilot/textio.py`
- **Purpose:** reads a text file into one string. **Main contents:** `load_text(path)`.
- **Imports:** nothing. **Called by:** `cli`, `demo`, `tools`.

#### `copilot/scoring.py`
- **Purpose:** compares two sets of words and says how well they overlap.
- **Main contents:** `fit_score(jd_words, cv_words)` returns `(percent, matched, missing)`; `format_report(...)` makes the text report.
- **Imports:** nothing. **Called by:** `cli`, `demo`, `tools`.

#### `copilot/storage.py`
- **Purpose:** reads and writes JSON files, with a readable error when the JSON is broken.
- **Main contents:** `load_json`, `save_json`, `DataFileError` (says the line and column of the problem).
- **Imports:** nothing. **Called by:** `cli`, `demo`, `metrics`, `tools`.

#### `copilot/cvdata.py`
- **Purpose:** reshapes a CV (a dictionary) for the rest of the project.
- **Main contents:** `cv_to_text(cv)` (one block of text, for keyword matching); `cv_evidence(cv)` (every experience bullet as a list, for meaning matching).
- **Imports:** nothing. **Called by:** `cli`, `demo`, `tools`.

#### `copilot/models.py`
- **Purpose:** the shape of a job application.
- **Main contents:** `Job` (company, title, location, description, url; `keywords()`); `Application` (status, applied date, notes; `mark_applied`, `set_status`, `days_since_applied`); `STATUSES`, the allowed status words.
- **Imports:** `keywords`. **Called by:** `cli`, `db`.

#### `copilot/db.py`
- **Purpose:** the application tracker. Stores applications in a local SQLite file (a one-file database).
- **Main contents:** `connect(path)`, `add_application`, `list_applications`, `update_status`, `ApplicationNotFound`, the table definition `SCHEMA`.
- **Imports:** `models`. **Called by:** `cli`. **Default file:** `data/copilot.db` (private, git-ignored).

#### `copilot/llm.py`
- **Purpose:** the **only** code that talks to the AI model. Everything else goes through it.
- **Main contents:** `MODEL` (`claude-haiku-5-5`, the cheap default); `Reply` (text plus input and output token counts); `LLMError`; `call_model(...)` (raw reply, used by the agent); `ask(user, system, max_tokens, model)` (returns a `Reply`).
- **Behaviour to know:** it reads the key named `ANTHROPIC_API_KEY` and loads a `.env` file when the module is first imported. Connection, key and rate-limit problems become a readable `LLMError`. `ask()` also raises an `LLMError` when the reply was cut off at `max_tokens` (`call_model()`, used by the agent, does not check this).
- **Imports:** nothing. **Called by:** `agent`, `cli`, `compare`, `cost`, `demo`, `extract`, `offline`, `rag`, `summarise`.

#### `copilot/summarise.py`
- **Purpose:** a five-line summary of a job description (role, what you lead, top requirements, anything unusual, verdict). **Model call.**
- **Main contents:** `SYSTEM`, `PROMPT`, `summarise_jd(jd_text)`.
- **Imports:** `llm`. **Called by:** `cli` (the `summarise` command; `compare` also reuses its prompt).

#### `copilot/extract.py`
- **Purpose:** turns a job description into structured facts (title, seniority, location, must-haves, nice-to-haves, responsibilities) as checked JSON. **Model call.**
- **Main contents:** `extract_requirements(jd_text, retries=1, ask_fn=ask)`; `parse_json_reply` (removes code fences, parses); `validate_requirements` (right keys, right types); `ExtractionError`; `SYSTEM`, `PROMPT`.
- **Why it matters:** models sometimes add chatter or break the format, so the reply is checked and retried once.
- **Imports:** `llm`. **Called by:** `cli`, `demo`.

#### `copilot/embeddings.py`
- **Purpose:** compares texts by meaning. An *embedding* is a list of numbers that stands for a text, so similar meanings get similar numbers.
- **Main contents:** `embed_texts(texts)` (runs the local model `BAAI/bge-small-en-v1.5`, loaded only when first needed); `cosine_similarity(a, b)` (1 means same direction, 0 unrelated); `best_matches(requirements, evidence, embed=...)`; `coverage(matches, threshold)`; `Match`; `EmbedFunction`.
- **Imports:** nothing from the project (needs the `fastembed` library). **Called by:** `cli`, `demo`, `vectorstore`.

#### `copilot/vectorstore.py`
- **Purpose:** a searchable collection of your stories. It is not a real database: just a list of records (id, title, text, vector) plus a similarity search.
- **Main contents:** `story_text(story)` (one block of text per story); `build_index(stories, embed)`; `search(index, query_vector, k)`; `retrieve(query, index, k, embed)`; `Hit` (id, title, score, text).
- **Imports:** `embeddings`. **Called by:** `cli`, `demo`, `rag`, `tools`.

#### `copilot/rag.py`
- **Purpose:** RAG ("retrieval-augmented generation"): give the model only the best-matching stories and ask how to use them. **Model call.**
- **Main contents:** `build_prompt(requirements, hits)`; `suggest(requirements, hits, ask_fn)`; `SYSTEM` ("use only the stories you are given, never invent facts").
- **Imports:** `llm`, `vectorstore`. **Called by:** `cli`, `demo`.

#### `copilot/compare.py`
- **Purpose:** runs the same prompt on several models and shows tokens and time for each. **Model calls.**
- **Main contents:** `compare_models(prompt, models, ...)`, `format_results(results)`, `Result`.
- **Imports:** `llm`. **Called by:** `cli`.

#### `copilot/agent.py`
- **Purpose:** the agent loop. The model may ask to use tools, your code runs them, and the results go back until the model gives a final answer.
- **Main contents:** `run_agent(goal, registry, tools, call, max_steps)`; `run_tool(name, input, registry)` (runs one tool; failures become a JSON error the model can read); `AgentResult`; `AgentError`.
- **Design point:** it does not import `tools.py`. The tools are passed in, which keeps it testable with a scripted model.
- **Imports:** `llm`. **Called by:** `cli`, `demo`.

#### `copilot/tools.py`
- **Purpose:** the three tools the agent (and the MCP server) can use, plus the path guard.
- **Main contents:** `score_fit_tool`, `best_stories_tool`, `list_cv_bullets_tool`; `REGISTRY` (name to function); `TOOLS` (the descriptions shown to the model); `data_file(path)` (refuses any path outside `data/`); `CV_PATH`, `INDEX_PATH`, `DATA_ROOT`.
- **Imports:** `cvdata`, `evals`, `keywords`, `scoring`, `storage`, `textio`, `vectorstore`. **Called by:** `cli`, `demo`, `mcp_server`.

#### `copilot/mcp_server.py`
- **Purpose:** offers `tools.py` to any app that speaks MCP (Model Context Protocol, a standard way for AI apps to use tools).
- **Main contents:** `build_server(registry, tools)`; `main()` (runs the server over standard input and output).
- **Imports:** `tools`. **Called by:** `check14.py`, `demo/mcp_sample_server.py`; run directly with `python3 -m copilot.mcp_server`.

#### `copilot/evals.py`
- **Purpose:** checks for the parts that are not plain code: scores, answers, inputs.
- **Main contents:** `fit_band(percent)` (strong, partial or weak); `run_fit_eval(cv, cases, scorer)` and `EvalReport` (the golden-set check); `ungrounded_numbers(answer, evidence)` (numbers in an answer that the evidence does not contain); `safe_path(path, root)` (refuses paths outside a folder); `redact_contact(text)` (hides emails and phone numbers).
- **Imports:** nothing. **Called by:** `cli`, `demo`, `metrics`, `tools`.

#### `copilot/cost.py`
- **Purpose:** know what a call costs, send each task to the right model, and never pay twice.
- **Main contents:** `PRICES` (dollars per million tokens, typed in by hand); `ROUTES` and `pick_model(task)` (cheap model by default, a stronger one for the agent); `estimate_cost`; `cache_key`; `CachedAsk` (wraps an ask function and answers repeats from disk); `Spend` (running total); `prompt_cache_cost` (a calculator for the saving from the API's own prompt caching).
- **Imports:** `llm`. **Called by:** `demo`, `metrics`, `offline`.

#### `copilot/offline.py`
- **Purpose:** the pieces that let the demo run with no key and no model download.
- **Main contents:** `standin_embed` (a fake embedder that compares spelling, not meaning); `OfflineAsk` (answers from recorded text, through `CachedAsk`); `ScriptedAgent` (plays the model's turns in the agent loop); `Metered` (records tokens); `estimate_tokens`; `load_recording`.
- **Imports:** `cost`, `keywords`, `llm`. **Called by:** `demo`.

#### `copilot/demo.py`
- **Purpose:** the one-command demo: six labelled steps on sample data, plus the guardrails demo.
- **Main contents:** `run_demo(...)`, `run_guardrails()`, `make_backend(...)`, `offline_backend`, `live_backend`, `demo_registry`, `DemoReport`, `spend_line`.
- **Imports:** `agent`, `cost`, `cvdata`, `embeddings`, `evals`, `extract`, `keywords`, `llm`, `offline`, `rag`, `scoring`, `storage`, `textio`, `tools`, `vectorstore`. **Called by:** `cli`, `metrics`, `demo/make_recording.py`.

#### `copilot/metrics.py`
- **Purpose:** the numbers behind the `metrics` command: golden-set result, estimated cost, latency.
- **Main contents:** `collect(...)`, `format_metrics(...)`.
- **Imports:** `cost`, `demo`, `evals`, `storage`. **Called by:** `cli`.

#### `copilot/cli.py`
- **Purpose:** the front door. Defines every command and sends it to the right function.
- **Main contents:** `build_parser()`; one `cmd_...` function per command; `keyword_scorer` (used by the `eval` and `metrics` commands); `main()`, which also turns common errors into short messages; `DB_PATH`.
- **Imports:** almost everything (19 project modules). **Called by:** `__main__`.

### Early scripts and check scripts (project root)

There was a third early script, `fit_score.py`. It was removed because `python3 -m copilot score` does the same thing, and it no longer ran.

| File | Purpose | Imports | Reads private data? |
| --- | --- | --- | --- |
| `show_stories.py` | Early step 3 script that lists stories with their themes (the `stories` command does not show themes) | `storage` | No: reads `data/sample/stories.json` |
| `try_models.py` | Step 4 script that shows `Job` and `Application`. It ends on purpose with an error: setting the status "ghosted" raises `ValueError` | `models`, `textio` | No: reads `data/sample/jd.txt` |
| `try_extract.py` | Step 9 check: parsing and validating fake model replies | `extract` | No |
| `try_embeddings.py` | Step 10 check: cosine similarity and matching with made-up vectors | `embeddings` | No |
| `try_rag.py` | Step 11 check: index, search, prompt and `suggest` with fakes | `llm`, `rag`, `vectorstore` | No |
| `try_compare.py` | Step 12 check: `compare_models` with a fake model | `compare`, `llm` | No |
| `try_agent.py` | Step 13 check: `run_tool` and `run_agent` with a scripted model | `agent` | No |
| `check14.py` | Step 14 check: the MCP server in-process | `mcp_server` | No |
| `check14_client.py` | Step 14 check: starts the server as a subprocess and talks to it | none (it starts `copilot.mcp_server`) | **Yes:** the server reads `data/cv.json` |
| `check15.py` | Step 15 check: the golden set, number check, path guard, redaction | `evals` | No |
| `check16.py` | Step 16 check: costs, routing, the answer cache, prompt-cache maths | `cost`, `llm` | No |

### The demo folder: `demo/`

| File | Purpose |
| --- | --- |
| `demo/make_recording.py` | Writes `data/sample/demo_recording.json` from hand-written answers. Run it again after changing a prompt or sample data |
| `demo/mcp_sample_server.py` | Runs the MCP server on the **sample** CV, so it is safe to show |
| `demo/mcp_client_demo.py` | A small MCP client that starts the sample server, lists tools and calls two of them |
| `demo/mcp_demo.md` | How to connect Claude Code or another MCP app |

### Tests: `tests/`

All run offline. Details are in section 8.

| File | Covers |
| --- | --- |
| `conftest.py` | The safety guard: no API key, no real client, no model download, runs from the project root |
| `test_core.py` | Keywords, scoring, CV data, JSON storage, models, SQLite tracker |
| `test_extract.py` | JSON parsing, validation, retry |
| `test_llm.py` | `llm.ask` with fake replies, including the error for a reply cut off at `max_tokens` |
| `test_retrieval.py` | Cosine similarity, matching, story index, RAG prompt, model comparison |
| `test_agent.py` | The agent loop and `run_tool` |
| `test_guardrails.py` | Golden set (pinned at 3 of 4), number check, path guard, redaction |
| `test_cost.py` | Costs, prices, routing, the answer cache, prompt-cache maths |
| `test_tools_and_mcp.py` | Tools, the path guard, the MCP server (in-process) |
| `test_cli_and_hygiene.py` | `score`, `stories`, `eval`; the offline guard; no secrets or private data tracked; `.env.example` holds only the name |
| `test_commands.py` | Every other command, with fakes and a temporary database |
| `test_demo.py` | The demo, recording, stand-in embedder, guardrails demo, metrics, MCP client (one slow test) |
| `test_docs.py` | The docs only name commands and files that exist |

### Config, docs and data files

| File | What it is |
| --- | --- |
| `requirements.txt` | Libraries to install: `anthropic`, `python-dotenv`, `fastembed`, `mcp>=2` (no version pins except `mcp`) |
| `requirements-dev.txt` | Adds `pytest` |
| `.env.example` | Shows the one setting needed (`ANTHROPIC_API_KEY=`, no value). Copy it to `.env` and fill it in. It is tracked; `.env` is not |
| `pytest.ini` | Test settings; skips the `slow` test by default |
| `.gitignore` | Keeps `.env`, `.venv`, caches and all of `data/` except `data/sample/` out of git |
| `.github/workflows/ci.yml` | GitHub runs the tests on Python 3.11 and 3.12 for every push (not run on GitHub yet) |
| `README.md` | Public front page |
| `docs/PROJECT_GUIDE.md` | This guide |
| `docs/DECISIONS.md`, `docs/DEMO_SCRIPT.md`, `docs/POLISH_PLAN.md` | Design choices, a 3-minute demo script, the polish plan and safety audit |
| `docs/training-from-scratch.md` | Ideas for simulating model training. Not built |
| `data/sample/cv.json`, `jd.txt`, `stories.json` | Invented CV, job description and one story (from the first commit) |
| `data/sample/demo_stories.json` | Five invented stories for the demo |
| `data/sample/golden_fit.json` | Four hand-labelled cases for the fit eval |
| `data/sample/demo_recording.json` | Hand-written model answers the demo replays |

---

## 5. How the pieces connect

### Layers

```mermaid
flowchart TB
    subgraph L5["5. Interfaces"]
        CLI["cli.py, __main__.py"]
        MCP["mcp_server.py"]
        DEMO["demo.py, metrics.py"]
    end
    subgraph L4["4. AI"]
        LLM["llm.py"]
        AI["summarise.py, extract.py, rag.py, compare.py"]
        AG["agent.py + tools.py"]
        CO["cost.py"]
    end
    subgraph L3["3. Storage"]
        DB["db.py (SQLite)"]
        ST["storage.py (JSON files)"]
        VS["vectorstore.py (story index)"]
    end
    subgraph L2["2. Logic"]
        SC["scoring.py, models.py"]
        EM["embeddings.py"]
        EV["evals.py"]
    end
    subgraph L1["1. Data and helpers"]
        H["keywords.py, textio.py, cvdata.py"]
        D[("data/ files")]
    end
    L5 --> L4 --> L3 --> L2 --> L1
```

Arrows mean "uses". The layers are a way to think about it, not something the code enforces.

| Layer | Files | In plain words |
| --- | --- | --- |
| 1. Data and helpers | `keywords`, `textio`, `cvdata`, the `data/` files | Reading files and cleaning text |
| 2. Logic | `scoring`, `models`, `embeddings` (the maths), `evals` | Decisions that need no AI and no storage |
| 3. Storage | `db`, `storage`, `vectorstore` | Remembering things between runs |
| 4. AI | `llm`, `summarise`, `extract`, `rag`, `compare`, `agent`, `tools`, `cost` | Everything that calls the model, and the controls around it |
| 5. Interfaces | `cli`, `mcp_server`, `demo`, `metrics` | How you or another app uses it |

### What depends on what

The heaviest dependencies, from the import map:

- **`llm.py` is the most-used module.** Nine project files import it. It imports nothing from the project.
- **`cli.py` is the hub.** It imports 19 project modules.
- **`keywords`, `textio`, `scoring`, `storage`, `cvdata`, `embeddings`, `evals`** import nothing from the project, so they are safe to change in isolation.
- **`agent.py` does not know about `tools.py`.** The registry is passed in.

### Circular or odd dependencies

- **No circular imports.** I checked every top-level import.
- **`tools.py` imports `evals.py`** only to get `safe_path`. A tool module depends on a module named "evals", and that module mixes test helpers (`fit_band`, `run_fit_eval`) with runtime guards (`safe_path`, `redact_contact`). Worth splitting one day.
- **Settings are module-level variables.** `tools.CV_PATH` and `tools.INDEX_PATH` are plain globals. `demo.py` patches `tools.CV_PATH` temporarily, and `demo/mcp_sample_server.py` overwrites it. It works, but it is easy to get wrong.
- **`cost.py` is not used by any CLI command.** Only `demo`, `metrics` and `offline` use it, so routing, prices and the answer cache are not applied to `summarise`, `extract`, `compare` or `agent`.
- **`cli.py` owns a scoring function.** `keyword_scorer` lives in `cli.py` and is imported by a test, which is unusual for a command module.
- **`vectorstore.py` and `embeddings.py`** default to the real local model, so tests must always pass a fake `embed` (they do).
- **`best_stories_tool`** loads the story index before it checks the path, so a missing index hides the path error.

---

## 6. How to use it

### Setup from scratch

```bash
cd job-copilot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt          # add requirements-dev.txt to run the tests
```

- **Python:** 3.10 or newer (the code uses `str | None`). It was built on 3.12. CI covers 3.11 and 3.12 (not yet run on GitHub).
- **API key:** run `cp .env.example .env`, then type your key after the `=` in `.env`. `.env.example` holds only the variable name, `ANTHROPIC_API_KEY`. `.env` is git-ignored, and `llm.py` loads it when it starts. I never opened your `.env`.
- **Run from the project folder.** Many default paths are relative (`data/cv.json`), so running from elsewhere breaks.
- **Most commands default to your private files** (`data/cv.json`, `data/stories.json`, `data/story_index.json`). To practise on sample data, pass `--cv data/sample/cv.json` and so on.

### What needs a key, the internet, or neither

| Needs | Commands |
| --- | --- |
| **Nothing** (works offline) | `score`, `stories`, `add`, `list`, `status`, `eval`, `demo`, `demo --guardrails`, `metrics`, all tests and check scripts |
| **API key and internet** | `summarise`, `extract`, `compare`, `agent`, `match-stories --explain`, `demo --live` |
| **The local embedding model** (downloaded from the internet the first time, then offline) | `semantic`, `index`, `match-stories`, `demo --embeddings local` |

### Every command

"Ran" means I ran it for this guide, with sample data or a temporary database.

#### `score`: keyword fit. Ran.
```bash
python3 -m copilot score --jd data/sample/jd.txt --cv data/sample/cv.json --top 4
```
```text
Fit score: 14%
Matched (24): aws, building, cloud, design ... (+20 more)
Missing (147): accountable, apis, applications, architects ... (+143 more)
```
`--top N` limits how many words are listed. Flags: `--jd` (required), `--cv` (default `data/cv.json`), `--top` (default 40).

#### `stories`: list stories. Ran.
```bash
python3 -m copilot stories --file data/sample/demo_stories.json --theme people
```
```text
sample-growing-senior-engineer: Helping a senior engineer step up to staff level
sample-team-conflict: Handling friction between two senior engineers
```
Default file: `data/stories.json`. `--theme` filters by a theme word.

#### `add`, `list`, `status`: the tracker. Ran, on a temporary database (not your real one).
```bash
python3 -m copilot add --company "Example Co" --title "Senior Engineering Manager" --location Pune --jd data/sample/jd.txt
python3 -m copilot add --company "Sample Ltd" --title Director
python3 -m copilot status 1 applied
python3 -m copilot list
```
```text
Saved application 1: Example Co, Senior Engineering Manager
Saved application 2: Sample Ltd, Director
Application 1 is now 'applied'.
  1  applied        Example Co              Senior Engineering Manager
  2  to apply       Sample Ltd              Director
```
Allowed statuses: `to apply`, `applied`, `interviewing`, `offer`, `rejected`, `withdrawn`. Any other word is refused with a message listing the choices. `list --status applied` filters. The database is `data/copilot.db`.

#### `eval`: check the fit scorer against hand-labelled cases. Ran.
```bash
python3 -m copilot eval
```
```text
fit eval: 3/4 passed (75%)
  FAIL python go rust java: expected partial, got weak
```
It exits with code 1 while any case fails. The failing case is known and left as it is on purpose.

#### `demo`: the whole flow on sample data. Ran.
```bash
python3 -m copilot demo
```
Prints six steps (job in, keyword fit, semantic fit, best stories, agent, spend). It uses recorded sample answers and a stand-in embedder, and says so on screen. Key lines:
```text
STEP 2/6  Keyword fit score
  Fit 14%: 24 of 171 job keywords appear in the CV
STEP 3/6  Semantic fit: requirements against CV bullets
  Covered at 0.25: 29% of the must-haves
STEP 5/6  An agent picks tools and drafts the application
  Grounding check: every number in the answer comes from the CV or a tool result.
STEP 6/6  Spend
  nothing billed. If run live: about 2,756 tokens in, 894 out, around $0.0065 (estimated from text size)
```
Options: `--live` (real model; falls back to the replay with a notice if there is no key; **not run**), `--embeddings standin|local`, `--threshold`, `--max-steps`, `--guardrails`, and `--jd`, `--cv`, `--stories`, `--recording`.

#### `demo --guardrails`. Ran.
```text
agent asks for ../.env              -> BLOCKED: Path ~/projects/.env is not inside root ./data
agent asks for data/sample/jd.txt   -> allowed
  after : Mail me at [email] or call [phone].
  "I led 12 engineers and cut cycle time by 40%." -> FLAGGED, not in the evidence: 40
```

#### `metrics`. Ran.
Prints the golden-set result, estimated tokens and cost of one demo run (about $0.0065), and per-step times (about 20 ms in total for the replay).

#### `summarise`: five-line job summary. Model call. **Not run.**
```bash
python3 -m copilot summarise --jd data/sample/jd.txt
```
Shape from the code: five numbered lines, then `(tokens: N in, M out)`. If the reply is cut off at the token limit it now stops with `Error: The reply was cut off at max_tokens=1500. Try a higher max_tokens.`

#### `extract`: the job's requirements as JSON. Model call. **Not run.**
```bash
python3 -m copilot extract --jd data/sample/jd.txt --out data/requirements.json
```
Prints `Saved the requirements to data/requirements.json`. Without `--out` it prints the JSON. A reply cut off at the token limit (4000) stops with a `cut off at max_tokens` error and is not retried. The JSON has these keys: `title`, `seniority`, `location`, `must_have`, `nice_to_have`, `responsibilities`.

#### `semantic`: match requirements to CV bullets by meaning. Uses the local embedding model. **Not run.**
```bash
python3 -m copilot semantic --requirements data/requirements.json --cv data/sample/cv.json
```
Shape from the code, one pair of lines per requirement and a final line:
```text
<score>  <requirement>
      best match: <CV bullet>
Covered at 0.6: NN% of the must-haves
```
`--threshold` (default 0.6) is the score that counts as covered.

#### `index`: build the story search index. Uses the local embedding model. **Not run.**
```bash
python3 -m copilot index --stories data/sample/demo_stories.json --out data/sample/story_index.json
```
Prints `Indexed N stories into <file>`. Run it again whenever you change your stories.

#### `match-stories`: your best stories for a job. Local embedding model (`--explain` also needs a key). **Not run.**
```bash
python3 -m copilot match-stories --requirements data/requirements.json --top 3 --explain
```
Shape: lines like `<score>  <story title>  [<story id>]`; with `--explain` it adds the model's advice and a token count.

#### `compare`: one task on several models. Model calls. **Not run.**
```bash
python3 -m copilot compare --jd data/sample/jd.txt
```
Shape: a table with columns `model`, `in`, `out`, `seconds`, then each model's answer. `--models` takes a list (default: the cheap and the stronger model).

#### `agent`: the tool-using agent on **your own** CV and stories. Model calls. **Not run.**
```bash
python3 -m copilot agent --jd data/jd.txt --max-steps 6
```
Shape: the model's final answer (fit and gaps, three stories, up to three reworded bullets, a four-line recruiter message), then `(N steps, tokens: X in, Y out)`. It reads your private CV through the tools.

#### The MCP server. Ran through the sample client, not directly.
```bash
python3 -m copilot.mcp_server            # your real CV; waits for an MCP client; not run directly
python3 demo/mcp_client_demo.py          # sample data; ran, offline
```
```text
tools: best_stories, list_cv_bullets, score_fit
score_fit(data/sample/jd.txt): is_error=False
  fit_percent = 14
score_fit(../.env): is_error=True
```
To connect Claude Code, see `demo/mcp_demo.md`. That connection itself was not tested.

---

## 7. Data and config

### What lives in `data/`

I inspected the private files by structure only: size, line count, and the names of keys. I did not read or print
any values. "Read or written by" comes from searching the code, tests and scripts for each file name.

| Path | What it is | Real or sample | In git? | Read or written by |
| --- | --- | --- | --- | --- |
| `data/cv.json` | Your CV (3.9 KB, 83 lines). Keys: `name`, `headline`, `summary`, `skills`, `certifications`, `experience`. Each experience entry has `company`, `title`, `start`, `end`, `bullets` | **Real** | No | Read by `score` and `semantic` (default `--cv`) and by `tools.CV_PATH` (the agent and the MCP server). Never written by code |
| `data/stories.json` | Your interview stories (15.7 KB, 250 lines). A list; each story has `id`, `title`, `themes`, `situation`, `task`, `actions`, `result`, `numbers`, `reflection`, `follow_ups` | **Real** | No | Read by `stories` and `index` (default). Never written by code |
| `data/story_index.json` | The search index (97 KB, 3,130 lines). A list of records with `id`, `title`, `text` and a 384-number `vector` | **Real** (derived from your stories) | No | Written by `index`. Read by `match-stories` and by `tools.INDEX_PATH` (the `best_stories` tool) |
| `data/requirements.json` | A job's requirements (2.2 KB, 32 lines). Keys: `title`, `seniority`, `location`, `must_have`, `nice_to_have`, `responsibilities` (the last three are lists) | **Real** | No | Written by `extract --out`. Read by `semantic` and `match-stories`, which take it through `--requirements`. No code uses the name as a default |
| `data/jd.txt` | A job description (3.1 KB, 41 lines, 454 words) | **Real.** Its checksum matched `data/sample/jd.txt` when I compared them earlier in this project | No | Nothing reads it by default. You pass it with `--jd data/jd.txt` |
| `data/copilot.db` | The application tracker (12 KB). One table, `applications`, with the columns `id`, `company`, `title`, `location`, `url`, `description`, `status`, `applied_on`, `cv_version`, `notes`. They match `SCHEMA` in `db.py`. I did not read any rows | **Real** | No | Read and written by `add`, `list` and `status`, through `db.py` |
| `data/cv.txt` | Plain text, not JSON (7.6 KB, 103 lines, about 1,050 words). Dated 2026-10-25, the earliest file in `data/`. Only 4 of the 16 bullets in `cv.json` appear in it (by their first 40 characters), so it is not an export of `cv.json`. **Most likely the original hand-written CV text that `cv.json` was built from (inferred).** | Real | No | **Nothing.** No code, script or doc reads or writes it. Unused |
| `data/output.txt` | Plain text, not JSON (433 bytes, 19 lines, 69 words). Dated 2026-11-03, shortly after the `try_rag.py` work. It has three lines in the `score  text` pattern that `semantic` prints, so it is **probably output you saved from a command with a shell redirect (inferred)** | Real | No | **Nothing.** No code, script or doc reads or writes it. Generated and unused |
| `data/cv.json:Zone.Identifier` | A 50-byte Windows download marker (3 lines) | n/a | No | Nothing |
| `data/sample/cv.json`, `jd.txt`, `stories.json` | Invented CV ("Alex Sample"), a job description, one story | Sample | **Yes** | The demo, tests and examples |
| `data/sample/demo_stories.json` | Five invented stories | Sample | **Yes** | `demo`, `metrics`, tests |
| `data/sample/golden_fit.json` | A CV string and four hand-labelled cases (`name`, `jd`, `expected`) | Sample | **Yes** | `eval`, `metrics`, tests |
| `data/sample/demo_recording.json` | Hand-written model answers, keyed by a hash of each prompt | Sample | **Yes** | `demo`, `metrics`; written by `demo/make_recording.py` |
| `data/sample/story_index.json` | Made on demand for the MCP demo | Sample, not committed | No | `demo/mcp_sample_server.py` |

**Does `data/sample/jd.txt` name a real company or person?** No. I checked it directly. It has no company name,
no person, and no URLs, emails or phone numbers. The capitalised words are job titles (Director, Principal, Staff),
technologies (AWS, Azure, GCP, Kubernetes, Terraform, Python, Java, Go), standards (SOC, ISO, FedRAMP) and two cities
(Pune, Bangalore). It describes "a fast-growing enterprise SaaS company". I cannot tell whether it was adapted from a
real posting.

### What is git-ignored, and why

| Ignored | Why |
| --- | --- |
| `.env` | Holds the API key. (`.env.example`, with only the variable name, is *not* ignored: it is meant to be shared) |
| `data/*` except `data/sample/` | Your CV, stories, jobs and tracker are personal. Only invented files are published |
| `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.coverage`, `htmlcov/` | Generated files |
| `*:Zone.Identifier` | Windows download markers |
| `data/sample/story_index.json` | A built file (about 100 KB), not source |

### Config

- **No `pyproject.toml`,** so the project is not an installable package. You run it from the folder.
- **Libraries** are in `requirements.txt`. Only `mcp>=2` has a version rule, so a future `anthropic` or `fastembed` release could change behaviour.
- **Model names and prices** are written in the code: `copilot/llm.py` (`MODEL`) and `copilot/cost.py` (`PRICES`, `ROUTES`). Prices were checked on 2026-11-17 and will go stale.
- **Token limits** (`max_tokens`) are set per call: 4000 in `extract.py`, 2500 in `rag.py`, 1500 in `summarise.py`, `agent.py` and the `compare` command, 1000 by default.

---

## 8. How to test it

### The pytest suite

```bash
pip install -r requirements-dev.txt
python3 -m pytest              # 137 tests, about 2 seconds. Ran: 137 passed
python3 -m pytest -m slow      # 1 test: the MCP client over real stdio. Ran: 1 passed
```

- **Offline by design.** `tests/conftest.py` removes any API key, makes creating the real Anthropic client raise an error, makes the local embedding model impossible to load, and runs everything from the project root.
- **Sample data only.** Tests never read your private files. A hygiene test also fails if `.env`, a database or anything but `data/sample/` is tracked in git, or if a key-shaped string is committed.
- **Pinned results.** The golden set is pinned at 3 of 4 on purpose, so a change that makes it 4 of 4 by moving a threshold gets noticed.

### The check scripts

Run from the project folder: `python3 <file>`. All ran and exited with code 0, except `try_models.py`, which ends with an error on purpose (exit code 1). Expected output:

| Script | What it proves | Expected output (trimmed) |
| --- | --- | --- |
| `show_stories.py` | Lists each sample story with its themes | `sample-release-turnaround: Making release handover predictable (delivery, ownership)` |
| `try_models.py` | `Job` and `Application` work, and an invalid status is refused | `applied <today's date>`, `171 keywords in the job description`, `interviewing`, then a traceback ending `ValueError: Unknown status 'ghosted'. Choose from: ...` (deliberate) |
| `try_extract.py` | The reply parser accepts clean and fenced JSON and rejects chatter, missing keys and wrong types | `good: OK (Engineering Manager)`, `fenced: OK ...`, then three `rejected: ...` lines |
| `try_embeddings.py` | Cosine similarity works on easy cases; matching and coverage work on made-up vectors | `same direction: 1.0`, `at right angles: 0.0`, `opposite: -1.0`, `coverage: 0.5` |
| `try_rag.py` | The index, search, prompt and `suggest` work with fakes | `records: 3 \| vector length: 9`, `0.94  release`, `[release] fits best. \| 4 output tokens` |
| `try_compare.py` | `compare_models` keeps order and records tokens and time | `small-model 100 20 True`, `big-model 100 60 True` |
| `try_agent.py` | `run_tool` survives bad input; the loop makes a tool call then answers; a never-ending model is stopped | `2 steps \| 20 in, 10 out`, `AgentError: The agent did not finish in 3 steps.` |
| `check14.py` | The MCP server lists three tools and builds a schema; it refuses a missing argument and an unknown tool | `real tools: ['best_stories', 'list_cv_bullets', 'score_fit']`, `required: ['jd_path']`, two `ToolError` lines |
| `check15.py` | The golden set runs; the number check catches an invented 40; paths outside the folder are blocked; contact details are redacted | `fit eval: 3/4 passed (75%)`, `invented: ['40']`, `blocked: Path ... is not inside root ...` |
| `check16.py` | Cost maths, routing, and that the cache calls the model only twice for four questions | `model really called: 2 times \| hits: 2 misses: 2`, `prefix of 3000 tokens, 20 calls: 0.0600 -> 0.0095 dollars` |

**Not run** because it reads your private CV: `check14_client.py` (the server it starts reads `data/cv.json`). `demo/mcp_client_demo.py` does the same job on sample data, and it ran.

**In CI:** `.github/workflows/ci.yml` runs `python -m pytest` on Python 3.11 and 3.12. It has not run on GitHub yet.

---

## 9. Glossary

| Term | Plain meaning | Where it appears |
| --- | --- | --- |
| **Token** | A chunk of text (about four letters) that the model reads or writes. You pay per token | `llm.Reply`, `cost.py` |
| **Prompt** | The text you send the model. **System prompt** = standing rules. **User prompt** = this request | `extract.py`, `rag.py`, `summarise.py` |
| **Model / LLM** | The AI that reads and writes text (Claude here) | `llm.py` |
| **`max_tokens`** | A cap on how long the model's reply can be. A reply that hits it is cut off. `llm.ask` now raises an error when that happens | every model call |
| **Structured output** | Asking the model to answer in a fixed format (JSON) so code can use it | `extract.py` |
| **Embedding** | A list of numbers that stands for a text's meaning | `embeddings.py` |
| **Cosine similarity** | A score for how alike two embeddings are (1 = same direction, 0 = unrelated) | `embeddings.cosine_similarity` |
| **Coverage** | The share of the job's must-haves whose best CV bullet scores above a cut-off | `embeddings.coverage` |
| **Vector store** | A place to keep embeddings so you can search them. Here it is just a JSON list | `vectorstore.py`, `data/story_index.json` |
| **RAG** | Retrieval-augmented generation: find the relevant text first, then give only that to the model | `vectorstore.py` + `rag.py` |
| **Tool use** | The model asks your code to run a function and gets the result back | `agent.py`, `tools.py` |
| **Agent loop** | Repeat: model asks for a tool, code runs it, result goes back, until the model answers | `agent.run_agent` |
| **MCP** | A standard way for AI apps to find and call tools. This project is an MCP server | `mcp_server.py` |
| **stdio** | Programs talking through standard input and output. How the MCP server is reached | `mcp_server.py`, `demo/mcp_client_demo.py` |
| **Golden set** | A small set of examples with answers you wrote by hand, used to check a scorer | `data/sample/golden_fit.json`, `evals.run_fit_eval` |
| **Grounding check** | Flagging numbers in an answer that the source evidence does not contain | `evals.ungrounded_numbers` |
| **Guardrail** | A check in code that limits what can go wrong | `evals.py`, `tools.data_file` |
| **Redaction** | Replacing emails and phone numbers with placeholders | `evals.redact_contact` |
| **Prompt caching** | A feature of the model's API that makes a repeated start of a prompt cheaper. **Not used in this code.** Only a calculator exists | `cost.prompt_cache_cost` |
| **Answer cache** | Saving a model's answer so an identical question costs nothing next time | `cost.CachedAsk` |
| **Routing** | Choosing the model per task: cheap by default, stronger when needed | `cost.ROUTES`, `pick_model` |
| **Stand-in embedder** | A fake embedder that needs no download and compares spelling, not meaning | `offline.standin_embed` |
| **Replay / recording** | Using saved, hand-written answers instead of calling the model | `offline.py`, `demo_recording.json` |
| **Retry** | Asking again once if the first reply was unusable | `extract.extract_requirements` |
| **Dependency injection (passing a fake)** | Letting a function receive the thing it calls, so tests can pass a fake | `ask_fn`, `embed`, `call` parameters |
| **SQLite** | A database stored in a single file | `db.py` |
| **dotenv / `.env`** | A file of private settings loaded when the program starts | `llm.py` |
| **venv** | An isolated folder of Python libraries for this project | `.venv/` |
| **CI** | A service that runs the tests automatically on every push | `.github/workflows/ci.yml` |

---

## 10. Known limits and gaps

**Closed since the first version of this guide**

| Gap | What was done |
| --- | --- |
| `llm.ask` returned a cut-off reply as if it were complete | It now raises `LLMError` ("The reply was cut off at max_tokens=N. Try a higher max_tokens."). Tested with fake replies. This changed behaviour for `summarise`, `extract`, `match-stories --explain`, `compare` (a cut-off from any one model stops the comparison) and `demo --live` |
| `fit_score.py` was broken | Removed. `python3 -m copilot score` does the same thing |
| Early scripts read private data | `show_stories.py` and `try_models.py` now read `data/sample/` |
| 63 leftover `TODO` and `Hint` comments in `copilot/` | Removed (217 comment lines). No code changed: each file's syntax tree was identical before and after |
| README build list did not match your plan | Replaced with your tracker's 16 steps |
| No template for the API key setting | `.env.example` added and mentioned in the README |
| Two data files marked "unclear" | Investigated by structure only (section 7): both are unused by any code |

**Things that can bite you**

- **Defaults point at private files.** `cli.py` defaults to `data/cv.json`, `data/stories.json`, `data/story_index.json` and `DB_PATH = "data/copilot.db"`; `tools.py` hard-codes `CV_PATH` and `INDEX_PATH`; `db.connect` defaults to `data/copilot.db`. A fresh clone has none of these files, and running from another folder breaks relative paths.
- **The agent can still return a cut-off answer.** `run_agent` uses `call_model`, which does not check the stop reason, so a final answer cut off at `max_tokens` (1500 in `agent.py`) is returned as if complete. The hidden thinking also counts toward the limit.
- **Prompt caching is not used.** Nothing in the code switches on the API's prompt caching. `prompt_cache_cost` only calculates what it would save.
- **Routing, prices and the answer cache are not used by the CLI.** Only the demo and metrics use them. `summarise`, `extract`, `compare` and `agent` call the default model directly.
- **Prices and model names are typed in by hand** and will go stale. The token limits are hand-chosen too (section 7).
- **No version pins** for `anthropic`, `fastembed` or `python-dotenv`, and no lock file.
- **The agent reads your real CV** (`data/cv.json`) and sends parts of it to the model.

**Quality limits**

- **The keyword score is crude,** and the golden set shows it: 3 of 4 pass. The failing case (`python go rust java`, labelled "partial", scored "weak") is an open question about the label or the cut.
- **Searching with a whole job description favours people stories** over delivery stories. Thresholds (0.6 real model, 0.25 stand-in) were chosen by hand.
- **The guardrails are narrow.** The number check reads digits only ("fifty" passes). Redaction and the number check are not applied to any command's output; the demo uses them.
- **The safe path guard covers the tools only.** CLI commands accept any file path.

**Code that looks unused or unfinished**

- **Used only by tests or early scripts, not by the app:** `Job.keywords()` (only `try_models.py`); `Application.mark_applied` and `days_since_applied` (tests and `try_models.py`); `cost.prompt_cache_cost` (check script and tests).
- **Used only by the demo:** `evals.redact_contact`, `evals.ungrounded_numbers`, `cost.CachedAsk`, `cost.pick_model`.
- **`mcp_server.main()`** runs only over standard input and output, with no option for a network address.
- **Unused private files:** `data/cv.txt` and `data/output.txt` (section 7). They are harmless and still on disk.
- **`check14_client.py` reads private data,** because the server it starts reads `data/cv.json`.

**Tests and docs**

- **Untested against the real world:** the live model path, the real embedding model, and a real MCP client. Tests use fakes, which can agree with a bug (this happened once with `compare_models`).
- **No coverage measurement.**
- **Your step notes are not in the repo** (section 3).
- **`data/sample/jd.txt`** is identical to your private job description, and was already published in the first commit. It names no company or person (section 7).

---

## 11. If I forget everything: the cheat sheet

Run all of these from the project folder with the virtual environment active.

| # | Command | What it does |
| --- | --- | --- |
| 1 | `source .venv/bin/activate` | Start every session with this |
| 2 | `python3 -m copilot demo` | See the whole thing work, offline, on sample data |
| 3 | `python3 -m copilot score --jd JOB.txt` | Quick keyword fit for a job (uses `data/cv.json`) |
| 4 | `python3 -m copilot extract --jd JOB.txt --out data/requirements.json` | Pull the must-haves out of a job (needs key) |
| 5 | `python3 -m copilot semantic --requirements data/requirements.json` | Which must-haves your CV covers, by meaning |
| 6 | `python3 -m copilot index` | Rebuild the story index after editing your stories |
| 7 | `python3 -m copilot match-stories --requirements data/requirements.json --explain` | Your best stories and how to use them (needs key) |
| 8 | `python3 -m copilot agent --jd JOB.txt` | Draft bullets and a recruiter message (needs key) |
| 9 | `python3 -m copilot add --company NAME --title TITLE --jd JOB.txt`, then `list` and `status ID applied` | Track the application |
| 10 | `python3 -m pytest` | Check nothing broke (about 2 seconds, free) |

**When something breaks**

| Symptom | Likely cause and fix |
| --- | --- |
| `ModuleNotFoundError` | The virtual environment is not active: `source .venv/bin/activate` |
| `file not found: data/...` | Wrong folder, or the file does not exist yet (for example, run `index` first) |
| `ANTHROPIC_API_KEY is not set` | Run `cp .env.example .env` and put your key after the `=` |
| `The reply was cut off at max_tokens=N` | The model needed more room than the limit. Raise `max_tokens` where the call is made (for example `extract.py` uses 4000). The agent does not give this error: see section 10 |
| `semantic` or `index` is slow the first time | It is downloading the embedding model (about 130 MB) |
| Not sure what it does | `python3 -m copilot <command> --help` |

---

## What I could not verify

- **Model commands, not run:** `summarise`, `extract`, `compare`, `agent`, `match-stories --explain`, `demo --live`. Their output shapes come from reading the code. The new "cut off" error was tested with fake replies only, never against a real truncated reply.
- **Embedding-model commands, not run:** `semantic`, `index`, `match-stories`, `demo --embeddings local`.
- **Your private files.** I never opened `.env`. For the others in `data/` I read only structure (sizes, line counts, key names, the table columns of `copilot.db`), never values. So I cannot say what is inside them, and the purposes I give for `data/cv.txt` and `data/output.txt` are inferences: no code uses either file.
- **`check14_client.py`** was not run, because the server it starts reads your private CV.
- **`python3 -m copilot.mcp_server` directly,** and connecting Claude Code or any real MCP client. The sample client ran fine over real stdio.
- **CI on GitHub and Python 3.11.** Not run. Tests ran on 3.12 only.
- **Exact creation order within commits.** Git cannot show it. File dates are hints, and some were reset by re-saving files.
- **Your original step notes.** Not in the repository. The step names now come from the list you supplied from your tracker, and I could not compare the plan against the notes themselves.
- **Whether `data/cv.txt` and `data/output.txt` can be deleted.** They are unused by code, but only you know if they matter to you. I did not move or delete them.
- **Cost figures** are estimates at about four characters per token, not measurements, and prices were typed in on 2026-11-17.
