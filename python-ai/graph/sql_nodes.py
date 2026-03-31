"""
AskDB - SQL Workflow Nodes
LangGraph nodes for the SQL (PostgreSQL) query pipeline.
"""

import os
import json
import logging
import re
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from graph.state import AgentState
from db.sql_client import list_tables as db_list_tables, get_table_schema, execute_query
from utils.validators import validate_sql
from utils.formatters import format_results_for_llm

logger = logging.getLogger(__name__)


def sql_list_tables(state: AgentState) -> dict:
    """Node: List all tables in the PostgreSQL database."""
    try:
        tables = db_list_tables()
        logger.info(f"SQL list_tables: {tables}")
        return {"sql_tables": tables}
    except Exception as e:
        logger.error(f"Failed to list SQL tables: {e}")
        return {"error": f"Failed to connect to SQL database: {str(e)}"}


def sql_get_schema(state: AgentState) -> dict:
    """Node: Get schema for all tables."""
    if state.get("error"):
        return {}

    tables = state.get("sql_tables", [])
    if not tables:
        return {"error": "No tables found in the SQL database."}

    try:
        schema = get_table_schema(tables)
        logger.info(f"SQL schema retrieved for {len(tables)} tables.")
        return {"sql_schema": schema}
    except Exception as e:
        logger.error(f"Failed to get SQL schema: {e}")
        return {"error": f"Failed to retrieve SQL schema: {str(e)}"}


def sql_generate_query(state: AgentState) -> dict:
    """Node: Use LLM to generate a SQL query from the question and schema."""
    if state.get("error"):
        return {}

    question = state["question"]
    schema = state.get("sql_schema", "")

    system_prompt = f"""You are an expert SQL query generator for PostgreSQL.

Given the database schema and user question, generate a precise, read-only SQL SELECT query.

Database Schema:
{schema}

Rules:
1. Generate ONLY SELECT queries.
2. NEVER use DELETE, DROP, UPDATE, INSERT, ALTER, or any destructive operations.
3. Always include a LIMIT clause (max 50 rows).
4. Use proper PostgreSQL syntax.
5. Use table and column names exactly as shown in the schema.
6. For ambiguous questions, make reasonable assumptions and explain in comments.
7. Return ONLY the SQL query, no explanations or markdown formatting.
"""

    try:
        model = os.getenv("LLM_MODEL", "gemini-2.5-flash")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0, max_output_tokens=500)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Question: {question}"),
        ]

        response = llm.invoke(messages)
        query = response.content.strip()

        # Clean up markdown code blocks if present
        if query.startswith("```sql"):
            query = query[6:]
        if query.startswith("```"):
            query = query[3:]
        if query.endswith("```"):
            query = query[:-3]
        query = query.strip()

        logger.info(f"Generated SQL query: {query}")
        return {"sql_query": query}

    except Exception as e:
        logger.error(f"Failed to generate SQL query: {e}")
        return {"error": f"Failed to generate SQL query: {str(e)}"}


def sql_validate_query(state: AgentState) -> dict:
    """Node: Validate the generated SQL query for safety."""
    if state.get("error"):
        return {}

    query = state.get("sql_query", "")
    is_valid, reason = validate_sql(query)

    if not is_valid:
        logger.warning(f"SQL validation failed: {reason}")
        return {"sql_valid": False, "error": f"Unsafe query blocked: {reason}"}

    return {"sql_valid": True}


def sql_execute_query(state: AgentState) -> dict:
    """Node: Execute the validated SQL query."""
    if state.get("error") or not state.get("sql_valid"):
        return {}

    query = state.get("sql_query", "")
    try:
        results = execute_query(query, limit=50)
        logger.info(f"SQL execution returned {len(results)} rows.")
        return {"sql_result": results}
    except Exception as e:
        logger.error(f"SQL execution failed: {e}")
        return {"error": f"Query execution failed: {str(e)}"}


def sql_format_answer(state: AgentState) -> dict:
    """Node: Use LLM to format the raw SQL results into a human-readable answer."""
    if state.get("error"):
        # Produce error answer
        return {
            "answer": f"I encountered an error: {state['error']}",
            "explanation": "The query could not be completed due to an error.",
            "source": "sql",
            "generated_query": state.get("sql_query", ""),
        }

    question = state["question"]
    query = state.get("sql_query", "")
    results = state.get("sql_result", [])

    formatted_results = format_results_for_llm(results)

    system_prompt = """You are a helpful data analyst. Given the user's question, the SQL query executed, and the results, provide:
1. A clear, human-readable answer to the question.
2. A brief explanation of the query and results.

Format your response as JSON:
{"answer": "your answer here", "explanation": "brief explanation of the query and how it answers the question"}

Be concise but complete. If there are no results, explain what that means.
"""

    try:
        model = os.getenv("LLM_MODEL", "gemini-2.5-flash")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0, max_output_tokens=800)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"""Question: {question}

SQL Query: {query}

Results:
{formatted_results}"""),
        ]

        response = llm.invoke(messages)
        content = response.content.strip()

        # Parse JSON response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            return {
                "answer": parsed.get("answer", content),
                "explanation": parsed.get("explanation", ""),
                "source": "sql",
                "generated_query": query,
            }
        else:
            return {
                "answer": content,
                "explanation": f"Executed SQL query against PostgreSQL database.",
                "source": "sql",
                "generated_query": query,
            }

    except Exception as e:
        logger.error(f"Failed to format SQL answer: {e}")
        # Return raw results as fallback
        return {
            "answer": f"Query returned {len(results)} results: {json.dumps(results[:5], default=str)}",
            "explanation": "Could not generate a natural language summary.",
            "source": "sql",
            "generated_query": query,
        }
