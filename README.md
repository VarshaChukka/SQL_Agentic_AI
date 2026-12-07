<p align="center">
  <img src="assets/sql-agent.svg" alt="SQL Agentic AI — Debug. Analyze. Optimize." width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB" alt="React" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white" alt="Vite" />
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/LangGraph-6B5BD2?style=for-the-badge" alt="LangGraph" />
  <img src="https://img.shields.io/badge/Groq-F55036?style=for-the-badge" alt="Groq" />
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#agent-workflow">Agent workflow</a> ·
  <a href="#project-structure">Structure</a> ·
  <a href="#getting-started">Setup</a> ·
  <a href="#api-reference">API</a>
</p>

---

## Overview

<p align="center"><img src="assets/overview.svg" alt="Project overview" width="100%" /></p>

**SQL Agentic AI** is a full-stack SQL workbench that combines a browser-based query editor with an AI assistant for understanding, debugging, and improving PostgreSQL queries.

Write SQL directly or describe what you need in natural language. The application can execute queries, inspect `EXPLAIN ANALYZE` output, and use a LangGraph agent with database tools to investigate issues and produce explanations or SQL suggestions.

The interface is built with React and Vite. A FastAPI backend connects to PostgreSQL and the Groq-hosted Llama model.

## Features

<p align="center"><img src="assets/features.svg" alt="Key features" width="100%" /></p>

| Feature | What it does |
| --- | --- |
| SQL editor | Write and edit SQL in a Monaco-based editor. |
| Query execution | Run SQL against the connected PostgreSQL database and view tabular results. |
| Debug mode | Ask the agent to investigate a query, identify errors, and suggest a corrected version. |
| Optimize mode | Ask the agent to inspect query performance and recommend possible improvements. |
| Explain mode | Get a natural-language explanation of what a SQL query does. |
| Natural language to SQL | Describe a data question in plain English and ask the agent to produce SQL. |
| Execution plan viewer | Display PostgreSQL `EXPLAIN ANALYZE` output in a visual plan view. |
| Agent tool use | LangGraph can call tools for query execution, safety checks, schema lookup, plan analysis, and index lookup. |
| AI report and chat | View structured agent reports or use the separate conversational SQL assistant. |
| Query history | Revisit recent queries; history is stored in the browser's local storage. |

## Technology stack

<p align="center"><img src="assets/stack.svg" alt="Technology stack" width="100%" /></p>

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, Vite 8, Tailwind CSS |
| Editor and UI | Monaco Editor, React Resizable Panels, Lucide React |
| API client | Axios |
| Backend | Python, FastAPI, Uvicorn |
| Agent orchestration | LangGraph, LangChain |
| Language model | Groq API — `llama-3.3-70b-versatile` |
| Database | PostgreSQL, asyncpg |
| Configuration | Pydantic Settings, environment variables |

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Application architecture" width="100%" /></p>

The frontend sends HTTP requests through the API client to FastAPI. The backend routes requests to the PostgreSQL service or the LangGraph agent, depending on the selected workflow.

The agent can reason over tool results and call database-aware tools. Groq provides the language model used for agent reasoning and conversational responses.

```mermaid
flowchart LR
    U[User] --> UI[React + Vite UI]
    UI --> API[Axios API client]
    API --> F[FastAPI routes]
    F --> DB[PostgreSQL service]
    F --> AG[LangGraph agent]
    F --> CHAT[Chat endpoint]
    AG --> TOOLS[Agent tools]
    TOOLS --> DB
    TOOLS --> SCHEMA[Schema and index utilities]
    AG <--> LLM[Groq Llama model]
    DB <--> PG[(PostgreSQL)]
    F --> UI
    AG --> UI
    CHAT <--> LLM
```

## Agent workflow

<p align="center"><img src="assets/workflow.svg" alt="Agent workflow" width="100%" /></p>

1. **Receive the task** — the user submits SQL or a natural-language request and selects a mode.
2. **Reason** — the LangGraph agent interprets the task and decides which tools are relevant.
3. **Use tools** — depending on the task, it can check query safety, inspect schema, execute SQL, analyze an execution plan, or inspect indexes.
4. **Observe** — tool results are returned to the agent for further reasoning.
5. **Respond** — the agent returns a report and, where applicable, a final SQL suggestion.

The conversational Chat panel uses a separate request/response endpoint. It is intended for SQL questions and explanations; it does not run the LangGraph tool-calling workflow.

## Application interface

<p align="center"><img src="assets/interface.svg" alt="Application interface layout" width="100%" /></p>

The main workspace is organized into:

- **Editor:** SQL or natural-language input, with Query, Debug, Optimize, Explain, and NL-to-SQL modes.
- **History sidebar:** recent queries and their status.
- **AI panel:** agent progress, tool steps, and the generated report.
- **Chat panel:** conversational help about SQL and database concepts.
- **Results panel:** query output and execution-plan tabs.

The illustration is a layout overview, not a screenshot of a running application.

## Example: investigating a query

<p align="center"><img src="assets/example.svg" alt="SQL optimization example" width="100%" /></p>

For example, start with a query that filters orders by customer:

```sql
SELECT *
FROM orders
WHERE customer_id = 42;
```

You can inspect its execution plan using PostgreSQL:

```sql
EXPLAIN ANALYZE
SELECT *
FROM orders
WHERE customer_id = 42;
```

If the plan shows an expensive sequential scan, the agent may suggest checking whether an appropriate index exists. A possible index to evaluate is:

```sql
CREATE INDEX idx_orders_customer_id
ON orders(customer_id);
```

An index is a recommendation, not an automatic optimization guarantee. Its value depends on table size, selectivity, write workload, and existing indexes. Compare execution plans and test changes against representative data before applying them.

## Project structure

<p align="center"><img src="assets/structure.svg" alt="Project structure" width="100%" /></p>

```text
SQL_Agentic_AI/
├── backend/
│   ├── agent/
│   │   ├── graph.py          # LangGraph workflow
│   │   ├── nodes.py          # LLM reasoning and tool routing
│   │   ├── state.py           # Agent state definition
│   │   └── tools.py           # SQL, schema, plan and safety tools
│   ├── middleware/
│   │   └── safety.py          # Request-level SQL safety checks
│   ├── routes/
│   │   ├── agent.py           # POST /api/agent/run
│   │   ├── chat.py            # POST /api/chat/send
│   │   └── query.py           # Query, explain, schema and analysis routes
│   ├── services/
│   │   ├── db.py              # PostgreSQL pool and query execution
│   │   └── schema.py          # Schema and index introspection
│   ├── config.py              # Environment-backed settings
│   ├── main.py                # FastAPI application entry point
│   ├── requirements.txt
│   └── setup_db.sql           # Sample PostgreSQL schema and data
├── frontend/
│   ├── public/
│   └── src/
│       ├── api/
│       │   └── client.js      # Backend API client
│       ├── components/
│       │   ├── AIPanel.jsx
│       │   ├── BottomPanel.jsx
│       │   ├── ChatPanel.jsx
│       │   ├── EditorPanel.jsx
│       │   ├── Sidebar.jsx
│       │   └── TopBar.jsx
│       ├── store/
│       │   └── useAppState.js # UI state and query history
│       ├── App.jsx
│       ├── index.css
│       └── main.jsx
├── .gitignore
├── PROJECT_REPORT.md
└── README.md
```

## Getting started

<p align="center">
  <img src="https://raw.githubusercontent.com/VarshaChukka/SQL_Agentic_AI/main/assets/setup.svg" alt="Getting started" width="100%" />
</p>

### Prerequisites

- Python 3.10+
- Node.js version supported by Vite 8 (20.19+ or 22.12+)
- PostgreSQL
- A Groq API key

### 1. Clone the repository

```bash
git clone https://github.com/VarshaChukka/SQL_Agentic_AI.git
cd SQL_Agentic_AI
```

### 2. Configure the backend environment

Create a file named `backend/.env`:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=sql_ai_agent
DB_USER=postgres
DB_PASSWORD=your_postgres_password

GROQ_API_KEY=your_groq_api_key

FRONTEND_URL=http://localhost:5173
MAX_RESULT_ROWS=500
QUERY_TIMEOUT_SECONDS=15
AGENT_MAX_ITERATIONS=10
ALLOW_DESTRUCTIVE_QUERIES=false
```

Keep this file private. Do not commit API keys or database passwords.

### 3. Create the database and load sample data

Create the PostgreSQL database:

```bash
psql -U postgres -c "CREATE DATABASE sql_ai_agent;"
```

Load the sample tables and data:

```bash
psql -U postgres -d sql_ai_agent -f backend/setup_db.sql
```

The SQL setup script creates sample `users`, `products`, `orders`, and `order_items` tables.

### 4. Install and start the backend

From the repository root:

```bash
python -m venv .venv
```

Activate the environment.

**Windows (Command Prompt):**
```bat
.venv\Scripts\activate
```

**macOS / Linux:**
```bash
source .venv/bin/activate
```

Install Python dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

Start FastAPI from the `backend` directory:

```bash
cd backend
uvicorn main:app --reload --port 8000
```

The backend checks the PostgreSQL connection during startup. Once it starts, the health endpoint is available at `http://localhost:8000/health`, and the interactive API docs are at `http://localhost:8000/docs`.

### 5. Install and start the frontend

Open a second terminal from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite URL shown in the terminal (by default, `http://localhost:5173`).

The frontend uses `http://localhost:8000` as its default API URL. To use a different backend URL, create `frontend/.env` and set:

```env
VITE_API_URL=http://localhost:8000
```

If the frontend is served from a different origin, update `FRONTEND_URL` in `backend/.env` to match it.

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/query/run` | Execute a SQL query and return rows and columns. |
| `POST` | `/api/query/explain` | Return a PostgreSQL `EXPLAIN ANALYZE` plan. |
| `GET` | `/api/query/schema` | Retrieve database schema information; optionally pass `?table=table_name`. |
| `POST` | `/api/query/analyze` | Generate an AI summary and performance notes for a query. |
| `POST` | `/api/agent/run` | Run the LangGraph agent in the requested mode. |
| `POST` | `/api/chat/send` | Send a conversational message to the SQL assistant. |
| `GET` | `/health` | Check backend and database connectivity. |

## Safety and current limitations

- Destructive SQL keywords such as `DROP`, `DELETE`, `TRUNCATE`, `ALTER`, `UPDATE`, and `INSERT` are blocked by default in the query safety checks. `ALLOW_DESTRUCTIVE_QUERIES` defaults to `false`. The current keyword-based checks are a basic safeguard, **not a substitute for database permissions or a security boundary**.
- Use a least-privilege PostgreSQL account, review AI-generated SQL, and test against a development database before using it with important data.
- `EXPLAIN ANALYZE` executes the query while collecting runtime measurements. Use it carefully, even when investigating a read query.
- The current backend is request/response based; a streaming API is not included.
- Query history is stored in browser local storage. Chat messages are held in the current frontend session and are not persisted as long-term conversation memory.
- **Known schema-introspection issue:** `backend/services/schema.py` currently imports the database `pool` directly before the pool is initialized. This can leave the imported reference as `None`, causing schema and index lookups to fail. Update the service to read the current pool from the database module before relying on these features.

## Validation

The frontend provides these package scripts:

```bash
cd frontend
npm run lint
npm run build
```

Backend integration should be checked with a running PostgreSQL instance and a valid Groq API key. Test query execution, agent tool calls, execution-plan rendering, and error handling with a development database.

---

<p align="center">
  <b>SQL Agentic AI</b><br />
  Database-aware reasoning for debugging, understanding, and optimizing SQL.
</p>
<p align="center">
  <a href="https://github.com/VarshaChukka">GitHub Profile</a>
</p>
