# Design decisions

Short records of the real choices visible in the code. Where a reason is written down in the code or docs, the
record says where. Where it is **inferred**, it says "inferred, please confirm": I read the choice from the code
and guessed the reason, and the author should correct anything that is wrong.

## 1. A local embedding model

- **Decision:** embeddings come from a small model that runs on the machine (`BAAI/bge-small-en-v1.5`, through
  `fastembed`), loaded only when first needed (`copilot/embeddings.py`).
- **Options:** a hosted embeddings API; a local model; keyword matching only.
- **Why:** inferred, please confirm. Likely no per-call cost, no key needed for search, and the CV and stories
  never leave the machine (the README's privacy section stresses keeping personal data local). The code comment
  says only that the library is imported lazily so scripts start fast.
- **Trade-off:** a download of about 130 MB on first use; a small model is less accurate than a large hosted one.

## 2. A cheap default model, with routing

- **Decision:** the default model is the cheapest (`MODEL` in `copilot/llm.py`), and `ROUTES` in `copilot/cost.py`
  sends the agent to a stronger one. The comment there says "Cheap by default."
- **Options:** one strong model everywhere; one cheap model everywhere; route by task.
- **Why:** documented in `cost.py` as a cost choice. The cheap model handles reading and summarising; the
  stronger one is kept for the agent's tool use.
- **Trade-off:** routing is not wired into the older commands. They call the default model directly, so the saving
  only applies where `pick_model` is used (the demo). The prices need re-checking when they change.

## 3. Retrieval (RAG) instead of fine-tuning

- **Decision:** the interview stories are searched and the best ones are put into the prompt (`vectorstore.py`,
  `rag.py`). No model is trained.
- **Options:** fine-tune a model on the stories; put every story in every prompt; retrieve the best few.
- **Why:** inferred, please confirm. There are a handful of stories that change often, training would cost more
  than it saves, and retrieval lets each answer cite a story by id. The system prompt in `rag.py` says "Use only
  the stories you are given. Never invent facts."
- **Trade-off:** answers are only as good as the search. Searching with a whole job description favours people
  stories over delivery stories (see the README's limits).

## 4. SQLite for the application tracker

- **Decision:** applications are stored in a single local SQLite file (`copilot/db.py`).
- **Options:** a JSON file; SQLite; a hosted database.
- **Why:** inferred, please confirm. It is in the standard library, needs no server, and gives real queries by
  status.
- **Trade-off:** single user, single machine. Nothing is synced.

## 5. Offline-testable design with injected functions

- **Decision:** anything that costs money or needs a download is a parameter with a real default:
  `ask_fn=ask`, `embed=embed_texts`, `call=call_model`. Tests and the demo pass fakes.
- **Options:** call the real services in tests; mock at the library level; inject functions.
- **Why:** visible in every `try_*.py` and `check*.py` script, which run with fakes. It keeps tests free, fast and
  repeatable, and lets CI run with no secrets.
- **Trade-off:** a fake can agree with a bug. In this project, `compare_models` once called its ask function with
  the arguments in the wrong order, and the fake used the same wrong order, so the check passed while the real
  call failed. The fix was to pass arguments by name. Fakes check the logic, not the contract with the real
  service, which is why the `--live` path still needs a real run.

## 6. Guardrails as code, not as prompts

- **Decision:** safety checks are plain functions in `copilot/evals.py`: `safe_path` (wired into the tools),
  `ungrounded_numbers`, and `redact_contact`.
- **Options:** ask the model to behave in the prompt; check outputs in code; both.
- **Why:** inferred, please confirm. Code checks do not depend on the model complying, and they can be tested.
  The `evals.py` docstring describes testing "the parts of the copilot that are not plain code."
- **Trade-off:** the checks are narrow. The number check reads digits only; the redaction patterns cover common
  formats. Only `safe_path` is wired into a running path (the tools). The others are building blocks, applied in
  the demo.

## 7. Caching model answers

- **Decision:** `CachedAsk` (`copilot/cost.py`) stores an answer on disk under a key made from the model, the
  system prompt and the user prompt. A repeat costs nothing. `prompt_cache_cost` models the saving from the
  API's own prompt caching.
- **Options:** no cache; cache by exact prompt; cache by similarity.
- **Why:** documented in the module docstring: "never pay twice."
- **Trade-off:** only exact repeats hit. The key ignores settings such as `max_tokens`. A stored answer can go
  stale when the model changes (the model is in the key, so a new model misses, which is the safe way round).

## 8. A golden set that is pinned, not tuned

- **Decision:** the fit scorer is checked against hand-labelled cases (`data/sample/golden_fit.json`), and the
  current result (3 of 4) is pinned in the tests. The failing case is left failing.
- **Options:** move the threshold until all pass; relabel; keep the failure visible.
- **Why:** the experiments in the project's evals step make this point (they are not stored in the repo): moving a
  cut to pass a test changes the yardstick, not the tool. The test docstring in `tests/test_guardrails.py`
  records it.
- **Trade-off:** the pass rate looks worse. It is also honest, and it flags a real question about the label or the
  scorer.

## 9. The demo is a replay, with a stand-in embedder (made during the polish)

- **Decision:** `python3 -m copilot demo` replays hand-written answers through `CachedAsk`, scripts the agent's
  model turns (the tools run for real), and uses a deterministic character-n-gram embedder. `--live` uses the
  real model and the local embedding model.
- **Options:** always live; a screen recording only; an offline replay with live as an option.
- **Why:** a demo to hiring managers must not fail on stage, and the tests and CI must never call a paid
  service. This choice was made while preparing the demo, so please confirm it.
- **Trade-off:** the offline numbers describe the stand-in, not the real model. The demo labels this on screen,
  and a test fails if the recording drifts from the prompts. The live path is covered with fakes only.

## 10. One set of tools for the agent and the MCP server

- **Decision:** `copilot/tools.py` holds the tool functions and their descriptions once. The agent and the MCP
  server (`mcp_server.py`) both read them.
- **Options:** separate tool code per client; one shared registry.
- **Why:** inferred, please confirm. One definition means one place for the path guard, and a change reaches
  every client.
- **Trade-off:** the tools read fixed paths (`data/cv.json`), so a sample-data server needs a small wrapper
  (`demo/mcp_sample_server.py`) to point them elsewhere.
