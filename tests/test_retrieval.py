"""Embeddings, the story index, RAG prompts and model comparison (was try_embeddings, try_rag, try_compare)."""
import pytest

from copilot.compare import compare_models, format_results
from copilot.embeddings import best_matches, coverage, cosine_similarity
from copilot.llm import Reply
from copilot.rag import SYSTEM, build_prompt, suggest
from copilot.vectorstore import build_index, retrieve, search, story_text

# --- cosine similarity and matching

def test_cosine_similarity_cases():
    assert cosine_similarity([1, 2], [2, 4]) == pytest.approx(1.0)
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)
    assert cosine_similarity([0, 0], [1, 1]) == 0.0


def test_cosine_similarity_matches_the_worked_example():
    # The example used when explaining the score: [0.9, 0.1] against [0.8, 0.2] and [0.2, 0.8].
    assert cosine_similarity([0.9, 0.1], [0.8, 0.2]) == pytest.approx(0.991, abs=0.001)
    assert cosine_similarity([0.9, 0.1], [0.2, 0.8]) == pytest.approx(0.348, abs=0.001)


VECTORS = {
    "lead engineering teams": [1.0, 0.0, 0.0],
    "manage a group of engineers": [0.9, 0.1, 0.0],
    "run kubernetes clusters": [0.0, 1.0, 0.0],
    "improved release handover": [0.0, 0.05, 0.95],
}


def fake_embed(texts):
    return [VECTORS[text] for text in texts]


def test_best_matches_picks_the_closest_evidence_for_each_requirement():
    requirements = ["lead engineering teams", "run kubernetes clusters"]
    evidence = ["manage a group of engineers", "improved release handover"]
    matches = best_matches(requirements, evidence, embed=fake_embed)
    assert matches[0].evidence == "manage a group of engineers"
    assert matches[0].score > 0.9
    # Nothing matches kubernetes. The "best" of two poor candidates is still returned, with a low score.
    assert matches[1].evidence == "manage a group of engineers"
    assert matches[1].score == pytest.approx(0.11, abs=0.01)


def test_coverage_counts_scores_at_or_above_the_threshold():
    requirements = ["lead engineering teams", "run kubernetes clusters"]
    evidence = ["manage a group of engineers", "improved release handover"]
    matches = best_matches(requirements, evidence, embed=fake_embed)
    assert coverage(matches, threshold=0.6) == 0.5
    assert coverage(matches, threshold=0.0) == 1.0
    assert coverage([]) == 0.0

# --- the story index and RAG

STORIES = [
    {"id": "release", "title": "Predictable releases", "situation": "Releases were late.",
     "task": "Make handover on time.", "actions": ["Gave teams ownership", "Built a dashboard"],
     "result": "90% on time."},
    {"id": "onboarding", "title": "Faster onboarding", "situation": "New services took weeks to onboard.",
     "task": "Cut the effort.", "actions": ["Made onboarding configuration driven"], "result": "From 3 weeks to 1."},
    {"id": "people", "title": "Growing a senior engineer", "situation": "A strong engineer needed to lead.",
     "task": "Prepare for Principal.", "actions": ["Coached on saying no"], "result": "Promoted."},
]


def test_story_text_joins_the_parts_and_skips_empty_ones():
    text = story_text({**STORIES[0], "task": ""})
    assert text.splitlines()[0] == "Predictable releases"
    assert "Make handover on time." not in text
    assert "Built a dashboard" in text


def test_index_has_one_record_per_story(word_embed):
    index = build_index(STORIES, embed=word_embed)
    assert [r["id"] for r in index] == ["release", "onboarding", "people"]
    assert all(len(r["vector"]) == 9 for r in index)


def test_retrieve_ranks_the_closest_story_first(word_embed):
    index = build_index(STORIES, embed=word_embed)
    hits = retrieve("our releases are late and need a dashboard", index, k=2, embed=word_embed)
    assert [h.id for h in hits][0] == "release" and len(hits) == 2
    assert retrieve("coach an engineer", index, k=1, embed=word_embed)[0].id == "people"


def test_search_returns_at_most_k_hits_best_first():
    index = [{"id": "a", "title": "A", "text": "", "vector": [1.0, 0.0]},
             {"id": "b", "title": "B", "text": "", "vector": [0.6, 0.8]}]
    hits = search(index, [1.0, 0.0], k=5)
    assert [h.id for h in hits] == ["a", "b"] and hits[0].score >= hits[1].score


def test_build_prompt_lists_requirements_and_ids_the_stories(word_embed):
    index = build_index(STORIES, embed=word_embed)
    hits = retrieve("release dashboard", index, k=1, embed=word_embed)
    prompt = build_prompt(["Improve release predictability"], hits)
    assert "- Improve release predictability" in prompt
    assert "[release]" in prompt


def test_suggest_sends_the_system_prompt_and_returns_the_reply():
    seen = {}

    def fake_ask(prompt, system="", max_tokens=0):
        seen.update(system=system, max_tokens=max_tokens)
        return Reply(text="[release] fits best.", input_tokens=len(prompt.split()), output_tokens=4)

    reply = suggest(["Improve release predictability"], [], ask_fn=fake_ask)
    assert reply.text == "[release] fits best."
    assert seen["system"] == SYSTEM and seen["max_tokens"] > 0

# --- comparing models

def test_compare_models_keeps_order_and_records_tokens_and_time():
    def fake_ask(prompt, system="", max_tokens=0, model=""):
        sizes = {"small-model": (100, 20), "big-model": (100, 60)}
        tokens_in, tokens_out = sizes[model]
        return Reply(text=f"answer from {model}", input_tokens=tokens_in, output_tokens=tokens_out)

    results = compare_models("Summarise this.", ["small-model", "big-model"], ask_fn=fake_ask)
    assert [r.model for r in results] == ["small-model", "big-model"]
    assert [r.output_tokens for r in results] == [20, 60]
    assert all(r.seconds >= 0 for r in results)

    table = format_results(results).splitlines()
    assert table[0].split() == ["model", "in", "out", "seconds"]
    assert table[-1] == "answer from big-model"
