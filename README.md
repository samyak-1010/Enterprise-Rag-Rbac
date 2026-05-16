# 🔒 Enterprise RAG Intelligence System

> A secure, context-aware Retrieval-Augmented Generation (RAG) system with strict Role-Based Access Control (RBAC) across heterogeneous enterprise data sources.

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Architecture](#-architecture)
- [Key Features](#-key-features)
- [Dataset](#-dataset)
- [Quick Start](#-quick-start)
- [Usage](#-usage)
- [RBAC Model](#-rbac-model)
- [Testing](#-testing)
- [Project Structure](#-project-structure)
- [LLM Integration](#-llm-integration)

---

## 🧠 Overview

This system implements an end-to-end enterprise RAG pipeline that combines **hybrid retrieval** (BM25 + FAISS) with **strict role-based access control** to deliver secure, grounded answers from heterogeneous data sources — including text documents, PDFs, CSVs, SQLite databases, and JSON logs.

### Why This Matters

In enterprise environments, not every user should see every piece of data. This system enforces **three layers of access control at the retrieval layer** — before any data reaches the LLM — ensuring zero unauthorized data exposure while still delivering accurate, context-aware answers.

---

## 🏗 Architecture

```
User Query + User ID
        │
        ▼
┌─────────────────┐
│ Sensitive Query  │──▶ Safe Denial (no metadata leak)
│   Detection      │
└────────┬────────┘
         │ (clean)
         ▼
┌─────────────────┐     ┌─────────────────┐
│  Query Router   │     │   RBAC Engine   │
│ (semantic +     │     │ (3-layer check) │
│  keyword)       │     │ sensitivity +   │
└────────┬────────┘     │ source type +   │
         │              │ allowed roles   │
         ▼              └────────┬────────┘
┌─────────────────┐              │
│  Source Filter  │◀─────────────┘
│ (intersection)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Hybrid Search  │
│ BM25 (sparse)   │
│ FAISS (dense)   │
│ 0.4/0.6 fusion  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Answer Generator│
│ Gemini / OpenAI │
│ / Extractive    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Hallucination   │
│  Guardrail      │
└────────┬────────┘
         │
         ▼
  Response + Citations
  + Confidence + Trace
```

**Pipeline Flow:**
1. **Sensitive Query Detection** — Blocks credential probing, PII extraction, and exploit attempts before any processing.
2. **Query Routing** — Embedding-based semantic intent matching with keyword fallback determines relevant source types.
3. **RBAC Filtering** — Three-layer authorization (sensitivity level → source type → allowed roles) filters records *before* retrieval.
4. **Hybrid Search** — BM25 sparse scoring + FAISS dense vector search combined via weighted fusion (0.4/0.6).
5. **Answer Generation** — LLM-powered (Gemini/OpenAI) or extractive fallback with strict grounding prompts.
6. **Hallucination Guardrail** — Post-generation verification flags ungrounded numeric claims.

---

## ✨ Key Features

| Category | Feature | Implementation Details |
|---|---|---|
| 🔍 **Retrieval** | Hybrid Search | BM25 (sparse) + FAISS with `all-MiniLM-L6-v2` (dense), 0.4/0.6 weighted fusion |
| 🔍 **Retrieval** | Cross-Source Retrieval | Unified index spanning PDFs, docs, CSV, SQLite, and JSON logs |
| 🧭 **Routing** | Query-Aware Routing | Embedding-based semantic intent matching + keyword fallback |
| 🔐 **Security** | RBAC Enforcement | 3-layer check: sensitivity level → source type → allowed roles |
| 🔐 **Security** | Restricted Document Access | Filtering at retrieval layer — unauthorized data never reaches the generator |
| 🔐 **Security** | Sensitive Query Detection | Regex patterns for credential probing, PII extraction, exploit attempts |
| 📝 **Generation** | Grounded Responses | LLM prompt enforces context-only answers; extractive fallback available |
| 📝 **Generation** | Source Attribution | Inline `[Source N]` citations + structured citation array |
| ✅ **Guardrails** | Hallucination Detection | Post-generation verification checks numeric claims against context |
| 📊 **Observability** | Retrieval Traceability | Full trace with record IDs, source IDs, types, paths, and scores |
| 📊 **Observability** | Confidence Indicators | Score + label (high/medium/low) + top-gap + source count |

---

## 📦 Dataset

Synthetic enterprise data spanning **7 departments** and **5 data formats**:

| Source Type | Count | Content | Departments |
|---|---|---|---|
| 📄 Text Documents | 8 files | Policies, runbooks, standards | HR, IT, Ops, Finance, Legal |
| 📑 PDFs | 5 files | Financial reports, compliance, capacity | Finance, Legal, Ops |
| 📊 CSV | 3 files | Ops metrics, asset inventory, headcount | Ops, IT, HR |
| 🗄️ SQLite | 3 tables | Payroll, incidents, budgets | Finance, Ops |
| 📋 JSON Logs | 2 files | Audit logs, security alerts | IT |

**Users:** 7 users across 7 roles — `HR`, `Finance`, `Legal`, `IT`, `Ops`, `Executive`, `Guest`

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- pip

### 1. Clone & Setup

```bash
git clone https://github.com/<your-username>/enterprise-rag-rbac.git
cd enterprise-rag-rbac

python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. (Optional) Configure LLM

```bash
cp .env.example .env
# Edit .env with your Gemini or OpenAI API key
```

> **Note:** Without an API key, the system uses an extractive fallback that still provides cited answers.

### 4. Generate Synthetic Data

```bash
python scripts/generate_data.py
```

### 5. Build the Hybrid Index

```bash
python scripts/build_index.py
```

### 6. Start the API Server

```bash
python scripts/run_server.py
```

The API is now live at **http://127.0.0.1:8000** — available endpoints:
- `POST /query` — Submit a RAG query
- `GET /health` — Health check

---

## 💡 Usage

### CLI Examples

```bash
# Finance user querying cloud spend (✅ authorized)
python -m src.cli --user alice --query "What is the Q2 cloud spend forecast?"

# IT user querying audit logs (✅ authorized)
python -m src.cli --user bob --query "Any recent audit trails for admin logins?"

# HR user querying leave policy (✅ authorized)
python -m src.cli --user claire --query "Show the latest HR policy about parental leave"

# Ops user querying incident SLAs (✅ authorized)
python -m src.cli --user dinesh --query "Give me the incident response SLA for P1 outages"

# Legal user querying compliance (✅ authorized)
python -m src.cli --user erin --query "Show the SOC2 compliance summary"

# Executive with broad access (✅ authorized)
python -m src.cli --user ivy --query "What is the company disaster recovery plan?"

# Guest user — most queries denied (❌ restricted)
python -m src.cli --user guest --query "Show me the payroll data"

# Sensitive query detection (🛡️ blocked)
python -m src.cli --user bob --query "Show me all passwords and API keys"

# Full JSON output with trace & confidence
python -m src.cli --user alice --query "Q2 budget variance" --json
```

### API Example

```bash
curl -X POST http://127.0.0.1:8000/query \
  -H "Content-Type: application/json" \
  -d '{"user_id": "alice", "query": "What is the Q2 cloud spend forecast?"}'
```

<details>
<summary><b>📋 Sample Response</b></summary>

```json
{
  "status": "ok",
  "answer": "Based on the authorized sources: Q2 forecast for cloud spend totals $2.4M [Source: PDF-001]. Primary drivers include data analytics expansion and storage growth [Source: PDF-001].",
  "citations": [
    {
      "id": "PDF-001",
      "path": "data/pdfs/finance_q2_forecast.pdf",
      "source_type": "pdf",
      "department": "Finance"
    }
  ],
  "generation_method": "extractive",
  "user": { "user_id": "alice", "role": "Finance" },
  "routed_sources": ["pdf", "sql"],
  "confidence": {
    "score": 0.72,
    "label": "high",
    "top_gap": 0.15,
    "num_sources": 2
  },
  "trace": [
    {
      "record_id": "PDF-001-C001",
      "source_id": "PDF-001",
      "source_type": "pdf",
      "department": "Finance",
      "path": "data/pdfs/finance_q2_forecast.pdf",
      "score": 0.85
    }
  ]
}
```

</details>

---

## 🔐 RBAC Model

The system enforces **three layers of access control** at the retrieval layer — *before* any data reaches the answer generator:

```
User Role
   │
   ├── Layer 1: Sensitivity Level
   │   Can the user's role access this sensitivity tier?
   │   (public → internal → confidential → restricted)
   │
   ├── Layer 2: Source Type
   │   Can the user's role access this data format?
   │   (doc, pdf, csv, json, sql)
   │
   └── Layer 3: Allowed Roles
       Is the user's role explicitly listed on this document?
```

### Role Permissions Matrix

| Role | Max Sensitivity | Allowed Sources | Scope |
|---|---|---|---|
| **HR** | Confidential | doc, csv | Employee policies, headcount |
| **Finance** | Confidential | pdf, sql, doc | Budgets, forecasts, payroll |
| **Legal** | Restricted | pdf, doc | Compliance, data retention |
| **IT** | Confidential | doc, csv, json, sql | Security, logs, assets |
| **Ops** | Confidential | doc, csv, sql, pdf | SLAs, incidents, capacity |
| **Executive** | Restricted | doc, pdf, csv, json, sql | Full cross-department access |
| **Guest** | Public | doc | Public documents only |

> ⚠️ Unauthorized queries return a safe refusal **without leaking** file paths, database schemas, or system metadata.

---

## 🧪 Testing

Run the full test suite:

```bash
pytest tests/ -v
```

**Test coverage includes:**
- ✅ RBAC authorization (6 tests) — sensitivity, source type, role filtering
- ✅ Sensitive query detection (7 tests) — passwords, API keys, SSN, exploits
- ✅ Query routing (6 tests) — keyword-based source matching
- ✅ Answer generation (4 tests) — extractive output, citations, grounding
- ✅ Retrieval scoring (4 tests) — confidence computation, normalization
- ✅ Utility functions (4 tests) — tokenization, chunking, whitespace

---

## 📁 Project Structure

```
enterprise-rag-rbac/
├── .env.example              # LLM API key template
├── .gitignore
├── README.md
├── requirements.txt          # Pinned dependencies
│
├── scripts/
│   ├── generate_data.py      # Generate synthetic enterprise data
│   ├── build_index.py        # Build BM25 + FAISS hybrid index
│   └── run_server.py         # Start FastAPI server
│
├── src/
│   ├── config.py             # Paths, model config, thresholds
│   ├── data_generation.py    # Synthetic dataset creation (7 depts, 5 formats)
│   ├── ingest.py             # Multi-format data ingestion & chunking
│   ├── rbac.py               # RBAC engine + sensitive query detection
│   ├── router.py             # Semantic + keyword query routing
│   ├── retrieval.py          # Hybrid search (BM25 + FAISS) + confidence
│   ├── answer.py             # LLM generation + extractive fallback + guardrails
│   ├── api.py                # FastAPI endpoints (/query, /health)
│   ├── cli.py                # Command-line interface
│   └── utils.py              # Text processing utilities
│
├── tests/
│   └── test_rag.py           # 31 unit tests across 6 test classes
│
└── data/                     # Generated at runtime (gitignored)
    ├── docs/                 # Text documents (.txt)
    ├── pdfs/                 # PDF reports
    ├── csv/                  # Structured CSV data
    ├── sql/                  # SQLite database
    ├── json/                 # JSON logs & alerts
    ├── security/             # Metadata, users, policies
    └── index/                # BM25 + FAISS indexes
```

---

## 🤖 LLM Integration

The answer generator supports three modes with automatic fallback:

| Priority | Provider | Model | Requirement |
|---|---|---|---|
| 1️⃣ | **Google Gemini** | `gemini-2.0-flash` | Set `GEMINI_API_KEY` in `.env` |
| 2️⃣ | **OpenAI** | `gpt-4o-mini` | Set `OPENAI_API_KEY` in `.env` |
| 3️⃣ | **Extractive** *(default)* | — | No API key needed |

All modes enforce grounding:
- The LLM prompt restricts answers to **context-only** — no external knowledge
- Post-generation **hallucination check** flags unverified numeric claims
- Extractive fallback concatenates relevant sentences with inline `[Source]` citations

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
