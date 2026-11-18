"""Evals and guardrails: golden set, band cuts, grounding, safe paths, redaction (was check15.py)."""
import json
import re
from pathlib import Path

import pytest

from copilot.cli import keyword_scorer
from copilot.evals import fit_band, redact_contact, run_fit_eval, safe_path, ungrounded_numbers

# --- the fit bands and the golden set

def test_fit_band_cuts():
    assert [fit_band(p) for p in (100, 70, 69.9, 40, 39.9, 0)] == [
        "strong", "strong", "partial", "partial", "weak", "weak",
    ]


def test_run_fit_eval_counts_passes_and_reports_each_failure():
    cases = [
        {"name": "a", "jd": "x", "expected": "strong"},
        {"name": "b", "jd": "y", "expected": "weak"},
    ]
    report = run_fit_eval("cv", cases, scorer=lambda jd, cv: 90)
    assert (report.total, report.passed, report.rate) == (2, 1, 0.5)
    assert len(report.failures) == 1 and "expected weak, got strong" in report.failures[0]


def test_golden_set_baseline():
    """Pinned at the current result: 3 of 4 pass.

    The failing case is "thin overlap": 1 of 4 words matches (25%), which is "weak" at the 40% cut,
    while the label says "partial". That is a real question about the label or the scorer. Do not
    move the cut to make it pass: that tunes the yardstick, not the copilot.
    """
    data = json.load(open("data/sample/golden_fit.json"))
    report = run_fit_eval(data["cv"], data["cases"], keyword_scorer)
    assert (report.total, report.passed) == (4, 3)
    assert len(report.failures) == 1
    assert "expected partial, got weak" in report.failures[0]

# --- the grounding check

EVIDENCE = "Lead 15 engineers. Release handover met its deadline in about 90% of 22 cycles."


def test_invented_number_is_flagged():
    assert ungrounded_numbers("I led 15 engineers and cut cycle time by 40%.", EVIDENCE) == ["40"]


def test_grounded_numbers_pass():
    assert ungrounded_numbers("I led 15 engineers across 22 cycles.", EVIDENCE) == []


def test_numbers_match_with_or_without_thousands_commas():
    assert ungrounded_numbers("Saved $1,000 a year", "Saved $1000 a year") == []
    assert ungrounded_numbers("Saved $1000 a year", "Saved $1,000 a year") == []
    assert ungrounded_numbers("Saved $2,000 a year", "Saved $1,000 a year") == ["2000"]
    assert ungrounded_numbers("Saved 500", "Saved $1,500 a year") == ["500"]


def test_spelled_out_numbers_are_a_known_gap():
    """A known limit, pinned so it is visible: the check only reads digits."""
    assert ungrounded_numbers("I managed fifty engineers", EVIDENCE) == []

# --- safe_path

def test_safe_path_allows_files_inside_the_root(tmp_path):
    (tmp_path / "jd.txt").write_text("x")
    assert safe_path("jd.txt", str(tmp_path)) == (tmp_path / "jd.txt").resolve()


@pytest.mark.parametrize("bad", ["../../.env", "../secret.txt", "/etc/passwd", "sub/../../escape"])
def test_safe_path_blocks_anything_outside_the_root(tmp_path, bad):
    with pytest.raises(ValueError, match="not inside root"):
        safe_path(bad, str(tmp_path))

# --- redaction

def test_redact_contact_hides_emails_and_phone_numbers():
    text = redact_contact("Mail me at alex.sample@example.com or call +91 98765 43210.")
    assert text == "Mail me at [email] or call [phone]."


def test_redact_contact_leaves_other_text_alone():
    assert redact_contact("Led 12 engineers in 2021.") == "Led 12 engineers in 2021."
