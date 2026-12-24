"""Tests for the parts of the copilot that are not plain code: scores, answers, inputs."""
import re
from dataclasses import dataclass, field
from pathlib import Path


def fit_band(percent: float) -> str:
    if percent >= 70:
        return "strong"
    elif percent >= 40:
        return "partial"
    else:
        return "weak"


@dataclass
class EvalReport:
    total: int = 0
    passed: int = 0
    failures: list[str] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


def run_fit_eval(cv: str, cases: list[dict], scorer) -> EvalReport:
    report = EvalReport()
    for case in cases:
        jd = case["jd"]
        expected = case["expected"]
        result = scorer(jd, cv)
        band = fit_band(result)
        report.total += 1
        if band == expected:
            report.passed += 1
        else:
            report.failures.append(f"{jd}: expected {expected}, got {band}")
    return report


NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def ungrounded_numbers(answer: str, evidence: str) -> list[str]:
    answer_numbers = {n.replace(",", "") for n in NUMBER.findall(answer)}
    evidence_numbers = {n.replace(",", "") for n in NUMBER.findall(evidence)}
    return [num for num in answer_numbers if num not in evidence_numbers]


def safe_path(path: str, root: str) -> Path:
    full_path = (Path(root) / path).resolve()
    resolved_root = Path(root).resolve()
    if not full_path.is_relative_to(resolved_root):
        raise ValueError(f"Path {full_path} is not inside root {resolved_root}")
    return full_path


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s-]{8,}\d")


def redact_contact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    text = PHONE.sub("[phone]", text)
    return text