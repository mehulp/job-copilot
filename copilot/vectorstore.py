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
    # TODO 1: join the title, situation, task, every action, and the result, one per line.
    #   Skip any part that is empty.
    #   Hint 1: make a list of the parts, then "\n".join(filter(None, parts)).
    #   *story["actions"] spreads the actions list into the middle of another list.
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
    # TODO 2: make a text for every story, embed all the texts in ONE call, and return a list
    #   of records. Each record is a dictionary with the keys id, title, text and vector.
    #   Hint 1: embed takes a list and returns a list in the same order. zip(stories, texts, vectors)
    #   walks through all three together.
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
    # TODO 3: score every record against the query with cosine_similarity, sort from the
    #   best score to the worst, and return the first k as Hit objects.
    #   Hint 1: list.sort(key=..., reverse=True) sorts in place, and a slice [:k] takes the first k.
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
    # TODO 4: embed the query, and search with the vector
    #   Hint 1: embed wants a list, so pass [query] and take the first result with [0].
    query_vector = embed([query])[0]
    return search(index, query_vector, k)