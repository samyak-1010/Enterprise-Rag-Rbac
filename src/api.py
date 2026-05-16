from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .ingest import ingest_all
from .rbac import is_authorized, is_sensitive_query, build_denial_response, load_policies, load_users
from .retrieval import build_index, compute_confidence, hybrid_search, load_index
from .router import route_query
from .answer import generate_answer

# Module-level state
_state: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load index and user data on startup."""
    _state["users"] = load_users()
    _state["policies"] = load_policies()
    _state["index_bundle"] = load_index()
    if not _state["index_bundle"]:
        records = ingest_all()
        build_index(records)
        _state["index_bundle"] = load_index()
    print(f"Loaded {len(_state['users'])} users, {len(_state['index_bundle'].get('records', []))} records")
    yield
    _state.clear()


app = FastAPI(title="Enterprise RAG", lifespan=lifespan)


class QueryRequest(BaseModel):
    user_id: str
    query: str
    top_k: int = 5


@app.post("/query")
def query_rag(request: QueryRequest) -> dict:
    users = _state["users"]
    policies = _state["policies"]
    index_bundle = _state["index_bundle"]

    # Authenticate user
    user = users.get(request.user_id)
    if not user:
        return build_denial_response("unknown_user")

    # Check for sensitive/malicious queries
    if is_sensitive_query(request.query):
        return build_denial_response("sensitive_query")

    # Get all records and filter by RBAC
    records = index_bundle["records"]
    allowed_ids = {
        idx
        for idx, record in enumerate(records)
        if is_authorized(record.get("metadata", {}), user, policies)
    }

    # Route query to relevant source types
    routed_sources = route_query(request.query)
    if routed_sources:
        allowed_ids = {
            idx
            for idx in allowed_ids
            if records[idx].get("metadata", {}).get("source_type") in routed_sources
        }

    # Hybrid search over RBAC-filtered records
    results = hybrid_search(index_bundle, request.query, allowed_ids, request.top_k)

    # Generate answer
    response = generate_answer(request.query, results)

    # Add explainability fields
    response["user"] = {"user_id": user["user_id"], "role": user["role"]}
    response["routed_sources"] = routed_sources
    response["confidence"] = compute_confidence(results)
    response["trace"] = [
        {
            "record_id": item["record"].get("record_id"),
            "source_id": item["record"].get("metadata", {}).get("id"),
            "source_type": item["record"].get("metadata", {}).get("source_type"),
            "department": item["record"].get("metadata", {}).get("department"),
            "path": item["record"].get("metadata", {}).get("source_path"),
            "score": item["score"],
        }
        for item in results
    ]

    return response


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "users_loaded": len(_state.get("users", {})),
        "records_indexed": len(_state.get("index_bundle", {}).get("records", [])),
    }
