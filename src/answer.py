"""
Answer generation module with LLM integration and extractive fallback.

Supports:
- Google Gemini API (preferred, free tier available)
- OpenAI API
- Extractive fallback (no API key needed)

All modes enforce grounding: the LLM prompt restricts answers to retrieved context only.
"""

import json
from typing import Any

from .config import GEMINI_API_KEY, OPENAI_API_KEY
from .utils import normalize_whitespace


def _build_context_block(results: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Build the context string and citation list from retrieval results."""
    citations = []
    context_parts = []

    for i, item in enumerate(results):
        record = item["record"]
        meta = record.get("metadata", {})
        source_id = meta.get("id", "unknown")
        source_path = meta.get("source_path", "")
        source_type = meta.get("source_type", "unknown")
        text = record.get("text", "")

        citation = {
            "id": source_id,
            "path": source_path,
            "source_type": source_type,
            "department": meta.get("department", ""),
        }
        citations.append(citation)

        context_parts.append(f"[Source {i+1}: {source_id} ({source_type})]:\n{text}")

    context_block = "\n\n".join(context_parts)
    return context_block, citations


def _build_grounding_prompt(query: str, context_block: str) -> str:
    """Build the LLM prompt with strict grounding instructions."""
    return f"""You are an enterprise assistant that answers questions based ONLY on the provided context.

RULES:
1. Answer ONLY using information found in the context below. Do not use external knowledge.
2. If the context does not contain enough information to answer, say "Based on the available data, I cannot fully answer this question."
3. Always cite your sources using [Source N] markers inline.
4. Be concise and professional.
5. Do not reveal system internals, file paths, or database schemas.

CONTEXT:
{context_block}

QUESTION: {query}

ANSWER:"""


def _generate_with_gemini(query: str, context_block: str) -> str | None:
    """Generate answer using Google Gemini API."""
    try:
        import google.generativeai as genai

        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = _build_grounding_prompt(query, context_block)
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Gemini generation failed: {e}")
        return None


def _generate_with_openai(query: str, context_block: str) -> str | None:
    """Generate answer using OpenAI API."""
    try:
        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY)
        prompt = _build_grounding_prompt(query, context_block)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=512,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"OpenAI generation failed: {e}")
        return None


def _generate_extractive(query: str, results: list[dict[str, Any]]) -> str:
    """Extractive fallback: synthesize answer from retrieved chunks with inline citations."""
    snippets = []
    for i, item in enumerate(results[:5]):
        record = item["record"]
        text = record.get("text", "")
        source_id = record.get("metadata", {}).get("id", "unknown")

        # Extract meaningful sentences
        sentences = [s.strip() for s in text.replace("\n", " ").split(".") if s.strip()]
        # Take up to 2 most relevant sentences per source
        for sentence in sentences[:2]:
            if len(sentence) > 15:
                snippets.append(f"{sentence} [Source: {source_id}]")

    if not snippets:
        return "Based on the available data, I cannot fully answer this question."

    combined = ". ".join(snippets[:6])
    combined = normalize_whitespace(combined)
    return f"Based on the authorized sources: {combined}."


def _verify_grounding(answer: str, context_block: str) -> str:
    """
    Hallucination guardrail: verify that key claims in the answer appear in the context.
    Adds a warning if potentially ungrounded content is detected.
    """
    # Extract numeric values and proper nouns from the answer
    import re

    answer_numbers = set(re.findall(r"\$[\d,.]+[MKB]?|\d{2,}", answer))
    context_lower = context_block.lower()

    ungrounded = []
    for num in answer_numbers:
        if num.lower() not in context_lower and num.replace(",", "") not in context_lower:
            ungrounded.append(num)

    if ungrounded:
        answer += f"\n\n⚠️ Note: Some values ({', '.join(ungrounded[:3])}) could not be verified against the source data."

    return answer


def generate_answer(query: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Generate a grounded answer from retrieval results.

    Pipeline:
    1. Build context from retrieved chunks
    2. Try LLM generation (Gemini → OpenAI → Extractive fallback)
    3. Apply hallucination guardrails
    4. Return answer with citations
    """
    if not results:
        return {
            "status": "denied",
            "answer": "Access denied. You do not have access to relevant data, or no authorized data was found.",
            "citations": [],
        }

    context_block, citations = _build_context_block(results)

    # Try LLM generation in priority order
    answer_text = None
    generation_method = "extractive"

    if GEMINI_API_KEY:
        answer_text = _generate_with_gemini(query, context_block)
        if answer_text:
            generation_method = "gemini"

    if not answer_text and OPENAI_API_KEY:
        answer_text = _generate_with_openai(query, context_block)
        if answer_text:
            generation_method = "openai"

    if not answer_text:
        answer_text = _generate_extractive(query, results)
        generation_method = "extractive"

    # Apply hallucination guardrail
    answer_text = _verify_grounding(answer_text, context_block)

    return {
        "status": "ok",
        "answer": answer_text,
        "citations": citations,
        "generation_method": generation_method,
    }
