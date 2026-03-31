# AskDB System Architecture & LangGraph Workflow

This document provides a detailed breakdown of how the AskDB backend and LangGraph orchestration work together to process natural language queries.

---

## 🏗️ System Architecture

The project is built as a multi-layered distributed system to combine the robustness of Java/Spring Boot for API management with the flexibility of Python for AI and data processing.

```mermaid
graph TB
    subgraph Client Layer
        A[Vanilla JS Frontend]
    end

    subgraph API Gateway Layer (Java)
        B[Spring Boot REST Controller]
        C[AiService with Spring Retry]
    end

    subgraph AI Orchestration Layer (Python)
        D[FastAPI Endpoint]
        E[LangGraph Agent]
        F{Config-Aware Router}
        E1[Regex Validation]
    end

    subgraph Database Layer
        G[(PostgreSQL)]
        H[(MongoDB)]
    end

    A -->|POST /query| B
    B --> C
    C -->|HTTP/JSON| D
    D --> E
    E --> F
    F -->|Env: Only SQL| G
    F -->|Env: Only Mongo| H
    F -->|Env: Both - Gemini 2.5| E1
    E1 -->|Safe SQL| G
    E1 -->|Safe Pipeline| H
```

### 1. Spring Boot API Gateway
- **Gateway Role**: Acts as the primary entry point for the frontend. It handles CORS, authentication (expandable), and input validation.
- **Resilience**: Implements `@Retryable` logic. If the Python AI service is cold-booting or temporarily under heavy load, Spring Boot will retry the request with exponential backoff (1s, 2s, 4s).
- **Uniformity**: Standardizes the response format so the frontend doesn't need to know which database was actually queried.

### 2. Python AI Service (FastAPI)
- **Engine**: FastAPI provides a thin, high-performance wrapper around the LangGraph agent.
- **Statelessness**: Each request is treated as a unique state-snapshot for the graph, ensuring scalability.

---

## 🔁 LangGraph Workflow Detail

LangGraph is used to manage the "flow" of reasoning. Instead of a linear script, it uses a state-machine approach where each node modifies a shared `AgentState` object.

```mermaid
stateDiagram-v2
    [*] --> ConfigCheck
    
    state ConfigCheck <<choice>>
    ConfigCheck --> SQL_Workflow : Only SQL in .env
    ConfigCheck --> Mongo_Workflow : Only Mongo in .env
    ConfigCheck --> LLM_Router : Both present

    state LLM_Router <<choice>>
    LLM_Router --> SQL_Workflow : AI Decides SQL
    LLM_Router --> Mongo_Workflow : AI Decides Mongo

    state SQL_Workflow {
        list_tables --> get_schema
        get_schema --> generate_sql
        generate_sql --> validate_sql
        validate_sql --> execute_sql
        execute_sql --> format_answer_sql
    }

    state Mongo_Workflow {
        list_collections --> sample_docs
        sample_docs --> generate_mongo
        generate_mongo --> validate_mongo
        validate_mongo --> execute_mongo
        execute_mongo --> format_answer_mongo
    }

    format_answer_sql --> [*]
    format_answer_mongo --> [*]
```

### Key Workflow Steps:

1. **Routing Node**: 
   - **Optimization**: The agent first checks for `SQL_DATABASE_URL` and `MONGO_URI`. If only one is configured, it shortcuts directly to that database, saving latency and credits.
   - **Intelligence**: If both are present, Gemini 2.5 Flash classifies the question and provides a reason (e.g., "Structured user data usually resides in SQL").
   - **Fallback**: Uses a regex-based keyword matcher as a safety fallback for common DB terms.

2. **Database Introspection (Discovery)**:
   - **SQL**: Uses SQLAlchemy inspector to get table names and column definitions.
   - **Mongo**: Samples a few documents from collections to "guess" the schema (since MongoDB is schema-less). This context is critical for the LLM to write correct queries.

3. **Query Generation**:
   - The LLM receives the relevant schema context and the user question.
   - It is strictly instructed to generate ONLY read-only queries (SELECT in SQL, aggregation pipelines in Mongo).

4. **Safety Validation (The Guardrail)**:
   - **Before execution**, a dedicated validation node checks the query string.
   - **SQL**: Blocks keywords like `DROP`, `DELETE`, `UPDATE`, `INSERT`.
   - **Mongo**: Whitelists only safe aggregation stages (`$match`, `$group`, etc.).
   - If invalid, the graph skips execution and goes straight to a "Safe Error" state.

5. **Execution & Formatting**:
   - Results are limited to 50 rows/documents to prevent memory issues.
   - The final "Analysis" node takes the raw database JSON result and turns it back into natural language for the user.
