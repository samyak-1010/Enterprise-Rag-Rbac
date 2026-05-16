from typing import Any, List

import numpy as np
from sentence_transformers import SentenceTransformer

from .config import EMBEDDING_MODEL

# ----------------------------------------------------------------
# Intent definitions with representative phrases for embedding matching
# ----------------------------------------------------------------

_INTENT_DEFINITIONS: dict[str, dict[str, Any]] = {
    "policy_document": {
        "sources": ["doc"],
        "phrases": [
            "company policy",
            "employee handbook",
            "leave policy",
            "remote work guidelines",
            "HR policy document",
            "expense reimbursement rules",
            "security standards",
            "runbook procedures",
        ],
    },
    "audit_logs": {
        "sources": ["json"],
        "phrases": [
            "audit trail",
            "login history",
            "authentication logs",
            "security alerts",
            "access logs",
            "data export events",
            "privilege escalation attempts",
        ],
    },
    "financial_report": {
        "sources": ["pdf", "sql"],
        "phrases": [
            "financial forecast",
            "budget report",
            "cloud spend",
            "vendor analysis",
            "procurement spend",
            "quarterly budget",
            "bonus compensation",
            "salary data",
        ],
    },
    "compliance": {
        "sources": ["pdf"],
        "phrases": [
            "SOC2 compliance",
            "GDPR assessment",
            "regulatory compliance",
            "audit findings",
            "risk assessment report",
            "data retention requirements",
        ],
    },
    "operations": {
        "sources": ["csv", "sql", "doc", "pdf"],
        "phrases": [
            "incident SLA",
            "uptime metrics",
            "outage report",
            "P1 P2 incident",
            "disaster recovery",
            "capacity planning",
            "infrastructure report",
            "service reliability",
        ],
    },
    "asset_management": {
        "sources": ["csv"],
        "phrases": [
            "asset inventory",
            "hardware tracking",
            "laptop assignment",
            "server status",
            "headcount data",
            "department size",
        ],
    },
}

# Module-level cache for the intent model
_intent_model: SentenceTransformer | None = None
_intent_embeddings: np.ndarray | None = None
_intent_labels: list[str] = []


def _get_intent_model() -> tuple[SentenceTransformer, np.ndarray, list[str]]:
    """Lazy-load and cache the intent embedding model and precomputed intent vectors."""
    global _intent_model, _intent_embeddings, _intent_labels
    if _intent_model is not None:
        return _intent_model, _intent_embeddings, _intent_labels

    _intent_model = SentenceTransformer(EMBEDDING_MODEL)
    all_phrases = []
    labels = []
    for intent_name, definition in _INTENT_DEFINITIONS.items():
        for phrase in definition["phrases"]:
            all_phrases.append(phrase)
            labels.append(intent_name)

    embeddings = _intent_model.encode(all_phrases, normalize_embeddings=True)
    _intent_embeddings = np.asarray(embeddings, dtype="float32")
    _intent_labels = labels
    return _intent_model, _intent_embeddings, _intent_labels


def _keyword_route(query: str) -> set[str]:
    """Fallback keyword-based routing."""
    text = query.lower()
    sources = set()

    if any(word in text for word in ["policy", "handbook", "leave", "runbook", "guidelines", "standards"]):
        sources.add("doc")
    if any(word in text for word in ["audit", "log", "login", "auth", "trail", "alert"]):
        sources.add("json")
    if any(word in text for word in ["forecast", "budget", "spend", "finance", "invoice", "vendor", "bonus", "salary"]):
        sources.update(["pdf", "sql"])
    if any(word in text for word in ["compliance", "soc2", "gdpr", "risk", "report", "retention"]):
        sources.add("pdf")
    if any(word in text for word in ["incident", "sla", "uptime", "outage", "p1", "p2", "disaster", "recovery", "capacity"]):
        sources.update(["csv", "sql", "doc", "pdf"])
    if any(word in text for word in ["asset", "inventory", "laptop", "server", "headcount"]):
        sources.add("csv")

    return sources


def route_query(query: str, top_n_intents: int = 2, threshold: float = 0.35) -> List[str]:
    """
    Route query to relevant data sources using embedding-based intent matching
    with keyword fallback.
    """
    # Embedding-based intent matching
    try:
        model, intent_embs, labels = _get_intent_model()
        query_emb = model.encode([query], normalize_embeddings=True)
        query_emb = np.asarray(query_emb, dtype="float32")

        # Cosine similarity (embeddings are normalized, so dot product = cosine sim)
        similarities = (intent_embs @ query_emb.T).flatten()

        # Get top scoring intents above threshold
        top_indices = np.argsort(similarities)[::-1]
        matched_intents = set()
        sources = set()

        for idx in top_indices[:top_n_intents * 3]:  # check more candidates
            if similarities[idx] >= threshold:
                intent_name = labels[idx]
                if intent_name not in matched_intents:
                    matched_intents.add(intent_name)
                    sources.update(_INTENT_DEFINITIONS[intent_name]["sources"])
                    if len(matched_intents) >= top_n_intents:
                        break

        if sources:
            # Merge with keyword results for robustness
            keyword_sources = _keyword_route(query)
            sources.update(keyword_sources)
            return list(sources)
    except Exception:
        pass  # Fall through to keyword-only routing

    # Keyword fallback
    keyword_sources = _keyword_route(query)
    if keyword_sources:
        return list(keyword_sources)

    # If nothing matched, search all sources
    return ["doc", "pdf", "csv", "json", "sql"]
