"""Keywords, scoring, CV data, storage, models and the SQLite tracker."""
import pytest

from copilot import db
from copilot.cvdata import cv_evidence, cv_to_text
from copilot.keywords import extract_keywords
from copilot.models import Application, Job
from copilot.scoring import fit_score, format_report
from copilot.storage import DataFileError, load_json, save_json
from copilot.textio import load_text


def test_keywords_are_lowercase_and_drop_stopwords():
    words = extract_keywords("The Python and AWS team, with C#")
    assert {"python", "aws", "team"} <= words
    assert "the" not in words and "and" not in words
    assert "c#" not in words  # shorter than the minimum length


def test_fit_score_counts_matched_and_missing():
    score, matched, missing = fit_score({"a1", "b2", "c3", "d4"}, {"a1", "b2"})
    assert score == 50
    assert matched == {"a1", "b2"}
    assert missing == {"c3", "d4"}


def test_fit_score_with_no_job_keywords_is_zero():
    assert fit_score(set(), {"python"})[0] == 0


def test_format_report_truncates_long_lists():
    report = format_report(50, {"a"}, {"x", "y", "z"}, max_items=1)
    assert report.splitlines()[0] == "Fit score: 50%"
    assert "Missing (3): x ... (+2 more)" in report


def test_sample_cv_scores_14_percent_against_sample_jd(sample_cv_path, sample_jd_path):
    jd = extract_keywords(load_text(sample_jd_path))
    cv = extract_keywords(cv_to_text(load_json(sample_cv_path)))
    assert fit_score(jd, cv)[0] == 14


def test_cv_evidence_collects_every_bullet(sample_cv_path):
    bullets = cv_evidence(load_json(sample_cv_path))
    assert len(bullets) == 3
    assert bullets[0].startswith("Led 12 engineers")


def test_cv_evidence_tolerates_missing_sections():
    assert cv_evidence({}) == []
    assert cv_evidence({"experience": [{"title": "x"}]}) == []


def test_load_json_names_the_bad_line(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(DataFileError, match="line 1"):
        load_json(str(bad))


def test_save_and_load_json_round_trip(tmp_path):
    path = str(tmp_path / "data.json")
    save_json({"name": "Alex", "accent": "é"}, path)
    assert load_json(path) == {"name": "Alex", "accent": "é"}


def test_application_status_rules():
    app = Application(job=Job(company="Example", title="Engineer"))
    assert app.days_since_applied() is None
    app.mark_applied("v1")
    assert app.status == "applied" and app.days_since_applied() == 0
    app.set_status("interviewing")
    assert app.status == "interviewing"
    with pytest.raises(ValueError, match="ghosted"):
        app.set_status("ghosted")


def test_tracker_add_list_and_update(tmp_path):
    conn = db.connect(str(tmp_path / "test.db"))
    app_id = db.add_application(conn, Application(job=Job(company="Example", title="Engineering Manager")))
    assert [a.job.company for a in db.list_applications(conn)] == ["Example"]

    db.update_status(conn, app_id, "applied")
    assert db.list_applications(conn, status="applied")[0].id == app_id
    assert db.list_applications(conn, status="offer") == []

    with pytest.raises(db.ApplicationNotFound):
        db.update_status(conn, 999, "applied")
    with pytest.raises(ValueError):
        db.update_status(conn, app_id, "ghosted")
