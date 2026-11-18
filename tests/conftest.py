"""Shared test setup. Tests run offline: no API key, no paid calls, no model download."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "sample"

# The real local embedding model must never load during tests. With None in sys.modules,
# "from fastembed import ..." raises ImportError, so an accidental use fails loudly.
sys.modules["fastembed"] = None


@pytest.fixture(autouse=True)
def offline_guard(monkeypatch):
    """Run every test from the repo root, with no API key and no way to reach the real API."""
    monkeypatch.chdir(ROOT)
    # copilot.llm calls load_dotenv() on import, which can put a real key in the environment.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to call the real Anthropic API.")

    import anthropic

    monkeypatch.setattr(anthropic, "Anthropic", refuse)


@pytest.fixture
def sample_cv_path() -> str:
    return str(SAMPLE / "cv.json")


@pytest.fixture
def sample_jd_path() -> str:
    return str(SAMPLE / "jd.txt")


@pytest.fixture
def sample_stories_path() -> str:
    return str(SAMPLE / "stories.json")


WORDS = ["release", "late", "dashboard", "onboard", "weeks", "configuration", "coach", "promoted", "engineer"]


@pytest.fixture
def word_embed():
    """A tiny fake embedder: one number per word in WORDS, counting how often it appears."""

    def embed(texts):
        return [[float(text.lower().count(word)) for word in WORDS] for text in texts]

    return embed
