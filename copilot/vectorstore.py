from dataclasses import dataclass

from copilot.embeddings import EmbedFunction, cosine_similarity, embed_texts


@dataclass
class Hit:
    id: str
    title: str
    score: float
    text: str


def story_text(story: dict) -> str:
    """Turn one story into a single block of text to embed."""
    parts = [
        story["title"],
        story["situation"],
        story["task"],
        *story["actions"],
        story["result"],
    ]
    return "\n".join(filter(None, parts))


def build_index(stories: list[dict], embed: EmbedFunction = embed_texts) -> list[dict]:
    """Embed every story, and return one record for each."""
    texts = [story_text(story) for story in stories]
    vectors = embed(texts)
    return [
        {
            "id": story["id"],
            "title": story["title"],
            "text": text,
            "vector": vector,
        }
        for story, text, vector in zip(stories, texts, vectors)
    ]


def search(index: list[dict], query_vector: list[float], k: int = 3) -> list[Hit]:
    """Return the k records whose vectors are closest to the query vector."""
    hits = [
        Hit(    
            id=record["id"],
            title=record["title"],
            score=cosine_similarity(query_vector, record["vector"]),
            text=record["text"],
        )
        for record in index
    ]
    hits.sort(key=lambda hit: hit.score, reverse=True)
    return hits[:k] 


def retrieve(
    query: str,
    index: list[dict],
    k: int = 3,
    embed: EmbedFunction = embed_texts,
) -> list[Hit]:
    """Find the k records most relevant to a text query."""
    query_vector = embed([query])[0]
    return search(index, query_vector, k)