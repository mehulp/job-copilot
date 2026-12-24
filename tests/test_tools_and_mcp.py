"""The agent's tools, their path guard, and the MCP server (was check14.py)."""
import asyncio
import json

import pytest

from copilot import tools
from copilot.agent import run_tool
from copilot.tools import REGISTRY, TOOLS, data_file
from copilot.vectorstore import Hit

# --- the path guard in front of the tools

@pytest.mark.parametrize("bad", ["../.env", ".env", "data/../.env", "/etc/passwd", "data/../copilot/llm.py"])
def test_tools_refuse_paths_outside_data(bad, monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="not inside root"):
        data_file(bad)
    # best_stories loads the story index before it checks the path, so give it one (the real
    # index is a local, untracked file that a fresh checkout does not have).
    index = tmp_path / "index.json"
    index.write_text("[]")
    monkeypatch.setattr(tools, "INDEX_PATH", str(index))
    # Through the agent, the refusal reaches the model as an error it can read, and nothing is read.
    for name in ("score_fit", "best_stories"):
        result = json.loads(run_tool(name, {"jd_path": bad}, REGISTRY))
        assert "not inside root" in result["error"]


@pytest.mark.parametrize("ok", ["data/sample/jd.txt", "data/jd.txt", "data/sample/../sample/jd.txt"])
def test_tools_accept_paths_inside_data(ok):
    assert data_file(ok).endswith("jd.txt")


# --- the tools themselves, on sample data

def test_score_fit_tool_on_sample_data(monkeypatch, sample_cv_path):
    monkeypatch.setattr(tools, "CV_PATH", sample_cv_path)
    result = tools.score_fit_tool("data/sample/jd.txt")
    assert result["fit_percent"] == 14
    assert result["missing_keywords"] == sorted(result["missing_keywords"])
    assert len(result["missing_keywords"]) <= 40


def test_list_cv_bullets_tool_on_sample_data(monkeypatch, sample_cv_path):
    monkeypatch.setattr(tools, "CV_PATH", sample_cv_path)
    assert len(tools.list_cv_bullets_tool()) == 3


def test_best_stories_tool_passes_top_as_k_and_rounds_scores(monkeypatch, tmp_path):
    index = tmp_path / "index.json"
    index.write_text("[]")
    monkeypatch.setattr(tools, "INDEX_PATH", str(index))
    seen = {}

    def fake_retrieve(query, index, k):
        seen["k"] = k
        return [Hit(id="s1", title="Story one", score=0.71234, text="...")]

    monkeypatch.setattr(tools, "retrieve", fake_retrieve)
    result = tools.best_stories_tool("data/sample/jd.txt", top=2)
    assert seen["k"] == 2
    assert result == [{"id": "s1", "title": "Story one", "score": 0.71}]


def test_every_tool_description_matches_a_registered_function():
    assert sorted(spec["name"] for spec in TOOLS) == sorted(REGISTRY)
    for spec in TOOLS:
        assert spec["description"] and spec["input_schema"]["type"] == "object"

# --- the MCP server, in process

mcp_server = pytest.importorskip("copilot.mcp_server")

FAKE_TOOLS = [{"name": "score_fit", "description": "Score a job description"}]


def fake_score_fit(jd_path: str) -> dict:
    return {"fit_percent": 41, "jd_path": jd_path}


def test_server_lists_the_three_real_tools():
    listed = asyncio.run(mcp_server.build_server().list_tools())
    assert sorted(tool.name for tool in listed) == ["best_stories", "list_cv_bullets", "score_fit"]


def test_server_builds_each_schema_from_the_function_signature():
    server = mcp_server.build_server({"score_fit": fake_score_fit}, FAKE_TOOLS)
    listed = asyncio.run(server.list_tools())
    assert listed[0].input_schema["required"] == ["jd_path"]


def test_server_calls_a_tool_and_returns_its_result():
    server = mcp_server.build_server({"score_fit": fake_score_fit}, FAKE_TOOLS)
    result = asyncio.run(server.call_tool("score_fit", {"jd_path": "jd.txt"}))
    assert result.is_error is False
    assert json.loads(result.content[0].text) == {"fit_percent": 41, "jd_path": "jd.txt"}


def test_server_rejects_a_missing_argument_and_an_unknown_tool():
    server = mcp_server.build_server({"score_fit": fake_score_fit}, FAKE_TOOLS)
    for name, arguments in [("score_fit", {}), ("nope", {})]:
        with pytest.raises(Exception) as err:
            asyncio.run(server.call_tool(name, arguments))
        assert type(err.value).__name__ == "ToolError"
