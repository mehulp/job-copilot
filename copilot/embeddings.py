import math
from dataclasses import dataclass
from typing import Callable, Optional

EmbedFunction = Callable[[list[str]], list[list[float]]]

MODEL_NAME = "BAAI/bge-small-en-v1.5"
_model = None

def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn each text into a list of numbers that captures its meaning."""
    global _model
    from fastembed import TextEmbedding

    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)

    return [embedding.tolist() for embedding in _model.embed(texts)]

def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Return how similar two vectors are, from -1 to 1."""
    dot_product = sum(x * y for x, y in zip(a, b))
    length_a = math.sqrt(sum(x ** 2 for x in a))
    length_b = math.sqrt(sum(y ** 2 for y in b))
    if length_a == 0 or length_b == 0:
        return 0.0
    return dot_product / (length_a * length_b)

@dataclass
class Match:
    requirement: str
    evidence: str
    score: float

def best_matches(
    requirements: list[str],
    evidence: list[str],
    embed: EmbedFunction = embed_texts,
) -> list[Match]:
    """For each requirement, find the evidence line that is most similar."""
    requirement_vectors = embed(requirements)
    evidence_vectors = embed(evidence)
    matches = []
    for req_vector, req_text in zip(requirement_vectors, requirements):
        best_score, best_evidence = max(
            (cosine_similarity(req_vector, ev_vector), ev_text)
            for ev_vector, ev_text in zip(evidence_vectors, evidence)
        )
        matches.append(Match(requirement=req_text, evidence=best_evidence, score=best_score))
    return matches

def coverage(matches: list[Match], threshold: float = 0.6) -> float:
    """Return the fraction of requirements that have a match above the threshold."""
    if not matches:
        return 0.0
    count_above_threshold = sum(1 for m in matches if m.score >= threshold)
    return count_above_threshold / len(matches)