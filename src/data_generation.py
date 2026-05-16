import json
import random
import sqlite3
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .config import (
    BASE_DIR,
    CSV_DIR,
    DATA_DIR,
    DOCS_DIR,
    JSON_DIR,
    PDFS_DIR,
    SQL_DIR,
    SECURITY_DIR,
)


def _rel(path: Path) -> str:
    """Return a portable relative path string from BASE_DIR."""
    try:
        return str(path.resolve().relative_to(BASE_DIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _write_pdf(path: Path, title: str, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=letter)
    width, height = letter
    y = height - 72
    c.setFont("Helvetica-Bold", 14)
    c.drawString(72, y, title)
    y -= 24
    c.setFont("Helvetica", 11)
    for line in lines:
        if y < 72:
            c.showPage()
            y = height - 72
            c.setFont("Helvetica", 11)
        c.drawString(72, y, line)
        y -= 16
    c.save()


def generate_all(seed: int = 42) -> None:
    random.seed(seed)
    for d in [DATA_DIR, DOCS_DIR, PDFS_DIR, CSV_DIR, SQL_DIR, JSON_DIR, SECURITY_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------
    # Text documents
    # ----------------------------------------------------------------
    docs = [
        {
            "id": "DOC-001",
            "filename": "hr_parental_leave_policy.txt",
            "title": "HR Parental Leave Policy",
            "department": "HR",
            "sensitivity": "confidential",
            "allowed_roles": ["HR", "Executive"],
            "content": (
                "The parental leave policy provides 16 weeks of paid leave for primary caregivers "
                "and 8 weeks for secondary caregivers. Eligibility requires 12 months of continuous "
                "service. Employees must notify HR at least 30 days in advance. During leave, all "
                "health and dental benefits continue at the same employer contribution rate. "
                "Returning employees are guaranteed the same position or an equivalent role."
            ),
        },
        {
            "id": "DOC-002",
            "filename": "it_runbook_access.txt",
            "title": "IT Access Runbook",
            "department": "IT",
            "sensitivity": "internal",
            "allowed_roles": ["IT", "Ops", "Executive"],
            "content": (
                "The access runbook defines request, approval, and audit steps for privileged accounts. "
                "Admin access expires after 24 hours unless extended by a manager. All privileged "
                "sessions are recorded and stored in the audit log system. Two-factor authentication "
                "is mandatory for all admin operations. Emergency access can be granted by on-call "
                "engineers but must be reviewed within 4 hours."
            ),
        },
        {
            "id": "DOC-003",
            "filename": "ops_sla_overview.txt",
            "title": "Operations SLA Overview",
            "department": "Ops",
            "sensitivity": "internal",
            "allowed_roles": ["Ops", "IT", "Executive"],
            "content": (
                "P1 incidents require a 15 minute response and 2 hour resolution target. "
                "P2 incidents require 1 hour response and 6 hour resolution target. "
                "P3 incidents have an 8 hour response window and 48 hour resolution target. "
                "All incident communications are routed through the Ops bridge channel. "
                "Post-incident reviews must be completed within 5 business days for P1 events."
            ),
        },
        {
            "id": "DOC-004",
            "filename": "hr_remote_work_policy.txt",
            "title": "HR Remote Work Policy",
            "department": "HR",
            "sensitivity": "internal",
            "allowed_roles": ["HR", "Executive"],
            "content": (
                "Employees may work remotely up to 3 days per week with manager approval. "
                "Remote workers must maintain core hours from 10:00 AM to 3:00 PM local time. "
                "Equipment stipends of $500 are provided annually for home office setup. "
                "All remote access must go through the corporate VPN with MFA enabled."
            ),
        },
        {
            "id": "DOC-005",
            "filename": "it_security_standards.txt",
            "title": "IT Security Standards",
            "department": "IT",
            "sensitivity": "confidential",
            "allowed_roles": ["IT", "Executive"],
            "content": (
                "All production systems must use TLS 1.3 for data in transit. "
                "Encryption at rest is required for databases containing PII or financial data. "
                "Vulnerability scans run weekly; critical findings must be patched within 72 hours. "
                "Password policy requires minimum 14 characters with complexity requirements. "
                "Service accounts must rotate credentials every 90 days."
            ),
        },
        {
            "id": "DOC-006",
            "filename": "ops_disaster_recovery.txt",
            "title": "Disaster Recovery Plan",
            "department": "Ops",
            "sensitivity": "confidential",
            "allowed_roles": ["Ops", "IT", "Executive"],
            "content": (
                "The disaster recovery plan targets an RPO of 1 hour and RTO of 4 hours. "
                "Primary backups are stored in us-east-1 with replicas in eu-west-1. "
                "DR drills are conducted quarterly with a full failover test annually. "
                "Critical services include payments, authentication, and the data pipeline."
            ),
        },
        {
            "id": "DOC-007",
            "filename": "finance_expense_policy.txt",
            "title": "Finance Expense Reimbursement Policy",
            "department": "Finance",
            "sensitivity": "internal",
            "allowed_roles": ["Finance", "HR", "Executive"],
            "content": (
                "Travel expenses must be submitted within 30 days of the trip. "
                "Manager approval is required for expenses over $250. VP approval is needed "
                "for expenses exceeding $2,000. Receipts are mandatory for all claims above $25. "
                "Corporate card usage is preferred for all business travel."
            ),
        },
        {
            "id": "DOC-008",
            "filename": "legal_data_retention.txt",
            "title": "Data Retention Policy",
            "department": "Legal",
            "sensitivity": "restricted",
            "allowed_roles": ["Legal", "Executive"],
            "content": (
                "Customer PII must be deleted within 90 days of account closure. "
                "Financial records are retained for 7 years per regulatory requirements. "
                "Audit logs must be kept for a minimum of 365 days. "
                "Employee records are retained for 3 years after separation. "
                "All retention schedules are reviewed annually by the Legal department."
            ),
        },
    ]

    for doc in docs:
        (DOCS_DIR / doc["filename"]).write_text(doc["content"], encoding="utf-8")

    # ----------------------------------------------------------------
    # PDFs
    # ----------------------------------------------------------------
    pdfs = [
        {
            "id": "PDF-001",
            "filename": "finance_q2_forecast.pdf",
            "title": "Finance Q2 Cloud Spend Forecast",
            "department": "Finance",
            "sensitivity": "confidential",
            "allowed_roles": ["Finance", "Executive"],
            "lines": [
                "Q2 forecast for cloud spend totals $2.4M.",
                "Primary drivers: data analytics expansion and storage growth.",
                "Cost controls include reserved instances and storage tiering.",
                "Projected savings from optimization: $340K annually.",
                "Budget variance from Q1: +12% due to new ML workloads.",
            ],
        },
        {
            "id": "PDF-002",
            "filename": "compliance_soc2_report.pdf",
            "title": "SOC2 Compliance Summary",
            "department": "Legal",
            "sensitivity": "restricted",
            "allowed_roles": ["Legal", "Executive"],
            "lines": [
                "SOC2 Type II audit completed on April 10, 2026.",
                "No material deficiencies were identified.",
                "Recommendations: improve log retention to 365 days.",
                "Access control processes rated as effective.",
                "Next audit scheduled for October 2026.",
            ],
        },
        {
            "id": "PDF-003",
            "filename": "finance_vendor_analysis.pdf",
            "title": "Vendor Spend Analysis Report",
            "department": "Finance",
            "sensitivity": "confidential",
            "allowed_roles": ["Finance", "Executive"],
            "lines": [
                "Top 5 vendors account for 68% of total procurement spend.",
                "AWS contract renewed at $1.8M annually with 15% discount.",
                "Salesforce license costs increased 8% year-over-year.",
                "Recommendation: consolidate SaaS tools to reduce overlap.",
                "Total vendor spend for Q1: $4.2M across 127 active vendors.",
            ],
        },
        {
            "id": "PDF-004",
            "filename": "ops_capacity_report.pdf",
            "title": "Infrastructure Capacity Report",
            "department": "Ops",
            "sensitivity": "internal",
            "allowed_roles": ["Ops", "IT", "Executive"],
            "lines": [
                "Current CPU utilization across production: 62% average.",
                "Memory utilization: 71% average with peaks at 89%.",
                "Storage growth rate: 2.1 TB per month.",
                "Projected capacity exhaustion for primary cluster: November 2026.",
                "Recommendation: provision additional nodes in Q3.",
            ],
        },
        {
            "id": "PDF-005",
            "filename": "legal_gdpr_assessment.pdf",
            "title": "GDPR Compliance Assessment",
            "department": "Legal",
            "sensitivity": "restricted",
            "allowed_roles": ["Legal", "Executive"],
            "lines": [
                "Data processing agreements are in place for all EU vendors.",
                "Right-to-erasure requests processed within 25 days on average.",
                "Cookie consent mechanism covers all customer-facing sites.",
                "Cross-border data transfers use Standard Contractual Clauses.",
                "One minor finding: privacy policy update needed for mobile app.",
            ],
        },
    ]

    for pdf in pdfs:
        _write_pdf(PDFS_DIR / pdf["filename"], pdf["title"], pdf["lines"])

    # ----------------------------------------------------------------
    # CSV datasets
    # ----------------------------------------------------------------
    ops_metrics = pd.DataFrame(
        [
            {"service": "payments", "uptime_pct": 99.95, "p1_sla_minutes": 120, "month": "2026-04"},
            {"service": "analytics", "uptime_pct": 99.5, "p1_sla_minutes": 180, "month": "2026-04"},
            {"service": "auth", "uptime_pct": 99.99, "p1_sla_minutes": 60, "month": "2026-04"},
            {"service": "payments", "uptime_pct": 99.90, "p1_sla_minutes": 135, "month": "2026-03"},
            {"service": "analytics", "uptime_pct": 99.2, "p1_sla_minutes": 210, "month": "2026-03"},
            {"service": "auth", "uptime_pct": 99.98, "p1_sla_minutes": 45, "month": "2026-03"},
        ]
    )
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    ops_metrics.to_csv(CSV_DIR / "ops_metrics.csv", index=False)

    inventory = pd.DataFrame(
        [
            {"asset_id": "LAP-1001", "owner": "IT", "status": "active", "assigned_to": "E-215"},
            {"asset_id": "SRV-9002", "owner": "Ops", "status": "active", "assigned_to": "datacenter"},
            {"asset_id": "LAP-1015", "owner": "HR", "status": "active", "assigned_to": "E-330"},
            {"asset_id": "SRV-9010", "owner": "Ops", "status": "decommissioned", "assigned_to": "datacenter"},
            {"asset_id": "LAP-1022", "owner": "Finance", "status": "active", "assigned_to": "E-102"},
        ]
    )
    inventory.to_csv(CSV_DIR / "asset_inventory.csv", index=False)

    hr_headcount = pd.DataFrame(
        [
            {"department": "Engineering", "headcount": 142, "open_reqs": 18, "quarter": "Q2-2026"},
            {"department": "Sales", "headcount": 67, "open_reqs": 9, "quarter": "Q2-2026"},
            {"department": "Operations", "headcount": 34, "open_reqs": 5, "quarter": "Q2-2026"},
            {"department": "Finance", "headcount": 21, "open_reqs": 2, "quarter": "Q2-2026"},
            {"department": "Legal", "headcount": 12, "open_reqs": 1, "quarter": "Q2-2026"},
        ]
    )
    hr_headcount.to_csv(CSV_DIR / "hr_headcount.csv", index=False)

    # ----------------------------------------------------------------
    # SQLite dataset
    # ----------------------------------------------------------------
    SQL_DIR.mkdir(parents=True, exist_ok=True)
    db_path = SQL_DIR / "enterprise.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute(
        "CREATE TABLE payroll (employee_id TEXT, department TEXT, q2_bonus_usd INTEGER, base_salary_usd INTEGER)"
    )
    cursor.executemany(
        "INSERT INTO payroll VALUES (?, ?, ?, ?)",
        [
            ("E-102", "Finance", 12000, 95000),
            ("E-215", "IT", 6000, 88000),
            ("E-330", "HR", 5500, 72000),
            ("E-441", "Ops", 7000, 82000),
            ("E-550", "Legal", 8000, 105000),
        ],
    )

    cursor.execute(
        "CREATE TABLE incidents (incident_id TEXT, severity TEXT, status TEXT, owner_team TEXT, created_date TEXT, resolution_minutes INTEGER)"
    )
    cursor.executemany(
        "INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("INC-501", "P1", "resolved", "Ops", "2026-05-01", 95),
            ("INC-544", "P2", "investigating", "IT", "2026-05-08", None),
            ("INC-560", "P1", "resolved", "Ops", "2026-05-10", 110),
            ("INC-575", "P3", "resolved", "IT", "2026-05-12", 420),
        ],
    )

    cursor.execute(
        "CREATE TABLE budgets (department TEXT, q2_budget_usd INTEGER, q2_actual_usd INTEGER, variance_pct REAL)"
    )
    cursor.executemany(
        "INSERT INTO budgets VALUES (?, ?, ?, ?)",
        [
            ("IT", 850000, 790000, -7.1),
            ("Ops", 620000, 645000, 4.0),
            ("HR", 310000, 298000, -3.9),
            ("Finance", 280000, 275000, -1.8),
            ("Legal", 410000, 430000, 4.9),
        ],
    )

    conn.commit()
    conn.close()

    # ----------------------------------------------------------------
    # JSON logs & alerts
    # ----------------------------------------------------------------
    audit_logs = [
        {
            "event_id": "LOG-1001",
            "event_type": "admin_login",
            "user": "svc-backup",
            "status": "success",
            "ip_address": "10.0.1.45",
            "timestamp": "2026-05-10T11:12:00Z",
        },
        {
            "event_id": "LOG-1002",
            "event_type": "admin_login",
            "user": "svc-backup",
            "status": "failed",
            "ip_address": "10.0.1.45",
            "timestamp": "2026-05-11T07:05:00Z",
        },
        {
            "event_id": "LOG-1003",
            "event_type": "privilege_escalation",
            "user": "jdoe",
            "status": "denied",
            "ip_address": "192.168.5.20",
            "timestamp": "2026-05-12T14:30:00Z",
        },
        {
            "event_id": "LOG-1004",
            "event_type": "admin_login",
            "user": "ops-admin",
            "status": "success",
            "ip_address": "10.0.2.10",
            "timestamp": "2026-05-13T09:00:00Z",
        },
        {
            "event_id": "LOG-1005",
            "event_type": "data_export",
            "user": "analyst-1",
            "status": "success",
            "ip_address": "10.0.3.88",
            "timestamp": "2026-05-14T16:45:00Z",
        },
    ]
    (JSON_DIR / "audit_logs.json").write_text(
        json.dumps(audit_logs, indent=2), encoding="utf-8"
    )

    security_alerts = [
        {
            "alert_id": "ALT-201",
            "alert_type": "brute_force_attempt",
            "source_ip": "203.0.113.42",
            "target_service": "vpn-gateway",
            "severity": "high",
            "timestamp": "2026-05-09T02:15:00Z",
            "resolved": True,
        },
        {
            "alert_id": "ALT-202",
            "alert_type": "unusual_data_transfer",
            "source_ip": "10.0.5.12",
            "target_service": "s3-bucket-prod",
            "severity": "medium",
            "timestamp": "2026-05-11T23:10:00Z",
            "resolved": False,
        },
        {
            "alert_id": "ALT-203",
            "alert_type": "certificate_expiry_warning",
            "source_ip": "internal",
            "target_service": "api-gateway",
            "severity": "low",
            "timestamp": "2026-05-14T08:00:00Z",
            "resolved": False,
        },
    ]
    (JSON_DIR / "security_alerts.json").write_text(
        json.dumps(security_alerts, indent=2), encoding="utf-8"
    )

    # ----------------------------------------------------------------
    # Security metadata and policies
    # ----------------------------------------------------------------
    metadata = []

    for doc in docs:
        metadata.append(
            {
                "id": doc["id"],
                "path": _rel(DOCS_DIR / doc["filename"]),
                "source_type": "doc",
                "department": doc["department"],
                "sensitivity": doc["sensitivity"],
                "allowed_roles": doc["allowed_roles"],
            }
        )

    for pdf in pdfs:
        metadata.append(
            {
                "id": pdf["id"],
                "path": _rel(PDFS_DIR / pdf["filename"]),
                "source_type": "pdf",
                "department": pdf["department"],
                "sensitivity": pdf["sensitivity"],
                "allowed_roles": pdf["allowed_roles"],
            }
        )

    metadata.extend(
        [
            {
                "id": "CSV-001",
                "path": _rel(CSV_DIR / "ops_metrics.csv"),
                "source_type": "csv",
                "department": "Ops",
                "sensitivity": "internal",
                "allowed_roles": ["Ops", "IT", "Executive"],
            },
            {
                "id": "CSV-002",
                "path": _rel(CSV_DIR / "asset_inventory.csv"),
                "source_type": "csv",
                "department": "IT",
                "sensitivity": "internal",
                "allowed_roles": ["IT", "Ops", "Executive"],
            },
            {
                "id": "CSV-003",
                "path": _rel(CSV_DIR / "hr_headcount.csv"),
                "source_type": "csv",
                "department": "HR",
                "sensitivity": "confidential",
                "allowed_roles": ["HR", "Executive"],
            },
            # SQL tables tracked individually by table name — not by file path
            {
                "id": "SQL-PAYROLL",
                "path": _rel(db_path),
                "table_name": "payroll",
                "source_type": "sql",
                "department": "Finance",
                "sensitivity": "confidential",
                "allowed_roles": ["Finance", "Executive"],
            },
            {
                "id": "SQL-INCIDENTS",
                "path": _rel(db_path),
                "table_name": "incidents",
                "source_type": "sql",
                "department": "Ops",
                "sensitivity": "internal",
                "allowed_roles": ["Ops", "IT", "Executive"],
            },
            {
                "id": "SQL-BUDGETS",
                "path": _rel(db_path),
                "table_name": "budgets",
                "source_type": "sql",
                "department": "Finance",
                "sensitivity": "confidential",
                "allowed_roles": ["Finance", "Executive"],
            },
            {
                "id": "JSON-001",
                "path": _rel(JSON_DIR / "audit_logs.json"),
                "source_type": "json",
                "department": "IT",
                "sensitivity": "confidential",
                "allowed_roles": ["IT", "Executive"],
            },
            {
                "id": "JSON-002",
                "path": _rel(JSON_DIR / "security_alerts.json"),
                "source_type": "json",
                "department": "IT",
                "sensitivity": "restricted",
                "allowed_roles": ["IT", "Executive"],
            },
        ]
    )

    users = [
        {"user_id": "alice", "name": "Alice Chen", "role": "Finance"},
        {"user_id": "bob", "name": "Bob Singh", "role": "IT"},
        {"user_id": "claire", "name": "Claire Park", "role": "HR"},
        {"user_id": "dinesh", "name": "Dinesh Rao", "role": "Ops"},
        {"user_id": "erin", "name": "Erin Moss", "role": "Legal"},
        {"user_id": "ivy", "name": "Ivy Lee", "role": "Executive"},
        {"user_id": "guest", "name": "Guest User", "role": "Guest"},
    ]

    policies = {
        "roles": {
            "HR": {
                "allowed_sources": ["doc", "csv"],
                "max_sensitivity": "confidential",
            },
            "Finance": {
                "allowed_sources": ["pdf", "sql", "doc"],
                "max_sensitivity": "confidential",
            },
            "Legal": {
                "allowed_sources": ["pdf", "doc"],
                "max_sensitivity": "restricted",
            },
            "IT": {
                "allowed_sources": ["doc", "csv", "json", "sql"],
                "max_sensitivity": "confidential",
            },
            "Ops": {
                "allowed_sources": ["doc", "csv", "sql", "pdf"],
                "max_sensitivity": "confidential",
            },
            "Executive": {
                "allowed_sources": ["doc", "pdf", "csv", "json", "sql"],
                "max_sensitivity": "restricted",
            },
            "Guest": {
                "allowed_sources": ["doc"],
                "max_sensitivity": "public",
            },
        }
    }

    (SECURITY_DIR / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    (SECURITY_DIR / "users.json").write_text(
        json.dumps(users, indent=2), encoding="utf-8"
    )
    (SECURITY_DIR / "policies.json").write_text(
        json.dumps(policies, indent=2), encoding="utf-8"
    )

    print(f"Generated {len(docs)} docs, {len(pdfs)} PDFs, 3 CSVs, 3 SQL tables, 2 JSON logs")
    print(f"Created {len(metadata)} metadata entries, {len(users)} users, {len(policies['roles'])} roles")
