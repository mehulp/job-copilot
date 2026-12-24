import json
import re

from copilot.evals import redact_contact, run_fit_eval, safe_path, ungrounded_numbers

data = json.load(open("data/sample/golden_fit.json"))


def scorer(jd: str, cv: str) -> float:
    """A tiny stand-in for the real scorer: percent of JD words found in the CV."""
    jd_words, cv_words = set(re.findall(r"[a-z]+", jd)), set(re.findall(r"[a-z]+", cv))
    return 100 * len(jd_words & cv_words) / len(jd_words)


report = run_fit_eval(data["cv"], data["cases"], scorer)
print(f"fit eval: {report.passed}/{report.total} passed ({report.rate:.0%})")
for line in report.failures:
    print("  FAIL", line)

evidence = "Lead 15 engineers. Release handover met its deadline in about 90% of 22 cycles."
print("invented:", ungrounded_numbers("I led 15 engineers and cut cycle time by 40%.", evidence))
print("invented:", ungrounded_numbers("I led 15 engineers across 22 cycles.", evidence))

print("allowed:", safe_path("jd.txt", "data/sample").name)
try:
    safe_path("../../.env", "data/sample")
except ValueError as err:
    print("blocked:", err)
print(redact_contact("Mail me at mehul@example.com or call +91 98765 43210."))