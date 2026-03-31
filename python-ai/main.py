"""
AskDB - Python AI Service Entry Point
FastAPI application serving the LangGraph multi-database agent.
"""

import os
import time
import logging
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional

from utils.logger import setup_logging
from graph.builder import build_graph
from utils.formatters import build_response, build_error_response

# ──── Load environment ──────────────────────────────────────────────────────
load_dotenv()
setup_logging(os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# ──── Global graph reference ────────────────────────────────────────────────
agent_graph = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the LangGraph agent on startup."""
    global agent_graph
    logger.info("Starting AskDB AI Service...")
    try:
        agent_graph = build_graph()
        logger.info("LangGraph agent initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        raise
    yield
    logger.info("Shutting down AskDB AI Service.")


# ──── FastAPI App ───────────────────────────────────────────────────────────
app = FastAPI(
    title="AskDB AI Service",
    description="Multi-database natural language query agent powered by LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──── Request / Response Models ─────────────────────────────────────────────
class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Natural language question")
    db_override: Optional[str] = Field(None, pattern="^(sql|mongo)$", description="Optional database override")


class QueryResponse(BaseModel):
    answer: str
    source: str
    query: str
    explanation: str
    error: Optional[str] = None
    latency_ms: Optional[int] = None


# ──── Endpoints ─────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "AskDB AI Service",
        "graph_loaded": agent_graph is not None,
    }


@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """
    Process a natural language question against SQL or MongoDB.
    Routes automatically or uses the provided db_override.
    """
    if agent_graph is None:
        raise HTTPException(status_code=503, detail="AI agent not initialized.")

    start_time = time.time()
    logger.info(f"Received query: '{request.question}' (db_override={request.db_override})")

    try:
        # Initialize state
        initial_state = {
            "question": request.question,
            "db_override": request.db_override,
            "route": None,
            "route_reasoning": None,
            "sql_tables": None,
            "sql_schema": None,
            "sql_query": None,
            "sql_valid": None,
            "sql_result": None,
            "mongo_collections": None,
            "mongo_schema": None,
            "mongo_query": None,
            "mongo_valid": None,
            "mongo_result": None,
            "answer": None,
            "explanation": None,
            "source": None,
            "generated_query": None,
            "error": None,
            "retry_count": 0,
        }

        # Execute the graph
        result = agent_graph.invoke(initial_state)

        latency_ms = int((time.time() - start_time) * 1000)
        logger.info(f"Query completed in {latency_ms}ms. Source: {result.get('source')}")

        # Build response
        if result.get("error") and not result.get("answer"):
            error_resp = build_error_response(result["error"])
            return QueryResponse(
                answer=error_resp["answer"],
                source=error_resp["source"],
                query=error_resp["query"],
                explanation=error_resp["explanation"],
                error=error_resp.get("error"),
                latency_ms=latency_ms,
            )

        return QueryResponse(
            answer=result.get("answer", "No answer generated."),
            source=result.get("source", "unknown"),
            query=result.get("generated_query") or "",
            explanation=result.get("explanation", ""),
            error=result.get("error"),
            latency_ms=latency_ms,
        )

    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        logger.error(f"Query processing failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal error processing query: {str(e)}",
        )


# ──── Main ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("AI_SERVICE_PORT", "8000"))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        log_level="info",
    )
