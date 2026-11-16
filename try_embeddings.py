from copilot.embeddings import best_matches, coverage, cosine_similarity

print("same direction:", round(cosine_similarity([1, 2], [2, 4]), 3))
print("at right angles:", round(cosine_similarity([1, 0], [0, 1]), 3))
print("opposite:", round(cosine_similarity([1, 0], [-1, 0]), 3))
print("zero vector:", cosine_similarity([0, 0], [1, 1]))

VECTORS = {
    "lead engineering teams": [1.0, 0.0, 0.0],
    "manage a group of engineers": [0.9, 0.1, 0.0],
    "run kubernetes clusters": [0.0, 1.0, 0.0],
    "improved release handover": [0.0, 0.05, 0.95],
}


def fake_embed(texts):
    return [VECTORS[text] for text in texts]


requirements = ["lead engineering teams", "run kubernetes clusters"]
evidence = ["manage a group of engineers", "improved release handover"]
matches = best_matches(requirements, evidence, embed=fake_embed)
for match in matches:
    print(f"{match.score:.2f}  {match.requirement}  ->  {match.evidence}")
print("coverage:", coverage(matches, threshold=0.6))
print("coverage of nothing:", coverage([]))