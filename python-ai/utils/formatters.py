"""
AskDB - Response Formatters
Builds unified response objects for the API.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def build_response(
    answer: str,
    source: str,
    query: str,
    explanation: str,
    error: Optional[str] = None,
) -> dict[str, Any]:
    """
    Build a unified response dictionary.
    """
    response = {
        "answer": answer,
        "source": source,
        "query": query,
        "explanation": explanation,
    }
    if error:
        response["error"] = error
    return response


def build_error_response(error_message: str) -> dict[str, Any]:
    """Build a standardized error response."""
    return {
        "answer": "I was unable to process your question. Please try rephrasing it.",
        "source": "none",
        "query": "",
        "explanation": "",
        "error": error_message,
    }


def truncate_results(results: list[dict], max_items: int = 50) -> list[dict]:
    """Truncate result list to a maximum number of items."""
    if len(results) > max_items:
        logger.info(f"Truncating results from {len(results)} to {max_items}")
        return results[:max_items]
    return results


def format_results_for_llm(results: list[dict], max_chars: int = 4000) -> str:
    """Format query results into a string suitable for LLM context."""
    if not results:
        return "No results found."

    import json
    formatted = json.dumps(results, default=str, indent=2)

    if len(formatted) > max_chars:
        # Truncate and add indicator
        formatted = formatted[:max_chars] + "\n... (results truncated)"

    return formatted
