from copilot.llm import Reply, ask

SYSTEM = "You help an engineering manager read job descriptions carefully and honestly."

PROMPT = """Summarise the job description below in exactly five short lines:
1. The role and level
2. What the person will lead
3. The three most important requirements
4. Anything unusual or demanding
5. A one-line verdict on how senior the role really is

Job description:
<<JD>>
"""


def summarise_jd(jd_text: str) -> Reply:
    """Ask the model for a five-line summary of a job description."""
    return ask(PROMPT.replace("<<JD>>", jd_text), system=SYSTEM, max_tokens=1500)