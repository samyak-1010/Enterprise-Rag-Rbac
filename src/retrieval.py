import json
import pickle
from typing import Any

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

from .config import INDEX_DIR, EMBEDDING_MODEL, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM
from .utils import simple_tokenize


def _index_paths() -> dict[str, Any]:
    return {
        "records": INDEX_DIR / "records.jsonl",
        "bm25": INDEX_DIR / "bm25.pkl",
        "faiss": INDEX_DIR / "vectors.faiss",
    }


def build_index(records: list[dict[str, Any]]) -> None:
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    paths = _index_paths()

    texts = [record["text"] for record in records]
    tokenized = [simple_tokenize(text) for text in texts]
    bm25 = BM25Okapi(tokenized)

    model = SentenceTransformer(EMBEDDING_MODEL)
    embeddings = model.encode(texts, normalize_embeddings=True)
    embeddings = np.asarray(embeddings, dtype="float32")

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    with paths["records"].open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record) + "\n")

    with paths["bm25"].open("wb") as f:
        pickle.dump(bm25, f)

    faiss.write_index(index, str(paths["faiss"]))
    print(f"Index built: {len(records)} records, {embeddings.shape[1]}-dim embeddings")


def load_index() -> dict[str, Any]:
    paths = _index_paths()
    if not paths["records"].exists():
        return {}

    records = []
    with paths["records"].open("r", encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))

    with paths["bm25"].open("rb") as f:
        bm25 = pickle.load(f)

    index = faiss.read_index(str(paths["faiss"]))
    model = SentenceTransformer(EMBEDDING_MODEL)

    return {"records": records, "bm25": bm25, "index": index, "model": model}


def _normalize_scores(scores: dict[int, float]) -> dict[int, float]:
    if not scores:
        return {}
    values = np.array(list(scores.values()), dtype="float32")
    min_v = float(values.min())
    max_v = float(values.max())
    if max_v - min_v < 1e-6:
        return {idx: 0.5 for idx in scores}
    return {idx: (score - min_v) / (max_v - min_v) for idx, score in scores.items()}


def hybrid_search(
    index_bundle: dict[str, Any],
    query: str,
    allowed_ids: set[int],
    top_k: int,
) -> list[dict[str, Any]]:
    """Hybrid search combining BM25 (sparse) and FAISS (dense) with RBAC-filtered IDs."""
    if not allowed_ids:
        return []

    records = index_bundle["records"]
    bm25 = index_bundle["bm25"]
    faiss_index = index_bundle["index"]
    model = index_bundle["model"]

    # BM25 sparse scoring
    bm25_scores = bm25.get_scores(simple_tokenize(query))
    bm25_filtered = {
        i: float(score) for i, score in enumerate(bm25_scores) if i in allowed_ids
    }

    # FAISS dense scoring
    query_vec = model.encode([query], normalize_embeddings=True)
    query_vec = np.asarray(query_vec, dtype="float32")
    faiss_k = min(len(records), max(top_k * 5, 50))
    scores, indices = faiss_index.search(query_vec, faiss_k)

    dense_filtered = {}
    for score, idx in zip(scores[0], indices[0]):
        if int(idx) in allowed_ids:
            dense_filtered[int(idx)] = float(score)

    # Normalize and combine with weighted fusion
    bm25_norm = _normalize_scores(bm25_filtered)
    dense_norm = _normalize_scores(dense_filtered)

    combined = {}
    for idx in allowed_ids:
        combined[idx] = 0.6 * dense_norm.get(idx, 0.0) + 0.4 * bm25_norm.get(idx, 0.0)

    ranked = sorted(combined.items(), key=lambda item: item[1], reverse=True)[:top_k]

    results = []
    for idx, score in ranked:
        record = records[idx]
        results.append({"score": round(score, 4), "record": record})
    return results


def compute_confidence(results: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Compute a meaningful confidence metric with:
    - numeric score (0-1)
    - label (high/medium/low)
    - top-1 vs top-2 gap (signal strength)
    - number of sources contributing
    """
    if not results:
        return {"score": 0.0, "label": "none", "top_gap": 0.0, "num_sources": 0}

    scores = [item["score"] for item in results]
    avg_score = float(sum(scores) / len(scores))

    # Score gap: how much better is top-1 vs top-2?
    top_gap = 0.0
    if len(scores) >= 2:
        top_gap = round(scores[0] - scores[1], 4)

    # Count unique source types contributing
    source_types = set()
    for item in results:
        st = item["record"].get("metadata", {}).get("source_type")
        if st:
            source_types.add(st)

    # Label based on thresholds
    if avg_score >= CONFIDENCE_HIGH:
        label = "high"
    elif avg_score >= CONFIDENCE_MEDIUM:
        label = "medium"
    else:
        label = "low"

    return {
        "score": round(avg_score, 4),
        "label": label,
        "top_gap": top_gap,
        "num_sources": len(source_types),
    }
