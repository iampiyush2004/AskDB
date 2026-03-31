"""
AskDB - LangGraph Graph Builder
Constructs and compiles the multi-database agent graph.
"""

import logging
from langgraph.graph import StateGraph, END
from graph.state import AgentState
from graph.router import router_node
from graph.sql_nodes import (
    sql_list_tables,
    sql_get_schema,
    sql_generate_query,
    sql_validate_query,
    sql_execute_query,
    sql_format_answer,
)
from graph.mongo_nodes import (
    mongo_list_collections,
    mongo_sample_schema,
    mongo_generate_query,
    mongo_validate_query,
    mongo_execute_query,
    mongo_format_answer,
)

logger = logging.getLogger(__name__)


def route_decision(state: AgentState) -> str:
    """Conditional edge: decide which workflow to follow based on router output."""
    route = state.get("route", "sql")
    if route == "mongo":
        return "mongo_list_collections"
    return "sql_list_tables"


def build_graph() -> StateGraph:
    """
    Build and compile the LangGraph multi-database agent.

    Flow:
        router → (conditional) → sql_flow OR mongo_flow → END

    SQL Flow:
        sql_list_tables → sql_get_schema → sql_generate_query →
        sql_validate_query → sql_execute_query → sql_format_answer → END

    Mongo Flow:
        mongo_list_collections → mongo_sample_schema → mongo_generate_query →
        mongo_validate_query → mongo_execute_query → mongo_format_answer → END
    """
    graph = StateGraph(AgentState)

    # ──── Add nodes ─────────────────────────────────────────────────────────
    graph.add_node("router", router_node)

    # SQL workflow nodes
    graph.add_node("sql_list_tables", sql_list_tables)
    graph.add_node("sql_get_schema", sql_get_schema)
    graph.add_node("sql_generate_query", sql_generate_query)
    graph.add_node("sql_validate_query", sql_validate_query)
    graph.add_node("sql_execute_query", sql_execute_query)
    graph.add_node("sql_format_answer", sql_format_answer)

    # Mongo workflow nodes
    graph.add_node("mongo_list_collections", mongo_list_collections)
    graph.add_node("mongo_sample_schema", mongo_sample_schema)
    graph.add_node("mongo_generate_query", mongo_generate_query)
    graph.add_node("mongo_validate_query", mongo_validate_query)
    graph.add_node("mongo_execute_query", mongo_execute_query)
    graph.add_node("mongo_format_answer", mongo_format_answer)

    # ──── Set entry point ───────────────────────────────────────────────────
    graph.set_entry_point("router")

    # ──── Conditional routing ───────────────────────────────────────────────
    graph.add_conditional_edges(
        "router",
        route_decision,
        {
            "sql_list_tables": "sql_list_tables",
            "mongo_list_collections": "mongo_list_collections",
        },
    )

    # ──── SQL workflow edges ────────────────────────────────────────────────
    graph.add_edge("sql_list_tables", "sql_get_schema")
    graph.add_edge("sql_get_schema", "sql_generate_query")
    graph.add_edge("sql_generate_query", "sql_validate_query")
    graph.add_edge("sql_validate_query", "sql_execute_query")
    graph.add_edge("sql_execute_query", "sql_format_answer")
    graph.add_edge("sql_format_answer", END)

    # ──── Mongo workflow edges ──────────────────────────────────────────────
    graph.add_edge("mongo_list_collections", "mongo_sample_schema")
    graph.add_edge("mongo_sample_schema", "mongo_generate_query")
    graph.add_edge("mongo_generate_query", "mongo_validate_query")
    graph.add_edge("mongo_validate_query", "mongo_execute_query")
    graph.add_edge("mongo_execute_query", "mongo_format_answer")
    graph.add_edge("mongo_format_answer", END)

    # ──── Compile ───────────────────────────────────────────────────────────
    compiled = graph.compile()
    logger.info("LangGraph agent compiled successfully.")
    return compiled
