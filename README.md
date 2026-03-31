# 🚀 AskDB — Production-Ready Multi-Database AI Agent

AskDB is a sophisticated AI agent that allows users to query relational (SQL) and document-based (NoSQL) databases using natural language. It leverages **Google Gemini 2.5 Flash**, **LangGraph**, and **Spring Boot** to provide safe, automated query routing, generation, and execution.

---

## 🏗️ Architecture Overview

The system is split into three main layers:
1.  **Frontend**: A modern, glassmorphism-themed dark UI built with Vanilla JS.
2.  **Spring Boot API (Gateway)**: A robust Java backend that manages request orchestration, retries, and unified JSON formatting.
3.  **Python AI Service (LangGraph Engine)**: The core "brain" of the application, using LangGraph to route queries, inspect database schemas, and generate safe code.

> [!TIP]
> For a deep dive into the internal logic, check out the **[Architecture Walkthrough](architecture_walkthrough.md)**.

---

## 📁 Project Structure

```text
AskDB/
├── python-ai/             # AI & Intelligence Layer (FastAPI)
│   ├── graph/             # LangGraph Orchestration logic
│   │   ├── router.py      # Dual-mode (LLM + Rules) routing
│   │   ├── sql_nodes.py   # SQL query lifecycle nodes
│   │   ├── mongo_nodes.py # Mongo aggregation lifecycle nodes
│   │   └── builder.py     # Graph construction
│   ├── db/                # Database connection singletons (SQLAlchemy, PyMongo)
│   ├── utils/             # Safety validators & formatters
│   └── main.py            # API entry point
│
├── springboot-api/        # Enterprise Gateway Layer
│   ├── src/main/java/     # Controllers (8080), Service retries, DTOs
│   └── pom.xml            # Maven config (Spring Boot 3.2.5)
│
└── frontend/              # Minimalistic Premium UI
    ├── index.html         # Centered glassmorphism layout
    ├── styles.css         # Modern dark theme (Indigo/Emerald accents)
    └── app.js             # API integration & local fallback logic
```

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Brain** | Google Gemini 2.5 Flash (LLM), LangGraph (Orchestration) |
| **Server** | Python (FastAPI), SQLAlchemy, PyMongo |
| **Gateway** | Java 17, Spring Boot 3.x, Spring Retry |
| **Databases** | PostgreSQL, MongoDB |
| **UI** | HTML5, CSS3 (Vanilla), JavaScript |

---

## 🔁 How It Works (The Cycle)

1.  **User Input**: "Show me users who joined in March."
2.  **Router Node**: Gemini decides if the data lives in SQL or Mongo.
3.  **Introspection**: The agent visits the database to check the current metadata (tables, types, collections).
4.  **Generation**: Gemini writes a read-only query based on the *actual* live schema.
5.  **Validation**: A custom validator blocks all destructive operations (e.g. DELETE, DROP).
6.  **Formatting**: The raw data is summarized by Gemini into a clean, human-readable sentence.

---

## ⚙️ Quick Start

### 1. Prerequisites
- Python 3.11+ & Java 17+
- Running instances of PostgreSQL and MongoDB
- Google Gemini API Key

### 2. Python AI Service
```bash
cd python-ai
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env # Update GOOGLE_API_KEY, DB URLs
python main.py
```

### 3. Spring Boot Backend
```bash
cd springboot-api
mvn spring-boot:run
```

### 4. Frontend
Simply open `frontend/index.html` in your browser. It points to `localhost:8080` by default.

---

## 🔒 Safety & Guardrails

- **Strictly Read-Only**: The agent only generates `SELECT` or `$match` queries.
- **Operator Whitelisting**: For NoSQL, only a specific subset of aggregation stages are allowed.
- **Row Limits**: All queries are automatically appended with a (max 50) limit to prevent data dumps.
- **Spring Retry**: Automatic exponential backoff if the AI service temporarily times out.
