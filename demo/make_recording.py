"""Write data/sample/demo_recording.json: the recorded answers the offline demo replays.

The answers are hand-written sample output, not model output. This script runs the real demo flow
with a recording ask function, so every answer is stored under the exact key (model, system prompt,
user prompt) that the demo will look up. Run it again after changing a prompt, the sample data or
the stand-in embedder:

    python3 demo/make_recording.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from copilot import extract, rag  # noqa: E402
from copilot.cost import cache_key  # noqa: E402
from copilot.demo import STANDIN_THRESHOLD, Backend, run_demo  # noqa: E402
from copilot.llm import MODEL, Reply  # noqa: E402
from copilot.offline import STANDIN_LABEL, Metered, ScriptedAgent, standin_embed  # noqa: E402

JD = "data/sample/jd.txt"
CV = "data/sample/cv.json"
STORIES = "data/sample/demo_stories.json"
OUT = ROOT / "data" / "sample" / "demo_recording.json"

NOTE = (
    "SAMPLE OUTPUT. Every answer in this file was written by hand for the demo. None of it was produced by "
    "a model. Keys are hashes of (model, system prompt, user prompt). Regenerate with demo/make_recording.py."
)

REQUIREMENTS = {
    "title": "Senior Engineering Manager - Cloud Platform Engineering",
    "seniority": "senior manager",
    "location": "Pune / Bangalore (hybrid)",
    "must_have": [
        "12+ years of software engineering experience, including 5+ years managing engineering teams",
        "Experience leading teams that build and operate cloud-native, multi-tenant SaaS platforms on AWS",
        "A solid understanding of distributed systems, microservices, APIs, messaging and queues, caching and databases",
        "A track record of improving delivery predictability and release quality",
        "Hands-on familiarity with Go, Java or Python",
        "Excellent communication skills and the ability to influence across teams and levels",
        "Bachelor's degree in Computer Science, Information Technology or a related field",
    ],
    "nice_to_have": [
        "Azure or GCP experience",
        "Experience managing managers or leading multiple teams at the same time",
        "Experience in regulated or compliance-driven environments (FedRAMP, SOC 2, ISO 27001)",
        "Experience with Kubernetes, Terraform and observability tooling",
        "Exposure to generative AI, LLM-based applications or ML platforms",
    ],
    "responsibilities": [
        "Lead and grow a group of engineering managers and senior engineers",
        "Own the platform roadmap and delivery",
        "Drive reliability through clear SLOs, observability and incident management",
        "Improve release engineering across many teams",
        "Work with Security and Compliance on audit requirements",
        "Communicate clearly with senior stakeholders",
    ],
}

ADVICE = {
    "sample-release-turnaround": (
        "[sample-release-turnaround] Best fit: the track record of improving delivery predictability and release quality.",
        "Emphasise: teams owning their own deadlines, and the dashboard that made risk visible.",
    ),
    "sample-config-onboarding": (
        "[sample-config-onboarding] Best fit: running a shared multi-tenant platform that product teams build on.",
        "Emphasise: the move to configuration-driven onboarding and how it let teams work on their own.",
    ),
    "sample-growing-senior-engineer": (
        "[sample-growing-senior-engineer] Best fit: leading senior people and influencing across levels.",
        "Emphasise: the written definition of 'ready' and how you made sure leadership saw the results.",
    ),
    "sample-security-audit": (
        "[sample-security-audit] Best fit: working with Security and Compliance. It supports the compliance plus, not a must-have.",
        "Emphasise: one owner per control, and fixing issues inside the normal sprint plan.",
    ),
    "sample-team-conflict": (
        "[sample-team-conflict] Best fit: communication and influence across teams and levels.",
        "Emphasise: speaking to each person first. It has no measured outcome, so do not overclaim one.",
    ),
}

AGENT_FINAL = """Fit and gaps
Keyword fit is {fit_percent}%. That is low mostly because the job lists many specific terms. Biggest gaps: {missing}.
The CV is strongest on cloud platform leadership. It says little about compliance, Kubernetes or Terraform.

Stories to prepare
{story_lines}

CV bullets, reworded for this job
- Led 12 engineers building a multi-tenant cloud platform on AWS, the kind of shared platform this role owns.
- Cut new-service onboarding from 3 weeks to 1 with a configuration-driven design, improving delivery predictability for product teams.
- Raised on-time release handover from 60% to 90% with a team-owned release model, improving release quality across teams.

Message to the recruiter
Hello, I saw the Senior Engineering Manager role on your cloud platform team.
I lead a team that builds a multi-tenant platform on AWS, and I care about predictable delivery.
Recent work: faster service onboarding and more reliable release handover.
I would welcome a short conversation about the role."""


def canned_answer(system: str, user: str) -> str:
    """The hand-written answer for a prompt, chosen by which part of the copilot is asking."""
    if system == extract.SYSTEM:
        return json.dumps(REQUIREMENTS, indent=2, ensure_ascii=False)
    if system == rag.SYSTEM:
        ids = re.findall(r"^\[([a-z0-9-]+)\]$", user, flags=re.MULTILINE)
        return "\n".join(line for story_id in ids for line in ADVICE[story_id])
    raise ValueError(f"No recorded answer for a prompt with system text {system[:40]!r}")


def build() -> dict:
    """Run the demo flow with a recording ask function, and return the recording."""
    answers: dict[str, str] = {}

    def recorder(user: str, system: str = "", max_tokens: int = 0, model: str = MODEL) -> Reply:
        text = canned_answer(system, user)
        answers[cache_key(model, system, user)] = text
        return Reply(text=text, input_tokens=0, output_tokens=0)

    backend = Backend(
        name="recording",
        live=False,
        ask=Metered(recorder, estimate=True),
        agent_call=ScriptedAgent(JD, AGENT_FINAL),
        embed=standin_embed,
        embed_label=STANDIN_LABEL,
        threshold=STANDIN_THRESHOLD,
    )
    run_demo(JD, CV, STORIES, backend, out=lambda *args, **kwargs: None)
    return {"_note": NOTE, "answers": answers, "agent_final": AGENT_FINAL}


def main() -> None:
    recording = build()
    OUT.write_text(json.dumps(recording, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} with {len(recording['answers'])} recorded answers.")


if __name__ == "__main__":
    main()
