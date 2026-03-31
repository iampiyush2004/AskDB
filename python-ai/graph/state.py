"""
AskDB - Graph State Definition
Defines the shared state that flows through the LangGraph nodes.
"""

from typing import TypedDict, Optional, Any


class AgentState(TypedDict):
    """Shared state for the LangGraph multi-database agent."""

    # User input
    question: str

    # Optional manual database selection override ("sql", "mongo", or None)
    db_override: Optional[str]

    # Router output
    route: Optional[str]  # "sql" | "mongo"
    route_reasoning: Optional[str]

    # SQL-specific state
    sql_tables: Optional[list[str]]
    sql_schema: Optional[str]
    sql_query: Optional[str]
    sql_valid: Optional[bool]
    sql_result: Optional[Any]

    # Mongo-specific state
    mongo_collections: Optional[list[str]]
    mongo_schema: Optional[str]
    mongo_query: Optional[str]  # JSON string of aggregation pipeline
    mongo_valid: Optional[bool]
    mongo_result: Optional[Any]

    # Final output
    answer: Optional[str]
    explanation: Optional[str]
    source: Optional[str]  # "sql" | "mongo"
    generated_query: Optional[str]

    # Error handling
    error: Optional[str]
    retry_count: int
