"""
AskDB - MongoDB Workflow Nodes
LangGraph nodes for the MongoDB query pipeline.
"""

import os
import json
import re
import logging
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from graph.state import AgentState
from db.mongo_client import (
    list_collections as db_list_collections,
    sample_schema as db_sample_schema,
    execute_pipeline,
)
from utils.validators import validate_mongo
from utils.formatters import format_results_for_llm

logger = logging.getLogger(__name__)


def mongo_list_collections(state: AgentState) -> dict:
    """Node: List all collections in the MongoDB database."""
    try:
        collections = db_list_collections()
        logger.info(f"Mongo collections: {collections}")
        return {"mongo_collections": collections}
    except Exception as e:
        logger.error(f"Failed to list MongoDB collections: {e}")
        return {"error": f"Failed to connect to MongoDB: {str(e)}"}


def mongo_sample_schema(state: AgentState) -> dict:
    """Node: Sample documents to infer schema for all collections."""
    if state.get("error"):
        return {}

    collections = state.get("mongo_collections", [])
    if not collections:
        return {"error": "No collections found in the MongoDB database."}

    try:
        schema = db_sample_schema(collections)
        logger.info(f"Mongo schema sampled for {len(collections)} collections.")
        return {"mongo_schema": schema}
    except Exception as e:
        logger.error(f"Failed to sample MongoDB schema: {e}")
        return {"error": f"Failed to retrieve MongoDB schema: {str(e)}"}


def mongo_generate_query(state: AgentState) -> dict:
    """Node: Use LLM to generate a MongoDB aggregation pipeline."""
    if state.get("error"):
        return {}

    question = state["question"]
    schema = state.get("mongo_schema", "")

    system_prompt = f"""You are an expert MongoDB query generator.

Given the database schema (inferred from sample documents) and user question, generate a MongoDB aggregation pipeline.

Database Schema:
{schema}

Rules:
1. Generate ONLY aggregation pipelines as a JSON array.
2. Use ONLY these operators: $match, $group, $sort, $limit, $project, $count, $unwind, $skip, $lookup, $addFields, $replaceRoot, $facet, $bucket, $bucketAuto, $sortByCount.
3. NEVER use $merge, $out, $delete, $set, $unset, or any write operators.
4. Always include a $limit stage (max 50 documents).
5. Use field names exactly as shown in the schema.
6. Return ONLY the JSON array of the pipeline, no explanations or markdown.

Important: Also specify which collection to query. Format your response as:
{{"collection": "collection_name", "pipeline": [...]}}
"""

    try:
        model = os.getenv("LLM_MODEL", "gemini-2.5-flash")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0, max_output_tokens=800)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Question: {question}"),
        ]

        response = llm.invoke(messages)
        content = response.content.strip()

        # Clean up markdown code blocks if present
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        # Parse the response
        parsed = json.loads(content)

        if isinstance(parsed, dict):
            collection = parsed.get("collection", "")
            pipeline = parsed.get("pipeline", [])
        elif isinstance(parsed, list):
            # Fallback: pipeline only, use first collection
            collections = state.get("mongo_collections", [])
            collection = collections[0] if collections else ""
            pipeline = parsed
        else:
            return {"error": "LLM returned invalid query format."}

        query_str = json.dumps({"collection": collection, "pipeline": pipeline}, default=str)
        logger.info(f"Generated MongoDB query: {query_str}")
        return {"mongo_query": query_str}

    except Exception as e:
        logger.error(f"Failed to generate MongoDB query: {e}")
        return {"error": f"Failed to generate MongoDB query: {str(e)}"}


def mongo_validate_query(state: AgentState) -> dict:
    """Node: Validate the generated MongoDB pipeline for safety."""
    if state.get("error"):
        return {}

    query_str = state.get("mongo_query", "")
    try:
        parsed = json.loads(query_str)
        pipeline_str = json.dumps(parsed.get("pipeline", []))
    except (json.JSONDecodeError, AttributeError):
        pipeline_str = query_str

    is_valid, reason = validate_mongo(pipeline_str)

    if not is_valid:
        logger.warning(f"MongoDB validation failed: {reason}")
        return {"mongo_valid": False, "error": f"Unsafe query blocked: {reason}"}

    return {"mongo_valid": True}


def mongo_execute_query(state: AgentState) -> dict:
    """Node: Execute the validated MongoDB aggregation pipeline."""
    if state.get("error") or not state.get("mongo_valid"):
        return {}

    query_str = state.get("mongo_query", "")
    try:
        parsed = json.loads(query_str)
        collection = parsed.get("collection", "")
        pipeline = parsed.get("pipeline", [])

        if not collection:
            return {"error": "No collection specified for MongoDB query."}

        results = execute_pipeline(collection, pipeline, limit=50)
        logger.info(f"MongoDB execution returned {len(results)} documents.")
        return {"mongo_result": results}

    except Exception as e:
        logger.error(f"MongoDB execution failed: {e}")
        return {"error": f"MongoDB query execution failed: {str(e)}"}


def mongo_format_answer(state: AgentState) -> dict:
    """Node: Use LLM to format the raw MongoDB results into a human-readable answer."""
    query_str = state.get("mongo_query", "")

    # Build display query string
    try:
        parsed = json.loads(query_str)
        display_query = json.dumps(parsed.get("pipeline", []), indent=2, default=str)
        collection = parsed.get("collection", "")
        display_query = f"db.{collection}.aggregate({display_query})"
    except Exception:
        display_query = query_str

    if state.get("error"):
        return {
            "answer": f"I encountered an error: {state['error']}",
            "explanation": "The query could not be completed due to an error.",
            "source": "mongo",
            "generated_query": display_query,
        }

    question = state["question"]
    results = state.get("mongo_result", [])
    formatted_results = format_results_for_llm(results)

    system_prompt = """You are a helpful data analyst. Given the user's question, the MongoDB query executed, and the results, provide:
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

MongoDB Query: {display_query}

Results:
{formatted_results}"""),
        ]

        response = llm.invoke(messages)
        content = response.content.strip()

        # Parse JSON response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            parsed_resp = json.loads(json_match.group())
            return {
                "answer": parsed_resp.get("answer", content),
                "explanation": parsed_resp.get("explanation", ""),
                "source": "mongo",
                "generated_query": display_query,
            }
        else:
            return {
                "answer": content,
                "explanation": "Executed aggregation pipeline against MongoDB.",
                "source": "mongo",
                "generated_query": display_query,
            }

    except Exception as e:
        logger.error(f"Failed to format MongoDB answer: {e}")
        return {
            "answer": f"Query returned {len(results)} documents: {json.dumps(results[:5], default=str)}",
            "explanation": "Could not generate a natural language summary.",
            "source": "mongo",
            "generated_query": display_query,
        }
