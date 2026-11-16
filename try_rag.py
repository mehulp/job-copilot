from copilot.llm import Reply
from copilot.rag import build_prompt, suggest
from copilot.vectorstore import build_index, retrieve, story_text

STORIES = [
    {
        "id": "release",
        "title": "Predictable releases",
        "situation": "Releases were late.",
        "task": "Make handover on time.",
        "actions": ["Gave teams ownership", "Built a dashboard"],
        "result": "90% on time.",
    },
    {
        "id": "onboarding",
        "title": "Faster onboarding",
        "situation": "New services took weeks to onboard.",
        "task": "Cut the effort.",
        "actions": ["Made onboarding configuration driven"],
        "result": "From 3 weeks to 1.",
    },
    {
        "id": "people",
        "title": "Growing a senior engineer",
        "situation": "A strong engineer needed to lead.",
        "task": "Prepare for Principal.",
        "actions": ["Coached on saying no"],
        "result": "Promoted.",
    },
]

WORDS = ["release", "late", "dashboard", "onboard", "weeks", "configuration", "coach", "promoted", "engineer"]


def fake_embed(texts):
    return [[float(text.lower().count(word)) for word in WORDS] for text in texts]


print("first line of a story:", story_text(STORIES[0]).splitlines()[0])
index = build_index(STORIES, embed=fake_embed)
print("records:", len(index), "| vector length:", len(index[0]["vector"]))

print("--- search: late releases and a dashboard")
for hit in retrieve("our releases are late and need a dashboard", index, k=2, embed=fake_embed):
    print(f"{hit.score:.2f}  {hit.id}")

print("--- search: coaching a promoted engineer")
for hit in retrieve("coach an engineer", index, k=1, embed=fake_embed):
    print(f"{hit.score:.2f}  {hit.id}")

print("--- prompt")
hits = retrieve("release dashboard", index, k=1, embed=fake_embed)
print(build_prompt(["Improve release predictability"], hits)[:150])

print("--- suggest, with a fake model")


def fake_ask(prompt, system="", max_tokens=0):
    return Reply(text="[release] fits best.", input_tokens=len(prompt.split()), output_tokens=4)


reply = suggest(["Improve release predictability"], hits, ask_fn=fake_ask)
print(reply.text, "|", reply.output_tokens, "output tokens")