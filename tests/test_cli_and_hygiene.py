"""The command line on sample data, the offline guard itself, and repository hygiene."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from copilot.cli import main
from copilot.llm import LLMError, ask

ROOT = Path(__file__).resolve().parent.parent


def test_score_command_on_sample_data(capsys, sample_jd_path, sample_cv_path):
    assert main(["score", "--jd", sample_jd_path, "--cv", sample_cv_path, "--top", "4"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "Fit score: 14%"
    assert "Matched (" in out and "Missing (" in out


def test_stories_command_lists_the_sample_story(capsys, sample_stories_path):
    assert main(["stories", "--file", sample_stories_path]) == 0
    assert "sample-release-turnaround: Making release handover predictable" in capsys.readouterr().out


def test_eval_command_reports_the_golden_set_and_fails_on_a_failure(capsys):
    assert main(["eval"]) == 1  # exit code 1 while one case fails
    out = capsys.readouterr().out
    assert "fit eval: 3/4 passed (75%)" in out and "FAIL" in out


def test_missing_file_is_reported_not_raised(capsys, sample_cv_path):
    assert main(["score", "--jd", "no-such-file.txt", "--cv", sample_cv_path]) == 1
    assert "file not found" in capsys.readouterr().err


# --- the offline guard

def test_no_api_key_is_visible_to_tests():
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        ask("hello")


def test_the_real_client_cannot_be_created_in_tests(monkeypatch):
    import anthropic

    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    with pytest.raises(AssertionError, match="real Anthropic API"):
        anthropic.Anthropic()


def test_the_local_embedding_model_cannot_load_in_tests():
    from copilot.embeddings import embed_texts

    with pytest.raises(ImportError):
        embed_texts(["x"])

# --- repository hygiene

def tracked_files():
    if not shutil.which("git") or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


def test_only_sample_data_is_tracked():
    for path in tracked_files():
        assert path != ".env" and not path.endswith(".db"), path
        if path.startswith("data/"):
            assert path.startswith("data/sample/"), path


def test_env_example_has_only_the_variable_name():
    """The example shows which setting to make, with nothing filled in."""
    assert (ROOT / ".env.example").read_text() == "ANTHROPIC_API_KEY=\n"
    assert ".env.example" in tracked_files()  # unlike .env, it is meant to be in git


def test_no_api_key_is_tracked():
    key_shape = re.compile("sk-" + "ant-[A-Za-z0-9_-]{20,}")
    for path in tracked_files():
        file = ROOT / path
        if file.is_file() and file.suffix in {".py", ".md", ".json", ".txt", ".yml", ".yaml", ".ini", ""}:
            assert not key_shape.search(file.read_text(errors="ignore")), path
