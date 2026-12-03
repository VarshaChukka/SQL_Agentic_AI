<p align="center"><img src="assets/sql-agent.svg" alt="SQL Agentic AI — Debug. Analyze. Optimize." width="100%" /></p>

<h1 align="center">Agentic AI System for SQL Query Debugging & Optimization</h1>
<p align="center"><b>Understand queries. Investigate bottlenecks. Generate intelligent rewrites.</b></p>
<p align="center">
<img src="https://img.shields.io/badge/React-6457C8?style=for-the-badge&logo=react&logoColor=white" alt="React" />
<img src="https://img.shields.io/badge/Node.js-536AC4?style=for-the-badge&logo=nodedotjs&logoColor=white" alt="Node.js" />
<img src="https://img.shields.io/badge/FastAPI-5268BE?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
<img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
<img src="https://img.shields.io/badge/LangGraph-7463C8?style=for-the-badge" alt="LangGraph" />
<img src="https://img.shields.io/badge/LangChain-7255B5?style=for-the-badge" alt="LangChain" />
<img src="https://img.shields.io/badge/Groq-9165C4?style=for-the-badge" alt="Groq" />
</p>
<p align="center"><a href="#overview">Overview</a> · <a href="#key-features">Features</a> · <a href="#system-architecture">Architecture</a> · <a href="#agent-workflow">Workflow</a> · <a href="#project-structure">Structure</a> · <a href="#getting-started">Setup</a></p>

## Overview

SQL queries can be syntactically valid yet inefficient. Identifying the cause requires understanding database schemas, execution plans, indexes and join strategies. This project combines database-aware tools with agentic AI to investigate SQL queries and generate actionable optimization suggestions.

LangGraph orchestrates autonomous Think → Act → Observe cycles, PostgreSQL schema introspection supplies live database context, and Groq through LangChain generates human-readable explanations and optimized query rewrites. The local project also contains a React dashboard and a Node.js backend alongside its Python services.

> **Repository status:** This README describes the newer local implementation reported by the developer. The public repository may still contain the earlier OpenEnv/SQLite evaluation version. The latest source code has not been reviewed for this documentation; architecture and UI descriptions are conceptual where indicated.

## Key features

| Capability | Description |
| --- | --- |
| Autonomous agent orchestration | LangGraph coordinates reasoning, tool actions and observations. |
| Multi-tool SQL debugging | Investigates query issues using database-aware analysis. |
| Live schema introspection | Reads PostgreSQL table structures before generating SQL. |
| Performance analysis | Investigates sequential scans, missing indexes and inefficient joins. |
| Intelligent query rewriting | Uses Groq via LangChain to generate optimized SQL alternatives. |
| Explainable recommendations | Produces human-readable explanations of identified issues and suggested changes. |
| Dashboard | Local frontend includes modules for editing queries, assistant interaction, execution plans, history and output tables. |

## System architecture

Logical component view based on the project description and local folder structure. Arrows represent conceptual information flow, not verified HTTP routes or service wiring.

```mermaid
flowchart TD
    U[Developer] --> UI[React dashboard]
    UI --> N[Node.js backend]
    UI --> F[FastAPI service]
    N -. Integration to verify .-> F
    F --> G[LangGraph agent]
    G --> T[Database-aware tools]
    T --> P[(PostgreSQL)]
    P --> T
    T --> G
    G <--> L[LangChain + Groq LLM]
    G --> R[SQL rewrite and explanation]
    R --> UI
    classDef blue fill:#E6EEFF,stroke:#6484CF,color:#25365D;
    classDef purple fill:#EEE5FF,stroke:#9274C8,color:#39255E;
    class U,UI,N,F,P blue;
    class G,T,L,R purple;
```

## Agent workflow

```mermaid
flowchart LR
    Q[SQL input] --> A[Think]
    A --> B[Act: select tool]
    B --> C[Observe results]
    C --> D{More analysis?}
    D -->|Yes| A
    D -->|No| E[Generate recommendation]
    classDef lavender fill:#EEE5FF,stroke:#9274C8,color:#39255E;
    class A,B,C,D,E lavender;
```

1. Receive a SQL query for investigation.
2. Reason about the query and select relevant analysis tools.
3. Inspect database schema and investigate performance bottlenecks.
4. Observe tool results and repeat analysis when necessary.
5. Generate an optimized query and explain the proposed changes.

## Application interface

The following interface areas are indicated by the local React component names; exact behavior and screenshots have not been verified.

| Component | Intended interface area |
| --- | --- |
| `EditorPanel.jsx` | SQL query editor |
| `AssistantPanel.jsx` | AI assistant and recommendations |
| `ExecutionPlan.jsx` | Execution plan display |
| `HistorySidebar.jsx` | Query history |
| `OutputTable.jsx` | Tabular query output |
| `Navbar.jsx` | Application navigation |
| `Dashboard.jsx` | Main workspace |

## SQL optimization example

Illustrative PostgreSQL example, not a recorded application result:

```sql
EXPLAIN SELECT * FROM orders WHERE customer_id = 42;
```

A sequential scan on a large table may suggest investigating an index on `customer_id`. If the workload, selectivity and existing indexes justify it, a candidate is:

```sql
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
```

A narrower projection can also reduce unnecessary data retrieval when only specific fields are needed:

```sql
SELECT order_id, customer_id FROM orders WHERE customer_id = 42;
```

The projection changes the output columns and is appropriate only when those columns satisfy the caller's requirements. An index is not always beneficial: validate execution plans and workload costs before applying schema changes. No measured speedup is claimed.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, JavaScript, CSS, Tailwind CSS configuration |
| Backend | Python, FastAPI, Node.js |
| Agent orchestration | LangGraph |
| LLM integration | LangChain, Groq |
| Database | PostgreSQL |
| Supporting configuration | Docker, OpenEnv configuration, Python packaging |

## Project structure

Local folder structure (selected files; generated dependencies and caches omitted):

```text
SQL_Agentic_AI/
├── app/
│   ├── agent.py
│   ├── env.py
│   ├── grader.py
│   ├── main.py
│   ├── memory.py
│   ├── models.py
│   ├── planner.py
│   └── tasks.py
├── backend/
│   ├── server.js
│   ├── package.json
│   └── package-lock.json
├── baseline/
│   └── run_agent.py
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AssistantPanel.jsx
│   │   │   ├── EditorPanel.jsx
│   │   │   ├── ExecutionPlan.jsx
│   │   │   ├── HistorySidebar.jsx
│   │   │   ├── Navbar.jsx
│   │   │   └── OutputTable.jsx
│   │   ├── pages/
│   │   │   └── Dashboard.jsx
│   │   ├── api.js
│   │   ├── App.js
│   │   ├── App.css
│   │   ├── App.test.js
│   │   ├── index.js
│   │   └── index.css
│   ├── package.json
│   ├── package-lock.json
│   ├── postcss.config.js
│   └── tailwind.config.js
├── server/
│   └── app.py
├── Dockerfile
├── inference.py
├── openenv.yaml
├── pyproject.toml
├── requirements.txt
├── test_all.py
├── uv.lock
└── README.md
```

## Getting started

Use the updated local source or synchronize the repository before following this setup guidance. Exact runtime versions, service ports, startup scripts and environment variable names must be checked against the updated code.

Prerequisites: Python, Node.js/npm, a PostgreSQL instance and Groq API credentials.

From the project root, create a Python virtual environment and install dependencies if `requirements.txt` is current:

```bash
python -m venv venv
```

Windows CMD: `venv\Scripts\activate`  
macOS/Linux: `source venv/bin/activate`

```bash
python -m pip install -r requirements.txt
```

Install JavaScript dependencies:

```bash
cd backend
npm ci
cd ../frontend
npm ci
```

Inspect each `package.json` using `npm run` to identify the supported startup scripts. Check `app/main.py` and `server/app.py` for the correct Python entry point. Configure the database connection and Groq credentials using the environment variable names defined by the application. Keep secrets out of version control.

## Validation and limitations

The local structure contains `test_all.py`, `baseline/run_agent.py` and `frontend/src/App.test.js`. Their current coverage and results have not been verified. Recommended validation includes SQL correctness, equivalence of rewrites, execution-plan comparison, invalid-query handling and end-to-end UI integration. Use a least-privilege database account and review generated SQL before executing it against production data.

---
<p align="center"><b>SQL Agentic AI</b> · Database-aware reasoning and intelligent query optimization</p>
<p align="center"><a href="https://github.com/VarshaChukka">GitHub profile</a></p>
