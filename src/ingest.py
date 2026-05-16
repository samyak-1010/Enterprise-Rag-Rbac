import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber

from .config import (
    BASE_DIR,
    CSV_DIR,
    DOCS_DIR,
    JSON_DIR,
    SQL_DIR,
    SECURITY_DIR,
    CHUNK_SIZE_WORDS,
    CHUNK_OVERLAP_WORDS,
    PDFS_DIR,
)
from .utils import chunk_words, normalize_whitespace, simple_tokenize


def _rel(path: Path) -> str:
    """Return a portable relative path string from BASE_DIR."""
    try:
        return str(path.resolve().relative_to(BASE_DIR.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _load_metadata() -> list[dict[str, Any]]:
    """Load metadata as a list — keyed by ID to avoid path collisions."""
    meta_path = SECURITY_DIR / "metadata.json"
    if not meta_path.exists():
        return []
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _find_metadata(
    metadata_list: list[dict[str, Any]],
    rel_path: str,
    table_name: str | None = None,
) -> dict[str, Any]:
    """Find the best-matching metadata entry for a given relative path and optional table."""
    for item in metadata_list:
        if item.get("path") == rel_path:
            # For SQL, match on table_name to avoid collisions
            if table_name and item.get("table_name"):
                if item["table_name"] == table_name:
                    return item
            elif not table_name and not item.get("table_name"):
                return item
    # Fallback: return first path match if no table-specific match
    for item in metadata_list:
        if item.get("path") == rel_path:
            return item
    return {}


def _chunk_text(text: str) -> list[str]:
    words = simple_tokenize(text)
    chunks = chunk_words(words, CHUNK_SIZE_WORDS, CHUNK_OVERLAP_WORDS)
    return [normalize_whitespace(chunk) for chunk in chunks if chunk]


def _records_from_text(
    path: Path, text: str, metadata: dict[str, Any]
) -> list[dict[str, Any]]:
    records = []
    for idx, chunk in enumerate(_chunk_text(text)):
        records.append(
            {
                "record_id": f"{metadata.get('id', path.name)}-C{idx+1:03d}",
                "text": chunk,
                "metadata": {
                    **metadata,
                    "source_path": _rel(path),
                },
            }
        )
    return records


def _ingest_docs(metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    if not DOCS_DIR.exists():
        return records
    for path in sorted(DOCS_DIR.glob("*.txt")):
        meta = _find_metadata(metadata_list, _rel(path))
        text = path.read_text(encoding="utf-8")
        records.extend(_records_from_text(path, text, meta))
    return records


def _ingest_pdfs(metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    if not PDFS_DIR.exists():
        return records
    for path in sorted(PDFS_DIR.glob("*.pdf")):
        meta = _find_metadata(metadata_list, _rel(path))
        with pdfplumber.open(path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        records.extend(_records_from_text(path, text, meta))
    return records


def _ingest_csv(metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    if not CSV_DIR.exists():
        return records
    for path in sorted(CSV_DIR.glob("*.csv")):
        meta = _find_metadata(metadata_list, _rel(path))
        df = pd.read_csv(path)
        for idx, row in df.iterrows():
            text = f"Row from {path.name}: " + ", ".join(
                f"{col}={row[col]}" for col in df.columns
            )
            records.extend(_records_from_text(path, text, meta))
    return records


def _ingest_sql(metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ingest SQL tables with per-table metadata resolution."""
    records = []
    if not SQL_DIR.exists():
        return records
    for path in sorted(SQL_DIR.glob("*.db")):
        rel_path = _rel(path)
        conn = sqlite3.connect(path)
        cursor = conn.cursor()
        tables = cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        for (table_name,) in tables:
            # Find metadata specific to this table
            meta = _find_metadata(metadata_list, rel_path, table_name=table_name)
            rows = cursor.execute(f"SELECT * FROM {table_name}").fetchall()
            columns = [col[0] for col in cursor.description]
            for row in rows:
                row_text = ", ".join(
                    f"{columns[i]}={row[i]}" for i in range(len(columns))
                )
                text = f"Row from {table_name}: {row_text}"
                records.extend(_records_from_text(path, text, meta))
        conn.close()
    return records


def _ingest_json(metadata_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records = []
    if not JSON_DIR.exists():
        return records
    for path in sorted(JSON_DIR.glob("*.json")):
        meta = _find_metadata(metadata_list, _rel(path))
        items = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(items, list):
            items = [items]
        for item in items:
            text = f"Log entry: " + ", ".join(f"{k}={v}" for k, v in item.items())
            records.extend(_records_from_text(path, text, meta))
    return records


def ingest_all() -> list[dict[str, Any]]:
    metadata_list = _load_metadata()
    records = []
    records.extend(_ingest_docs(metadata_list))
    records.extend(_ingest_pdfs(metadata_list))
    records.extend(_ingest_csv(metadata_list))
    records.extend(_ingest_sql(metadata_list))
    records.extend(_ingest_json(metadata_list))
    print(f"Ingested {len(records)} total records")
    return records
