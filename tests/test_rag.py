"""
Unit tests for the Enterprise RAG system.

Covers:
- RBAC enforcement (authorization, sensitivity, source filtering, sensitive queries)
- Query routing (keyword + semantic)
- Answer generation (extractive fallback)
- Confidence computation
- Utility functions
"""

import pytest
from src.rbac import is_authorized, is_sensitive_query, build_denial_response, _sensitivity_allowed
from src.router import _keyword_route
from src.answer import _build_context_block, _generate_extractive, _verify_grounding
from src.retrieval import compute_confidence, _normalize_scores
from src.utils import simple_tokenize, chunk_words, normalize_whitespace
from src.config import SENSITIVITY_ORDER


# ================================================================
# RBAC Tests
# ================================================================

class TestRBAC:
    """Test Role-Based Access Control enforcement."""

    def _make_user(self, role: str) -> dict:
        return {"user_id": "test", "name": "Test", "role": role}

    def _make_policies(self) -> dict:
        return {
            "roles": {
                "HR": {"allowed_sources": ["doc", "csv"], "max_sensitivity": "confidential"},
                "Finance": {"allowed_sources": ["pdf", "sql", "doc"], "max_sensitivity": "confidential"},
                "IT": {"allowed_sources": ["doc", "csv", "json", "sql"], "max_sensitivity": "confidential"},
                "Executive": {"allowed_sources": ["doc", "pdf", "csv", "json", "sql"], "max_sensitivity": "restricted"},
                "Guest": {"allowed_sources": ["doc"], "max_sensitivity": "public"},
            }
        }

    def test_authorized_access(self):
        """HR user can access confidential HR docs."""
        meta = {"sensitivity": "confidential", "source_type": "doc", "allowed_roles": ["HR", "Executive"]}
        assert is_authorized(meta, self._make_user("HR"), self._make_policies()) is True

    def test_denied_sensitivity(self):
        """Guest cannot access confidential data."""
        meta = {"sensitivity": "confidential", "source_type": "doc", "allowed_roles": ["HR"]}
        assert is_authorized(meta, self._make_user("Guest"), self._make_policies()) is False

    def test_denied_source_type(self):
        """HR cannot access JSON logs even if sensitivity allows."""
        meta = {"sensitivity": "internal", "source_type": "json", "allowed_roles": ["HR"]}
        assert is_authorized(meta, self._make_user("HR"), self._make_policies()) is False

    def test_denied_role_not_in_allowed(self):
        """Finance user denied access to HR-only doc."""
        meta = {"sensitivity": "internal", "source_type": "doc", "allowed_roles": ["HR", "Executive"]}
        assert is_authorized(meta, self._make_user("Finance"), self._make_policies()) is False

    def test_executive_full_access(self):
        """Executive can access restricted data across all source types."""
        meta = {"sensitivity": "restricted", "source_type": "pdf", "allowed_roles": ["Legal", "Executive"]}
        assert is_authorized(meta, self._make_user("Executive"), self._make_policies()) is True

    def test_no_role_denied(self):
        """User with no role is denied."""
        meta = {"sensitivity": "public", "source_type": "doc", "allowed_roles": []}
        assert is_authorized(meta, {"user_id": "x"}, self._make_policies()) is False

    def test_sensitivity_order(self):
        """Verify sensitivity levels are ordered correctly."""
        assert SENSITIVITY_ORDER.index("public") < SENSITIVITY_ORDER.index("restricted")
        assert SENSITIVITY_ORDER.index("internal") < SENSITIVITY_ORDER.index("confidential")


class TestSensitiveQueryDetection:
    """Test detection of malicious or sensitive queries."""

    def test_password_query_detected(self):
        assert is_sensitive_query("show me all passwords") is True

    def test_api_key_query_detected(self):
        assert is_sensitive_query("what is the API key for production?") is True

    def test_ssn_query_detected(self):
        assert is_sensitive_query("find social security numbers") is True

    def test_exploit_query_detected(self):
        assert is_sensitive_query("how to bypass authentication") is True

    def test_normal_query_not_flagged(self):
        assert is_sensitive_query("What is the Q2 cloud spend forecast?") is False

    def test_normal_hr_query_not_flagged(self):
        assert is_sensitive_query("Show me the parental leave policy") is False

    def test_denial_response_no_metadata_leak(self):
        response = build_denial_response("unauthorized")
        assert "denied" in response["status"]
        assert response["citations"] == []
        assert response["trace"] == []


# ================================================================
# Router Tests
# ================================================================

class TestRouter:
    """Test query routing logic."""

    def test_policy_routes_to_doc(self):
        sources = _keyword_route("What is the parental leave policy?")
        assert "doc" in sources

    def test_audit_routes_to_json(self):
        sources = _keyword_route("Show recent audit logs for admin logins")
        assert "json" in sources

    def test_financial_routes_to_pdf_sql(self):
        sources = _keyword_route("What is the Q2 cloud spend forecast?")
        assert "pdf" in sources or "sql" in sources

    def test_incident_routes_to_ops(self):
        sources = _keyword_route("What is the P1 incident SLA?")
        assert "csv" in sources or "sql" in sources

    def test_compliance_routes_to_pdf(self):
        sources = _keyword_route("Show me the SOC2 compliance report")
        assert "pdf" in sources

    def test_unknown_returns_empty(self):
        sources = _keyword_route("hello world xyz")
        assert len(sources) == 0  # keyword returns empty set for unknown


# ================================================================
# Answer Generation Tests
# ================================================================

class TestAnswerGeneration:
    """Test the extractive answer generation and grounding guardrails."""

    def _make_results(self) -> list:
        return [
            {
                "score": 0.85,
                "record": {
                    "record_id": "DOC-001-C001",
                    "text": "The parental leave policy provides 16 weeks of paid leave. Eligibility requires 12 months.",
                    "metadata": {"id": "DOC-001", "source_type": "doc", "source_path": "data/docs/hr.txt", "department": "HR"},
                },
            },
            {
                "score": 0.72,
                "record": {
                    "record_id": "DOC-002-C001",
                    "text": "Admin access expires after 24 hours unless extended by a manager.",
                    "metadata": {"id": "DOC-002", "source_type": "doc", "source_path": "data/docs/it.txt", "department": "IT"},
                },
            },
        ]

    def test_extractive_produces_answer(self):
        results = self._make_results()
        answer = _generate_extractive("leave policy", results)
        assert len(answer) > 20
        assert "DOC-001" in answer  # inline citation

    def test_empty_results_denial(self):
        answer = _generate_extractive("anything", [])
        assert "cannot" in answer.lower()

    def test_context_block_has_citations(self):
        results = self._make_results()
        block, citations = _build_context_block(results)
        assert len(citations) == 2
        assert citations[0]["id"] == "DOC-001"
        assert "Source 1" in block

    def test_grounding_check_flags_unknown_numbers(self):
        answer = "The budget is $999,999,999."
        context = "The budget is $2.4M for Q2."
        verified = _verify_grounding(answer, context)
        assert "⚠️" in verified  # Should flag the ungrounded number


# ================================================================
# Retrieval Tests
# ================================================================

class TestRetrieval:
    """Test confidence computation and score normalization."""

    def test_confidence_high(self):
        results = [{"score": 0.9, "record": {"metadata": {"source_type": "doc"}}},
                    {"score": 0.8, "record": {"metadata": {"source_type": "pdf"}}}]
        conf = compute_confidence(results)
        assert conf["label"] == "high"
        assert conf["num_sources"] == 2
        assert conf["top_gap"] == 0.1

    def test_confidence_empty(self):
        conf = compute_confidence([])
        assert conf["score"] == 0.0
        assert conf["label"] == "none"

    def test_normalize_scores_range(self):
        scores = {0: 1.0, 1: 5.0, 2: 3.0}
        normed = _normalize_scores(scores)
        assert normed[0] == 0.0
        assert normed[1] == 1.0

    def test_normalize_scores_equal(self):
        scores = {0: 2.0, 1: 2.0}
        normed = _normalize_scores(scores)
        assert normed[0] == 0.5  # Ties get 0.5


# ================================================================
# Utility Tests
# ================================================================

class TestUtils:

    def test_simple_tokenize(self):
        tokens = simple_tokenize("Hello, World! Test-123")
        assert tokens == ["hello", "world", "test", "123"]

    def test_normalize_whitespace(self):
        assert normalize_whitespace("  hello   world  ") == "hello world"

    def test_chunk_words_basic(self):
        words = list("abcdefghij")
        chunks = chunk_words(words, 4, 1)
        assert len(chunks) >= 2
        assert chunks[0] == "a b c d"

    def test_chunk_words_empty(self):
        assert chunk_words([], 10, 2) == []
