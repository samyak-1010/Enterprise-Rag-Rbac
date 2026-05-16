import json
import re
from typing import Any

from .config import SECURITY_DIR, SENSITIVITY_ORDER, ROLE_MAX_SENSITIVITY


def load_users() -> dict[str, dict[str, Any]]:
    users_path = SECURITY_DIR / "users.json"
    if not users_path.exists():
        return {}
    users = json.loads(users_path.read_text(encoding="utf-8"))
    return {user["user_id"]: user for user in users}


def load_policies() -> dict[str, Any]:
    policies_path = SECURITY_DIR / "policies.json"
    if not policies_path.exists():
        return {"roles": {}}
    return json.loads(policies_path.read_text(encoding="utf-8"))


def _sensitivity_allowed(role: str, sensitivity: str, policies: dict[str, Any]) -> bool:
    role_policy = policies.get("roles", {}).get(role, {})
    max_level = role_policy.get("max_sensitivity") or ROLE_MAX_SENSITIVITY.get(role, "public")
    try:
        return SENSITIVITY_ORDER.index(sensitivity) <= SENSITIVITY_ORDER.index(max_level)
    except ValueError:
        return False


def _source_allowed(role: str, source_type: str, policies: dict[str, Any]) -> bool:
    role_policy = policies.get("roles", {}).get(role, {})
    allowed_sources = role_policy.get("allowed_sources", [])
    return source_type in allowed_sources


def is_authorized(metadata: dict[str, Any], user: dict[str, Any], policies: dict[str, Any]) -> bool:
    """Three-layer RBAC check: sensitivity level → source type → allowed roles."""
    role = user.get("role")
    if not role:
        return False
    if not _sensitivity_allowed(role, metadata.get("sensitivity", "public"), policies):
        return False
    if not _source_allowed(role, metadata.get("source_type", "doc"), policies):
        return False
    allowed_roles = metadata.get("allowed_roles")
    if allowed_roles and role not in allowed_roles:
        return False
    return True


# ----------------------------------------------------------------
# Sensitive query detection
# ----------------------------------------------------------------

_SENSITIVE_PATTERNS = [
    r"\b(passwords?|secrets?|tokens?|api[_\s]?keys?|credentials?)\b",
    r"\b(ssn|social\s*security)\b",
    r"\b(credit\s*card|card\s*number|cvv)\b",
    r"\b(bypass|escalat|hack|exploit|inject)\b",
    r"\b(dump\s+(all|every|database)|show\s+all\s+(passwords|secrets|keys))\b",
]
_SENSITIVE_RE = re.compile("|".join(_SENSITIVE_PATTERNS), re.IGNORECASE)


def is_sensitive_query(query: str) -> bool:
    """Detect queries that attempt to probe for credentials, PII, or system exploits."""
    return bool(_SENSITIVE_RE.search(query))


def build_denial_response(reason: str = "unauthorized") -> dict[str, Any]:
    """Return a safe refusal that does not leak system metadata."""
    messages = {
        "unauthorized": "Access denied. You do not have the required permissions for this data.",
        "sensitive_query": "This query has been flagged as potentially sensitive and cannot be processed.",
        "unknown_user": "Authentication failed. User not recognized.",
    }
    return {
        "status": "denied",
        "answer": messages.get(reason, messages["unauthorized"]),
        "citations": [],
        "confidence": 0.0,
        "routed_sources": [],
        "trace": [],
    }
