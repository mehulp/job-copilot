# Demo script: 3 minutes

For an engineering director who is not an expert in AI. Plain words, one idea per step, no jargon without a
one-line explanation. Commands are run from the project folder with the virtual environment active.

**What the audience should remember:** this is a small tool that is cheap to run, checks its own work, and
cannot go beyond the folder it is allowed to read. I measure it honestly, including where it falls short.

## Before the call (2 minutes, once)

```bash
cd job-copilot
source .venv/bin/activate
python3 -m copilot demo | tail -3      # should end with the "Spend" line
python3 -m pytest                      # should end with "passed"
clear
```

- Make the terminal font large and the window about 100 columns wide.
- Have this file and `README.md` open in another window as the fallback.
- The demo prints in under a second. Run it, then scroll up and talk through it, or pipe it to `less`.

## The timed script

### 0:00 to 0:25: the problem (no command)

**Say:** "Applying well for a management role means tailoring everything to the job: which of my experiences to
lead with, how my CV matches, what to say to the recruiter. I built a small tool that does that preparation. It
reads a job description and my CV, scores the fit, picks my best interview stories, and drafts tailored
material. I cared about three things: cost, checking its work, and safety."

### 0:25 to 1:35: the whole flow (one command)

```bash
python3 -m copilot demo
```

Scroll to the top, then walk down. One sentence per step:

| Step on screen | Say |
| --- | --- |
| Header lines | "This run is a **replay** of recorded sample answers, so it cannot fail on stage and costs nothing. With an API key, `--live` runs the real model. All data here is invented." |
| STEP 2, keyword fit, 14% | "First a crude score: how many of the job's words are in my CV. 14%. Useful as a hint, not as a verdict." |
| STEP 3, semantic fit | "Now by meaning. The tool pulls the job's must-haves and finds the closest CV bullet for each. Here, 2 of 7 are covered." Explain *embedding* in one line if asked: "a way of turning text into numbers so that similar meaning ends up close together." |
| STEP 4, stories | "It searches my interview stories and ranks them for this job. The top three are the security audit, handling a conflict and growing a senior engineer: compliance and people leadership, which fits a senior manager role." |
| STEP 5, agent | "An *agent* is a model that chooses which tools to use. It called three tools, then drafted bullets and a recruiter message. It may only use facts already in my CV." Point to the **Grounding check** line. |
| STEP 6, spend | "About two thirds of a cent for this run if it were live. I track that on every call." |

### 1:35 to 2:10: safety (one command)

```bash
python3 -m copilot demo --guardrails
```

**Say:** "Three safety nets, and none of them depends on the model behaving."

1. "The agent can only read inside the data folder. When it asks for `../.env`, where secrets live, it is refused."
2. "Phone numbers and emails are masked."
3. "If the answer claims a number that is not in my CV, like 'cut cycle time by 40%', it is flagged."

**Be upfront:** "The number check reads digits only, so 'fifty' would slip through. I know that limit."

### 2:10 to 2:40: honest measurement (one command)

```bash
python3 -m copilot metrics
```

**Say:** "I keep a small answer key of hand-labelled cases. The scorer gets 3 of 4. I have deliberately left
the failing one failing. I could change a threshold to make it pass, but that would change the ruler, not the
tool. It is an open question: is my label wrong or is the scorer? Cost and speed are on the same page. These
are sample-data numbers, not benchmarks."

### 2:40 to 3:00: close

**Say:** "The same tools are also available over MCP, so any compatible assistant can use them, and the
path guard applies there too. There are 137 automated tests that run with no API key, and CI runs them on
every push. Next I would add more golden cases, search per requirement, and route and cache every command.
Happy to go deeper on any part."

## If asked

- **Why not fine-tune a model?** There are only a handful of stories and they change. Retrieval keeps the
  answers tied to my real text, and a story can be cited by id. See `docs/DECISIONS.md`.
- **What does it cost?** About $0.0065 for the whole flow, estimated. Cheap models do the reading, the stronger
  one only runs the agent. An answer cache means an identical question is never paid for twice.
- **How do you know it is right?** I do not claim that. I measure the parts I can: the answer key, the number
  check, and the tests. The weakest part is the keyword score, which is why the demo also looks at meaning.
- **Is the live mode real?** It is built and tested with stand-ins, but I have not run it against the real API as
  part of preparing this demo. Say so plainly if asked.

## If something fails

| What goes wrong | What to do |
| --- | --- |
| `ModuleNotFoundError` | The virtual environment is not active: `source .venv/bin/activate` |
| `file not found: data/sample/...` | Wrong folder: `cd` into the project folder |
| Output scrolls past too fast | Run `python3 -m copilot demo \| less` and page through it |
| The demo errors for any other reason | Run `python3 -m pytest` instead. Passing tests show the same logic working, and it takes seconds. Then walk through `README.md` ("What the demo shows", "Results") |
| The terminal is unusable | Show `README.md` in a browser: it has the real output, the architecture diagram and the results table |
| Someone asks to see it live | Run `python3 -m copilot demo --live` only if a key is set and you have tested it that day. Otherwise say it falls back to the replay, and that the replay is labelled as one |
