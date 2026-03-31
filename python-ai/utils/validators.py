"""
AskDB - Query Validators
Safety validation for SQL and MongoDB queries.
"""

import re
import json
import logging

logger = logging.getLogger(__name__)

# ─── SQL Validation ───────────────────────────────────────────────────────────

# Blocked SQL keywords (destructive operations)
SQL_BLOCKED_KEYWORDS = [
    r"\bDELETE\b",
    r"\bDROP\b",
    r"\bUPDATE\b",
    r"\bINSERT\b",
    r"\bALTER\b",
    r"\bTRUNCATE\b",
    r"\bCREATE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bEXEC\b",
    r"\bEXECUTE\b",
    r"\bMERGE\b",
    r"\bCALL\b",
    r"\bINTO\b\s+\bOUTFILE\b",
    r"\bLOAD\b\s+\bDATA\b",
    r"--",              # SQL comments (potential injection)
    r"/\*",             # Block comments
    r"\bUNION\b.*\bSELECT\b",  # UNION-based injection
]


def validate_sql(query: str) -> tuple[bool, str]:
    """
    Validate a SQL query for safety.
    Returns (is_valid, reason).
    """
    if not query or not query.strip():
        return False, "Query is empty."

    query_upper = query.upper().strip()

    # Must start with SELECT or WITH
    if not (query_upper.startswith("SELECT") or query_upper.startswith("WITH")):
        return False, "Only SELECT queries are allowed. Query must start with SELECT or WITH."

    # Check for blocked keywords
    for pattern in SQL_BLOCKED_KEYWORDS:
        if re.search(pattern, query_upper):
            keyword = re.search(pattern, query_upper).group()
            reason = f"Blocked operation detected: '{keyword}'. Only read-only queries are allowed."
            logger.warning(f"SQL validation failed: {reason}")
            return False, reason

    # Check for multiple statements (semicolons)
    # Remove string literals first to avoid false positives
    cleaned = re.sub(r"'[^']*'", "", query)
    if ";" in cleaned:
        return False, "Multiple statements detected. Only single queries are allowed."

    logger.info("SQL query passed validation.")
    return True, "Valid"


# ─── MongoDB Validation ──────────────────────────────────────────────────────

# Allowed MongoDB aggregation operators (whitelist)
MONGO_ALLOWED_OPERATORS = {
    "$match",
    "$group",
    "$sort",
    "$limit",
    "$project",
    "$count",
    "$unwind",
    "$skip",
    "$lookup",
    "$addFields",
    "$replaceRoot",
    "$facet",
    "$bucket",
    "$bucketAuto",
    "$sortByCount",
}

# Explicitly blocked operators
MONGO_BLOCKED_OPERATORS = {
    "$merge",
    "$out",
    "$delete",
    "$remove",
    "$set",       # Can modify documents
    "$unset",     # Can remove fields
    "$replaceWith",
    "$unionWith",
    "$collStats",
    "$indexStats",
    "$currentOp",
    "$listSessions",
}


def validate_mongo(query_str: str) -> tuple[bool, str]:
    """
    Validate a MongoDB aggregation pipeline for safety.
    Input is a JSON string of the pipeline (list of stage dicts).
    Returns (is_valid, reason).
    """
    if not query_str or not query_str.strip():
        return False, "Query is empty."

    try:
        pipeline = json.loads(query_str)
    except json.JSONDecodeError as e:
        return False, f"Invalid JSON format: {str(e)}"

    if not isinstance(pipeline, list):
        return False, "Pipeline must be a JSON array of stages."

    if len(pipeline) == 0:
        return False, "Pipeline is empty."

    if len(pipeline) > 10:
        return False, "Pipeline has too many stages (max 10)."

    # Extract all operators used
    def extract_operators(obj, operators: set):
        """Recursively extract all keys starting with $ from a nested structure."""
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key.startswith("$"):
                    operators.add(key)
                extract_operators(value, operators)
        elif isinstance(obj, list):
            for item in obj:
                extract_operators(item, operators)

    all_operators = set()
    stage_operators = []

    for stage in pipeline:
        if not isinstance(stage, dict):
            return False, "Each pipeline stage must be a JSON object."

        stage_keys = [k for k in stage.keys() if k.startswith("$")]
        if not stage_keys:
            return False, "Each pipeline stage must have an operator key starting with '$'."

        stage_op = stage_keys[0]
        stage_operators.append(stage_op)
        extract_operators(stage, all_operators)

    # Check for blocked operators
    blocked_found = all_operators.intersection(MONGO_BLOCKED_OPERATORS)
    if blocked_found:
        reason = f"Blocked operators detected: {', '.join(blocked_found)}. Only read operations are allowed."
        logger.warning(f"MongoDB validation failed: {reason}")
        return False, reason

    # Check stage operators are in whitelist
    for op in stage_operators:
        if op not in MONGO_ALLOWED_OPERATORS:
            return False, f"Stage operator '{op}' is not allowed. Allowed: {', '.join(sorted(MONGO_ALLOWED_OPERATORS))}"

    logger.info("MongoDB pipeline passed validation.")
    return True, "Valid"
