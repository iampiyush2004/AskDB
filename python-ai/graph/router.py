"""
AskDB - Router Node
Routes user questions to either the SQL or MongoDB workflow.
Supports both LLM-based and rule-based routing.
"""

import os
import re
import logging
import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from graph.state import AgentState

logger = logging.getLogger(__name__)

# ─── Rule-Based Router ───────────────────────────────────────────────────────

# Keywords that suggest MongoDB
MONGO_KEYWORDS = [
    "document", "documents", "collection", "collections",
    "nosql", "mongo", "mongodb", "embedded", "nested",
    "unstructured", "json", "bson", "object",
]

# Keywords that suggest SQL
SQL_KEYWORDS = [
    "table", "tables", "column", "columns", "row", "rows",
    "sql", "postgres", "postgresql", "relational",
    "join", "foreign key", "primary key", "index",
    "select", "where", "group by", "order by", "having",
]


def rule_based_route(question: str) -> str | None:
    """
    Simple keyword-based routing as a fallback.
    Returns "sql", "mongo", or None (undecided).
    """
    question_lower = question.lower()
    sql_score = sum(1 for kw in SQL_KEYWORDS if kw in question_lower)
    mongo_score = sum(1 for kw in MONGO_KEYWORDS if kw in question_lower)

    if sql_score > mongo_score:
        return "sql"
    elif mongo_score > sql_score:
        return "mongo"
    return None


# ─── LLM-Based Router ────────────────────────────────────────────────────────

ROUTER_SYSTEM_PROMPT = """You are a database routing expert. Your job is to determine whether a user's natural language question should be answered using a SQL database (PostgreSQL) or a MongoDB database.

Context:
- The SQL database contains structured, relational data in tables with defined schemas.
- The MongoDB database contains semi-structured, document-based data in collections.

Rules:
1. If the question is about structured/tabular data, relationships between entities, aggregations on relational data → route to "sql".
2. If the question is about documents, nested objects, flexible schemas, unstructured data → route to "mongo".
3. If ambiguous, default to "sql" as it is the more common database.
4. The user may explicitly mention which database to query. Respect their choice.

Respond with ONLY a JSON object in this exact format:
{"route": "sql", "reasoning": "brief explanation"}
or
{"route": "mongo", "reasoning": "brief explanation"}

Do not include any other text."""


def router_node(state: AgentState) -> dict:
    """
    LangGraph node: Routes the question to SQL or Mongo.
    1. Checks environment config to see if only one DB is available.
    2. Uses manual override if provided.
    3. Uses LLM routing if both DBs are available.
    4. Uses rule-based fallback.
    """
    question = state["question"]
    db_override = state.get("db_override")

    # 1. Environment Config Check (Shortcut)
    sql_url = os.getenv("SQL_DATABASE_URL", "")
    mongo_url = os.getenv("MONGO_URI", "")

    # Improved validation to exclude boilerplate/dummy values
    def is_valid_url(url, protocol):
        if not url or protocol not in url:
            return False
        # Blacklist common dummy/boilerplate values
        dummy_patterns = ["your_database", "your_collection", "user:password", "example.com"]
        if any(p in url for p in dummy_patterns):
            return False
        return True

    has_sql = is_valid_url(sql_url, "postgresql")
    has_mongo = is_valid_url(mongo_url, "mongodb")

    if has_sql and not has_mongo:
        logger.info("Router: Only SQL configured. Auto-routing to SQL.")
        return {
            "route": "sql",
            "route_reasoning": "Shortcut: Only SQL database is configured in the environment.",
        }
    
    if has_mongo and not has_sql:
        logger.info("Router: Only MongoDB configured. Auto-routing to Mongo.")
        return {
            "route": "mongo",
            "route_reasoning": "Shortcut: Only MongoDB is configured in the environment.",
        }
    
    if not has_sql and not has_mongo:
        logger.error("Router: No database URLs found in environment.")
        return {
            "error": "No databases configured. Please set SQL_DATABASE_URL or MONGO_URI in your .env file."
        }

    # 2. Manual override
    if db_override and db_override in ("sql", "mongo"):
        logger.info(f"Router: Using manual override → {db_override}")
        return {
            "route": db_override,
            "route_reasoning": f"User manually selected {db_override} database.",
        }

    # 3. LLM-based routing (primary - if both DBs available)
    try:
        model = os.getenv("LLM_MODEL", "gemini-2.5-flash")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0, max_output_tokens=150)

        messages = [
            SystemMessage(content=ROUTER_SYSTEM_PROMPT),
            HumanMessage(content=f"Question: {question}"),
        ]

        response = llm.invoke(messages)
        content = response.content.strip()

        # Parse response JSON
        json_match = re.search(r'\{[^}]+\}', content)
        if json_match:
            parsed = json.loads(json_match.group())
            route = parsed.get("route", "sql")
            reasoning = parsed.get("reasoning", "")

            if route not in ("sql", "mongo"):
                route = "sql"

            logger.info(f"Router (LLM): {route} — {reasoning}")
            return {"route": route, "route_reasoning": reasoning}

    except Exception as e:
        logger.warning(f"LLM router failed: {e}. Falling back to rule-based.")

    # 4. Rule-based fallback
    rule_route = rule_based_route(question)
    if rule_route:
        logger.info(f"Router (rule-based): {rule_route}")
        return {
            "route": rule_route,
            "route_reasoning": f"Routed by keyword analysis to {rule_route}.",
        }

    # 5. Default to SQL
    logger.info("Router: Defaulting to SQL.")
    return {
        "route": "sql",
        "route_reasoning": "No strong signal detected. Defaulting to SQL.",
    }
