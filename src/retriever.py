import chromadb
from chromadb.utils import embedding_functions
from rank_bm25 import BM25Okapi
from config import CHROMA_DIR, EMBED_MODEL, TOP_K

client = chromadb.PersistentClient(path=CHROMA_DIR)
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=EMBED_MODEL
)
collection = client.get_or_create_collection(
    name="notes",
    embedding_function=embed_fn,
    metadata={"hnsw:space": "cosine"}
)

def retrieve(query: str, topic: str = None, top_k: int = TOP_K):
    where_filter = {"topic": topic} if topic else None

    kwargs = {
        "query_texts": [query],
        "n_results": min(top_k * 2, collection.count() or 1),
        "include": ["documents", "metadatas", "distances"]
    }
    if where_filter:
        kwargs["where"] = where_filter

    results = collection.query(**kwargs)
    docs  = results["documents"][0]
    metas = results["metadatas"][0]
    dists = results["distances"][0]

    if not docs:
        return []

    # Hybrid rerank
    tokenized = [d.lower().split() for d in docs]
    bm25 = BM25Okapi(tokenized)
    bm25_scores = bm25.get_scores(query.lower().split())
    semantic_scores = [1 - d for d in dists]

    combined = [
        (docs[i], metas[i], semantic_scores[i] * 0.6 + bm25_scores[i] * 0.4)
        for i in range(len(docs))
    ]
    combined.sort(key=lambda x: x[2], reverse=True)
    return [(text, meta) for text, meta, _ in combined[:top_k]]