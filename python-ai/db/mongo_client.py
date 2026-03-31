"""
AskDB - MongoDB Client
Manages MongoDB connections via PyMongo.
"""

import os
import json
import logging
from pymongo import MongoClient
from pymongo.database import Database

logger = logging.getLogger(__name__)

_client: MongoClient | None = None
_db: Database | None = None


def get_database() -> Database:
    """Get or create the MongoDB database connection (singleton)."""
    global _client, _db
    if _db is None:
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        db_name = os.getenv("MONGO_DB_NAME")
        if not db_name:
            raise ValueError("MONGO_DB_NAME environment variable is not set.")

        _client = MongoClient(
            uri,
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
            socketTimeoutMS=30000,
        )
        _db = _client[db_name]
        # Test the connection
        _client.admin.command("ping")
        logger.info(f"Connected to MongoDB database: {db_name}")
    return _db


def list_collections() -> list[str]:
    """List all collection names in the connected MongoDB database."""
    db = get_database()
    collections = db.list_collection_names()
    logger.info(f"Found {len(collections)} collections: {collections}")
    return collections


def sample_schema(collection_names: list[str], sample_size: int = 5) -> str:
    """
    Infer schema by sampling documents from given collections.
    Returns a formatted string for LLM context.
    """
    db = get_database()
    schema_parts = []

    for coll_name in collection_names:
        collection = db[coll_name]
        sample_docs = list(collection.find().limit(sample_size))

        if not sample_docs:
            schema_parts.append(f"COLLECTION {coll_name}: (empty)")
            continue

        # Infer field types from sample
        field_types: dict[str, set[str]] = {}
        for doc in sample_docs:
            for key, value in doc.items():
                if key == "_id":
                    continue
                type_name = type(value).__name__
                if key not in field_types:
                    field_types[key] = set()
                field_types[key].add(type_name)

        field_lines = []
        for field, types in field_types.items():
            type_str = " | ".join(sorted(types))
            field_lines.append(f"    {field}: {type_str}")

        coll_schema = f"COLLECTION {coll_name} ({len(sample_docs)} sampled docs):\n"
        coll_schema += "\n".join(field_lines)

        # Include a sample document
        sample = sample_docs[0].copy()
        if "_id" in sample:
            sample["_id"] = str(sample["_id"])
        coll_schema += f"\n  Sample: {json.dumps(sample, default=str, indent=2)}"
        schema_parts.append(coll_schema)

    result = "\n\n".join(schema_parts)
    logger.debug(f"Schema sampled for collections: {collection_names}")
    return result


def execute_pipeline(collection_name: str, pipeline: list[dict], limit: int = 50) -> list[dict]:
    """
    Execute a MongoDB aggregation pipeline and return results.
    Enforces result limit and timeout.
    """
    db = get_database()
    collection = db[collection_name]

    # Add $limit to pipeline if not present
    has_limit = any("$limit" in stage for stage in pipeline)
    if not has_limit:
        pipeline.append({"$limit": limit})

    logger.info(f"Executing pipeline on '{collection_name}': {json.dumps(pipeline, default=str)}")

    cursor = collection.aggregate(pipeline, maxTimeMS=30000)
    results = []
    for doc in cursor:
        # Convert ObjectId to string for JSON serialization
        if "_id" in doc:
            doc["_id"] = str(doc["_id"])
        results.append(doc)

    logger.info(f"MongoDB pipeline returned {len(results)} documents.")
    return results
