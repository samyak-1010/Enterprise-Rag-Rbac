import argparse
import json
import sys
import io

from .ingest import ingest_all
from .rbac import is_authorized, is_sensitive_query, build_denial_response, load_policies, load_users
from .retrieval import build_index, compute_confidence, hybrid_search, load_index
from .router import route_query
from .answer import generate_answer


def _setup_encoding() -> None:
    """Ensure stdout handles UTF-8 on Windows."""
    if sys.platform == "win32":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main() -> None:
    _setup_encoding()

    parser = argparse.ArgumentParser(description="Enterprise RAG CLI")
    parser.add_argument("--user", required=True, help="User ID (e.g. alice, bob)")
    parser.add_argument("--query", required=True, help="Natural language query")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results to retrieve")
    parser.add_argument("--json", action="store_true", help="Output full JSON response")
    args = parser.parse_args()

    users = load_users()
    policies = load_policies()
    index_bundle = load_index()
    if not index_bundle:
        print("Index not found. Building index...")
        records = ingest_all()
        build_index(records)
        index_bundle = load_index()

    user = users.get(args.user)
    if not user:
        print("[X] Unknown user")
        return

    # Sensitive query check
    if is_sensitive_query(args.query):
        denial = build_denial_response("sensitive_query")
        print(f"[X] {denial['answer']}")
        return

    print(f"[USER] {user['name']} (Role: {user['role']})")
    print(f"[QUERY] {args.query}")
    print("-" * 60)

    # RBAC filtering
    records = index_bundle["records"]
    allowed_ids = {
        idx
        for idx, record in enumerate(records)
        if is_authorized(record.get("metadata", {}), user, policies)
    }

    # Route query
    routed_sources = route_query(args.query)
    allowed_ids = {
        idx
        for idx in allowed_ids
        if records[idx].get("metadata", {}).get("source_type") in routed_sources
    }

    print(f"[ROUTE] Sources: {', '.join(routed_sources)}")
    print(f"[RBAC] Allowed records: {len(allowed_ids)}/{len(records)}")

    # Retrieve and generate
    results = hybrid_search(index_bundle, args.query, allowed_ids, args.top_k)
    response = generate_answer(args.query, results)
    confidence = compute_confidence(results)

    if args.json:
        response["routed_sources"] = routed_sources
        response["confidence"] = confidence
        response["trace"] = [
            {
                "record_id": item["record"].get("record_id"),
                "source_id": item["record"].get("metadata", {}).get("id"),
                "source_type": item["record"].get("metadata", {}).get("source_type"),
                "score": item["score"],
            }
            for item in results
        ]
        print(json.dumps(response, indent=2))
        return

    print()
    print(f"[ANSWER] ({response.get('generation_method', 'extractive')}):")
    print(response["answer"])

    print()
    conf_marker = {"high": "[HIGH]", "medium": "[MED]", "low": "[LOW]", "none": "[NONE]"}.get(
        confidence["label"], "[?]"
    )
    print(
        f"[CONFIDENCE] {conf_marker} Score: {confidence['score']:.2f} ({confidence['label']}) "
        f"| Top gap: {confidence['top_gap']:.4f} | Sources: {confidence['num_sources']}"
    )

    print()
    print("[CITATIONS]")
    for citation in response.get("citations", []):
        print(f"   - {citation['id']} ({citation['source_type']}, {citation.get('department', '')}) -> {citation['path']}")

    print()
    print("[TRACE]")
    for item in results[:5]:
        meta = item["record"].get("metadata", {})
        print(f"   [{item['score']:.4f}] {item['record'].get('record_id')} -- {meta.get('id')} ({meta.get('source_type')})")


if __name__ == "__main__":
    main()
