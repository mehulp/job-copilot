"""Tests for the parts of the copilot that are not plain code: scores, answers, inputs."""
import re
from dataclasses import dataclass, field
from pathlib import Path


def fit_band(percent: float) -> str:
    # TODO 1: 70 or more is "strong", 40 or more is "partial", anything lower is "weak".
    #         Hint 1: check the highest cut first and return as soon as one matches.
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
    # TODO 2: for each case, call scorer(case["jd"], cv), turn the result into a band,
    #         and compare with case["expected"]. Count every case in total, count a match in
    #         passed, and on a mismatch add a line to failures like
    #         "thin overlap: expected partial, got weak".
    #         Hint 1: start with report = EvalReport(), loop, then return report.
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
    # TODO 3: return the numbers in answer that do not appear anywhere in evidence.
    #         Hint 1: NUMBER.findall(text) gives every number in a text as strings.
    #         A set of the evidence numbers makes the lookup easy.
    answer_numbers = {n.replace(",", "") for n in NUMBER.findall(answer)}
    evidence_numbers = {n.replace(",", "") for n in NUMBER.findall(evidence)}
    return [num for num in answer_numbers if num not in evidence_numbers]


def safe_path(path: str, root: str) -> Path:
    # TODO 4: join root and path, resolve it to a full path, and refuse (ValueError) if the
    #         result is not inside root. Otherwise return it.
    #         Hint 1: Path(root) / path, then .resolve(), then .is_relative_to(...) on the
    #         resolved root too.
    full_path = (Path(root) / path).resolve()
    resolved_root = Path(root).resolve()
    if not full_path.is_relative_to(resolved_root):
        raise ValueError(f"Path {full_path} is not inside root {resolved_root}")
    return full_path


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s-]{8,}\d")


def redact_contact(text: str) -> str:
    # TODO 5: replace emails with "[email]" and phone numbers with "[phone]".
    #         Hint 1: a compiled pattern has .sub(replacement, text). Do the emails first.
    text = EMAIL.sub("[email]", text)
    text = PHONE.sub("[phone]", text)
    return text