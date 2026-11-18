# Connect the copilot to an MCP client

The copilot's tools are also available as an [MCP](https://modelcontextprotocol.io) server, so any MCP
client (Claude Code, for example) can call them. The tools are the same three the agent uses:

| Tool | What it does | Needs |
| --- | --- | --- |
| `score_fit` | Keyword fit between the CV and a job description file | nothing |
| `list_cv_bullets` | Every experience bullet in the CV | nothing |
| `best_stories` | The stories closest in meaning to a job description | a story index and the local embedding model |

File paths given to the tools must be inside `data/`. Anything else is refused.

## Use the sample data, not your own

The real server reads `data/cv.json`, which is your private CV. For a demo, run the sample wrapper instead.
It points the same tools at the invented sample CV (`data/sample/cv.json`) and changes nothing else.

All commands run from the project folder, with the virtual environment's Python (`.venv/bin/python`).

## 1. Check it works, with the small Python client (no MCP client needed)

```bash
.venv/bin/python demo/mcp_client_demo.py
```

Expected output (the traceback on stderr after the last note is the server logging the refused call):

```text
tools: best_stories, list_cv_bullets, score_fit
list_cv_bullets: is_error=False
  Led 12 engineers building a multi-tenant platform on AWS. Cut new-service onboarding from 3 weeks to 1 ...
score_fit(data/sample/jd.txt): is_error=False
  { "fit_percent": 14, "missing_keywords": [ "accountable", "apis", ...
  fit_percent = 14
A path outside data/ is refused. The server prints a traceback on stderr when it does: expected.
score_fit(../.env): is_error=True
  Error executing tool score_fit
```

## 2. Connect Claude Code

Register the server (use absolute paths; replace `/path/to/job-copilot`):

```bash
claude mcp add job-copilot -- /path/to/job-copilot/.venv/bin/python /path/to/job-copilot/demo/mcp_sample_server.py
```

Then, inside Claude Code:

1. Run `/mcp`. `job-copilot` should be listed as connected, with three tools.
2. Ask: *"Use the job-copilot tools to score data/sample/jd.txt and tell me the biggest keyword gaps."*
3. Claude calls `mcp__job-copilot__score_fit` (tool names are shown as `mcp__<server>__<tool>`) and answers from the result.
4. Ask: *"Now score ../.env."* The call is refused: the path guard works for any client, not just this project's agent.

Remove it afterwards with `claude mcp remove job-copilot`.

## 3. Any other MCP client

Most clients take a JSON entry like this (use absolute paths):

```json
{
  "mcpServers": {
    "job-copilot": {
      "command": "/path/to/job-copilot/.venv/bin/python",
      "args": ["/path/to/job-copilot/demo/mcp_sample_server.py"]
    }
  }
}
```

## Optional: enable `best_stories`

It needs a story index built from the sample stories, which uses the local embedding model (about 130 MB,
downloaded the first time). The index is not committed.

```bash
python3 -m copilot index --stories data/sample/demo_stories.json --out data/sample/story_index.json
```

## What is not verified here

The Python client above is run in the test suite (as a slow test) and against the real server over stdio.
Connecting Claude Code or another client is a manual step. The `claude mcp add` syntax matches
`claude mcp add --help`, but the connection itself was not tested end to end when this was written.
