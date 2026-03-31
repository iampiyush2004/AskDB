"""
AskDB - SQL Database Client
Manages PostgreSQL connections via SQLAlchemy.
"""

import os
import logging
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

_engine: Engine | None = None


def get_engine() -> Engine:
    """Get or create the SQLAlchemy engine (singleton)."""
    global _engine
    if _engine is None:
        url = os.getenv("SQL_DATABASE_URL")
        if not url:
            raise ValueError("SQL_DATABASE_URL environment variable is not set.")
        _engine = create_engine(
            url,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
            connect_args={"options": "-c statement_timeout=30000"},  # 30s timeout
        )
        logger.info("SQLAlchemy engine created successfully.")
    return _engine


def list_tables() -> list[str]:
    """List all table names in the connected PostgreSQL database."""
    engine = get_engine()
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    logger.info(f"Found {len(tables)} tables: {tables}")
    return tables


def get_table_schema(table_names: list[str]) -> str:
    """
    Get the schema (columns, types) for the given tables.
    Returns a formatted string for LLM context.
    """
    engine = get_engine()
    inspector = inspect(engine)
    schema_parts = []

    for table in table_names:
        columns = inspector.get_columns(table)
        pk = inspector.get_pk_constraint(table)
        fks = inspector.get_foreign_keys(table)

        col_lines = []
        for col in columns:
            nullable = "NULL" if col.get("nullable", True) else "NOT NULL"
            col_lines.append(f"    {col['name']} {col['type']} {nullable}")

        pk_cols = pk.get("constrained_columns", []) if pk else []
        pk_line = f"    PRIMARY KEY ({', '.join(pk_cols)})" if pk_cols else ""

        fk_lines = []
        for fk in fks:
            fk_lines.append(
                f"    FOREIGN KEY ({', '.join(fk['constrained_columns'])}) "
                f"REFERENCES {fk['referred_table']}({', '.join(fk['referred_columns'])})"
            )

        table_schema = f"TABLE {table} (\n"
        table_schema += ",\n".join(col_lines)
        if pk_line:
            table_schema += f",\n{pk_line}"
        for fk_line in fk_lines:
            table_schema += f",\n{fk_line}"
        table_schema += "\n)"
        schema_parts.append(table_schema)

    result = "\n\n".join(schema_parts)
    logger.debug(f"Schema retrieved for tables: {table_names}")
    return result


def execute_query(sql: str, limit: int = 50) -> list[dict]:
    """
    Execute a read-only SQL query and return results as list of dicts.
    Enforces row limit and timeout.
    """
    engine = get_engine()

    # Ensure LIMIT is applied
    sql_stripped = sql.strip().rstrip(";")
    if "LIMIT" not in sql_stripped.upper():
        sql_stripped += f" LIMIT {limit}"

    logger.info(f"Executing SQL: {sql_stripped}")

    with engine.connect() as conn:
        result = conn.execute(text(sql_stripped))
        columns = list(result.keys())
        rows = result.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        logger.info(f"SQL query returned {len(data)} rows.")
        return data
