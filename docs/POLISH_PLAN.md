# Polish plan: a reliable 3-minute demo

Branch: `polish-demo`. The rule for everything below: **add, don't refactor.** Existing commands keep
their behaviour. Everything runs offline with no API key; a real model is used only behind `--live`.

## What I read first

- All of `copilot/`, the README, `requirements.txt`, `.gitignore`, the `check*.py` and `try_*.py` scripts,
  `data/sample/`, and the git log (3 commits on `main`, in sync with `origin/main`).
- I did **not** open `.env`, or the real data in `data/` (CV, stories, index, database, real job description).

## Phase 1: safety audit (done)

| Check | Result |
| --- | --- |
| `.env` ignored | Yes. Never committed (no commit touches it). |
| Real data ignored (`data/cv.json`, `stories.json`, `story_index.json`, `copilot.db`, `jd.txt`, `output.txt`) | Yes, by `data/*` with `!data/sample/`. Never committed. |
| Cache and vector index ignored (`data/cache.json`, `data/story_index.json`) | Yes, same rule. |
| `.venv`, `__pycache__` ignored | Yes. |
| `.pytest_cache`, Windows `:Zone.Identifier` files ignored | **No. Added in this phase.** |
| API-key patterns (`sk-ant`, `sk-...`, `ANTHROPIC_API_KEY=`) in any revision, and in the working tree | None found. |
| Personal data (emails, phone numbers) in tracked files, and in any revision | None found. Sample data is invented ("Alex Sample", "Example Cloud Ltd"). |

Notes, not blockers:

1. `data/sample/jd.txt` is byte-for-byte identical to your private `data/jd.txt` (same hash). It names no
   company, no contact and no URL, and it was already in the first commit, which is on `origin/main`.
   If that job description came from a real posting you would rather not publish, replace the sample file.
2. The README clone URL contains your GitHub handle (`mehulp`). That is your own repository, so I left it.
3. Several older scripts read the real, ignored files: `try_models.py`, `fit_score.py` (already broken:
   it imports `load_json_file`, which does not exist) and, through the MCP server, `check14_client.py`.
   I did not run them. The new tests and the demo use `data/sample/` only.
   (Update: `fit_score.py` was later removed, because the `score` command does the same thing, and
   `show_stories.py` and `try_models.py` now read `data/sample/`.)

## Starting point

Steps 13 to 16 (agent, tools, MCP server, evals, cost) existed only as uncommitted files. They were committed
first, unchanged, as a baseline, so CI has something to run and my diffs stay readable.

## Phases

2. **Tests** (`tests/`, pytest): the `check*.py` and `try_*.py` scripts become offline tests that use fakes
   and injected functions. A guard in `conftest.py` makes any accidental real API call or model download fail.
   The golden set is pinned at its current result (3 of 4). I do not tune the threshold to make it pass.
3. **CI**: GitHub Actions on push and pull request, Python 3.11 and 3.12, `pytest`, no secrets.
4. **Demo**: `python3 -m copilot demo` (offline by default, recorded answers replayed through `CachedAsk`;
   `--live` needs a key) and `demo --guardrails`. Also `demo/mcp_demo.md` and a small client script.
5. **Metrics**: `python3 -m copilot metrics`.
6. **README** rewrite with a Mermaid diagram, quickstart, sample output and an honest limits section.
7. **Docs**: `docs/DEMO_SCRIPT.md` (timed script and fallbacks) and `docs/DECISIONS.md`.

## Design decisions made while planning

- The only edit to existing code is an optional `ask_fn=ask` parameter on `extract_requirements`, the same
  injection pattern `suggest` and `compare_models` already use. Behaviour with the default is unchanged.
- The offline demo uses a small deterministic **stand-in embedder** (hashed words) so it needs no model
  download and gives the same numbers every run. It is lexical, not semantic, and the demo labels it as such.
  `--embeddings local` uses the real local model.
- The two text calls (requirement extraction, story advice) are replayed through `CachedAsk`. The agent's
  tool-use turns cannot go through a text cache, so they are replayed by a scripted call. Tools run for real.
- Token and dollar figures in offline mode are estimates (about 4 characters per token) and are labelled
  as estimates. Nothing is billed.
