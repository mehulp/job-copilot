from copilot.llm import Reply, ask
from copilot.vectorstore import Hit

SYSTEM = (
    "You help an engineering manager prepare for an interview. "
    "Use only the stories you are given. Never invent facts."
)


def build_prompt(requirements: list[str], hits: list[Hit]) -> str:
    """Put the requirements and the retrieved stories into one prompt."""
    requirement_lines = "\n".join(f"- {requirement}" for requirement in requirements)
    story_blocks = "\n\n".join(f"[{hit.id}]\n{hit.text}" for hit in hits)
    return (
         "A job asks for these requirements:\n"
        f"{requirement_lines}\n\n"
        "Here are my stories:\n\n"
        f"{story_blocks}\n\n"
        "For each story, in two short lines and at most 40 words in total, say which "
        "requirement it answers best and what to emphasise. "
        "Refer to each story by its id in square brackets. "
        "If a story does not fit any requirement, say so."
    )

def suggest(requirements: list[str], hits: list[Hit], ask_fn=ask) -> Reply:
    """Ask the model how to use the retrieved stories."""
    return ask_fn(build_prompt(requirements, hits), system=SYSTEM, max_tokens=2500)
    
