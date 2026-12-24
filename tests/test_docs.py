"""The docs only mention commands and files that exist."""
import re
from pathlib import Path

import pytest

from copilot.cli import build_parser

ROOT = Path(__file__).resolve().parent.parent
DOCS = ["README.md", "docs/DEMO_SCRIPT.md", "docs/DECISIONS.md", "docs/POLISH_PLAN.md", "demo/mcp_demo.md"]

# Files that are private, or made on demand, so they are not in a fresh checkout.
NOT_TRACKED = {"data/sample/story_index.json"}
CHECKED_PREFIXES = ("copilot/", "docs/", "demo/", "tests/", ".github/", "data/sample/")


def subcommands() -> set[str]:
    parser = build_parser()
    action = next(a for a in parser._actions if a.dest == "command")
    return set(action.choices)


def text_of(doc: str) -> str:
    return (ROOT / doc).read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", DOCS)
def test_every_command_in_the_docs_exists(doc):
    mentioned = set(re.findall(r"python3 -m copilot (?!\.)([a-z][a-z-]*)", text_of(doc)))
    assert mentioned <= subcommands(), f"{doc}: unknown commands {mentioned - subcommands()}"


@pytest.mark.parametrize("doc", DOCS)
def test_every_path_in_the_docs_exists(doc):
    for token in re.findall(r"`([A-Za-z0-9_./-]+)`", text_of(doc)):
        if token.startswith(CHECKED_PREFIXES) and token not in NOT_TRACKED:
            assert (ROOT / token).exists(), f"{doc}: {token} does not exist"


def test_every_python_file_the_readme_names_exists():
    for name in set(re.findall(r"\b([a-z_0-9]+\.py)\b", text_of("README.md"))):
        assert any((ROOT / folder / name).exists() for folder in ("", "copilot", "demo", "tests")), name


def test_the_readme_documents_every_command():
    readme = text_of("README.md")
    for command in subcommands():
        assert f"`{command}" in readme, f"README does not mention the {command} command"


def test_the_readme_has_a_ci_badge_for_the_workflow_that_exists():
    assert "actions/workflows/ci.yml/badge.svg" in text_of("README.md")
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
