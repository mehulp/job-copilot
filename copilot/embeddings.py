import math
from dataclasses import dataclass
from typing import Callable, Optional

EmbedFunction = Callable[[list[str]], list[list[float]]]

MODEL_NAME = "BAAI/bge-small-en-v1.5"
_model = None

def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn each text into a list of numbers that captures its meaning."""
    # TODO 1: import TextEmbedding from fastembed, inside this function
    #   Hint 1: from fastembed import TextEmbedding. Importing here means the library is
    #   loaded only when it is really needed, so the check script starts fast.
    # TODO 2: load the model only once, and keep it in the module variable _model
    #   Hint 1: declare global _model, then: if _model is None, create TextEmbedding(model_name=MODEL_NAME).
    # TODO 3: embed the texts and return a plain list of lists of floats
    #   Hint 1: _model.embed(texts) gives one array of numbers for each text.
    #   An array has a .tolist() method.
    global _model
    from fastembed import TextEmbedding

    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)

    return [embedding.tolist() for embedding in _model.embed(texts)]

def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Return how similar two vectors are, from -1 to 1."""
    # TODO 4: work out the dot product of a and b
    #   Hint 1: multiply matching numbers and add them up. zip(a, b) pairs them up.
    # TODO 5: work out the length of each vector
    #   Hint 1: the square root of the sum of the squares. math.sqrt does the root.
    # TODO 6: if either length is 0, return 0.0. Otherwise return the dot product
    #   divided by the two lengths multiplied together.
    #   Hint 1: you need this guard so you never divide by zero.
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
    # TODO 7: embed the requirements and the evidence, with two calls to embed
    #   Hint 1: embed takes a list of texts and returns a list of vectors, in the same order.
    # TODO 8: for each requirement, compare its vector with every evidence vector,
    #   and find the best one
    #   Hint 1: build a list of (score, line) pairs, then max(...) of a list of pairs
    #   compares the first item, the score, first.
    # TODO 9: return a list with one Match for each requirement
    #   Hint 1: Match(requirement=..., evidence=..., score=...)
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
    # TODO 10: count how many matches have score >= threshold, and divide by the total number
    #   Hint 1: sum(1 for m in matches if m.score >= threshold) counts them.
    if not matches:
        return 0.0
    count_above_threshold = sum(1 for m in matches if m.score >= threshold)
    return count_above_threshold / len(matches)