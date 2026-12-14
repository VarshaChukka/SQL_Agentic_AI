# PROJECT REPORT

> **Phase 1 verification, 11 December 2026.** The original audit and estimates are retained below as historical context. The dated findings in sections 14, 15 and 30 describe the current implementation and supersede earlier statements about pool access, SQL safety, missing tests and history restoration.

## 1. Project Overview

This project is a full-stack SQL assistant for querying, debugging, explaining, and optimizing PostgreSQL queries with an agentic AI layer. The user interface is a React + Vite application with a Monaco editor, query results pane, execution plan viewer, AI report panel, chat panel, and local query history. The backend is FastAPI with async PostgreSQL access through `asyncpg`, and the AI layer is built on LangGraph with a Groq-hosted LLM.

Recent updates added a dedicated conversational chat route, a direct query analysis route, cleaner SQL execution handling, and a fixed history restore flow. The frontend now uses those routes directly and no longer carries the old streaming helper path.

The overall architecture is split into three main flows:

1. Direct query execution and EXPLAIN analysis for manual SQL.
2. Agentic analysis for query debugging, optimization, explainability, and NL-to-SQL conversion.
3. Local UI state and history restoration on the frontend.

The codebase is intentionally modular: backend concerns are divided into routes, services, middleware, and agent logic; frontend concerns are separated into reusable panels plus a small global store. The main design goal is an interactive SQL workbench that can both execute SQL and reason about it.

### Core Technologies

| Layer    | Stack                                                                                   |
| -------- | --------------------------------------------------------------------------------------- |
| Frontend | React 19, Vite, Tailwind CSS, Monaco Editor, `react-markdown`, `react-resizable-panels` |
| Backend  | FastAPI, `asyncpg`, `sqlalchemy` asyncio support, `pydantic`, `pydantic-settings`       |
| AI       | LangGraph, LangChain, `langchain-groq`                                                  |
| Database | PostgreSQL                                                                              |
| Tooling  | ESLint, Vite config, Tailwind/PostCSS config                                            |

### Overall Design

```mermaid
flowchart LR
  U[User] --> F[React UI]
  F --> A[API client]
  A --> B[FastAPI routes]
  B --> S[Safety middleware]
  B --> D[DB service]
  B --> G[LangGraph agent]
  G --> T[Agent tools]
  T --> D
  T --> SC[Schema service]
  G --> L[Groq LLM]
  D --> P[(PostgreSQL)]
  G --> R[Agent report]
  R --> F
  D --> Q[Query results / EXPLAIN]
  Q --> F
```

The app is primarily request/response driven today. The frontend no longer contains the old streaming helper, and the backend still does not expose a streaming endpoint.

## 2. Current Completion Status

### Completion Estimate

| Area           | Estimate | Why                                                                                                                                                                                                                                |
| -------------- | -------: | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend       |      93% | The UI shell, editor, results, execution plan, history, AI panels, and chat flow are implemented and build successfully. Persistent chat memory is still missing, but the previous restore bug is fixed.                           |
| Backend        |      82% | Core endpoints, DB pooling, safety checks, LangGraph integration, query analysis, and a dedicated chat route now exist. The schema service still has a critical stale-pool bug, and streaming remains absent.                      |
| Database       |      90% | A complete sample schema and data seed exist, plus schema/index introspection logic. There is no migration layer or real production schema management.                                                                             |
| AI Agent       |      82% | LangGraph loop, tools, and prompt are implemented. The agent is still constrained by the schema-service bug, but the app now also has a conversational chat route and query-level analysis path.                                   |
| Streaming      |      10% | The old frontend streaming client path is gone, and there is still no backend streaming route. Streaming remains unimplemented rather than partially functional.                                                                   |
| Execution Plan |      65% | EXPLAIN ANALYZE is implemented and visualized, and Query mode now automatically pairs execution with analysis. Dedicated optimization workflow beyond prompt logic is still limited.                                               |
| Testing        |      20% | I confirmed a frontend production build and backend startup path, but there are no visible automated tests in the repo.                                                                                                            |
| Overall        |      79% | The app is structurally solid and noticeably closer to a usable MVP, with chat, query analysis, and history improvements reducing friction. The main remaining gaps are broken schema introspection and missing streaming support. |

## 3. Folder Structure

| Folder                     | Purpose                                                                                                  |
| -------------------------- | -------------------------------------------------------------------------------------------------------- |
| `backend/`                 | FastAPI application, PostgreSQL access, safety middleware, LangGraph agent, and SQL execution endpoints. |
| `backend/routes/`          | HTTP endpoints for manual SQL, EXPLAIN, schema inspection, and agent runs.                               |
| `backend/services/`        | Database pool management and schema/index introspection utilities.                                       |
| `backend/agent/`           | LangGraph state, tools, nodes, and graph wiring.                                                         |
| `backend/middleware/`      | Request-layer SQL safety checks.                                                                         |
| `frontend/`                | Vite React app, UI, state store, API client, styling, and static assets.                                 |
| `frontend/src/components/` | UI panels: top bar, sidebar, editor, AI report, chat, and result/output panes.                           |
| `frontend/src/store/`      | Global reducer-based state for editor, query results, agent output, and history.                         |
| `frontend/src/api/`        | Axios/fetch API wrapper for backend interaction.                                                         |
| `frontend/src/assets/`     | Static assets and illustration used by the UI.                                                           |
| `frontend/public/`         | Public SVG assets served by Vite.                                                                        |
| `.vscode/`                 | Workspace editor settings.                                                                               |

## 4. File-by-File Analysis

### Backend and Root Files

| File                       | Purpose / Responsibilities                                           | Main Functions                                   | Dependencies                                           | Called By / Calls                                               | Status                                                                                                      | Potential Problems                                                                                 | Future Improvements                                                                          |
| -------------------------- | -------------------------------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------ | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `README.md`                | Project overview, setup, architecture summary, and endpoint listing. | Documentation only.                              | None at runtime.                                       | Read by developers; mirrors implementation at a high level.     | Mostly accurate but now incomplete because streaming is not implemented and schema access has a hidden bug. | Claims or implies complete agent tool flow without calling out the schema pool issue.              | Keep synchronized with real behavior; add note about missing streaming route.                |
| `backend/main.py`          | FastAPI entrypoint, lifecycle, CORS, routers, health endpoint.       | `lifespan()`, `health()`.                        | `config`, `services.db`, `middleware.safety`, routers. | Called by Uvicorn; calls DB init/test/close and router modules. | Working.                                                                                                    | CORS is tied to one origin; if frontend origin changes, requests can fail.                         | Externalize more deployment settings; add startup health logging around schema availability. |
| `backend/config.py`        | Environment-backed application settings.                             | `Settings`, `get_settings()`, `db_url` property. | `pydantic-settings`, env vars.                         | Imported by almost every backend module.                        | Working.                                                                                                    | No `.env.example` exists, so onboarding is manual.                                                 | Add documented env template outside this audit scope.                                        |
| `backend/requirements.txt` | Backend dependency lock list.                                        | N/A.                                             | Python packages.                                       | Used during backend install.                                    | Working.                                                                                                    | Versions are pinned but there is no lock audit or compatibility matrix.                            | Consider periodic dependency review.                                                         |
| `backend/setup_db.sql`     | Seed schema and demo data for PostgreSQL.                            | N/A.                                             | PostgreSQL DDL/DML.                                    | Run manually by developers.                                     | Working for sample data setup.                                                                              | No migrations, no indexes beyond primary keys and unique email; real data volumes may need tuning. | Add migration workflow and production schema management.                                     |

### Backend Routes / Services / Agent

| File                           | Purpose / Responsibilities                                          | Main Functions                                                                                                                        | Dependencies                                       | Called By / Calls                                                                   | Status                                      | Potential Problems                                                                                                                                                                                     | Future Improvements                                                                          |
| ------------------------------ | ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| `backend/routes/query.py`      | Manual SQL execution, EXPLAIN, schema endpoint, and query analysis. | `run_query()`, `explain_query()`, `get_schema()`, `analyze_query()`.                                                                  | `services.db`, `services.schema`, `ChatGroq`.      | Called by `frontend/src/api/client.js`; calls DB, schema, and Groq services.        | Working, with a schema fallback limitation. | Schema endpoint still depends on the stale pool import in `services/schema.py`; the new analysis route falls back to text-only analysis if schema lookup fails.                                        | Add schema fix, caching, and a clearer structured response for analysis.                     |
| `backend/routes/chat.py`       | Conversational LLM endpoint without tool use.                       | `send_message()`.                                                                                                                     | `ChatGroq`, conversation history, `config`.        | Called by `frontend/src/components/ChatPanel.jsx` via `frontend/src/api/client.js`. | Working.                                    | History is client-supplied and session-local; there is no persistent server memory yet.                                                                                                                | Add persistent chat memory or shared conversation storage if needed.                         |
| `backend/routes/agent.py`      | Agent HTTP interface for LangGraph analysis runs.                   | `_build_user_message()`, `_clean_error()`, `_extract_steps()`, `run_agent()`.                                                         | `agent.graph`, `agent.state`, LangChain messages.  | Called by frontend AI/chat flows; calls LangGraph agent.                            | Working but constrained.                    | No streaming endpoint; step extraction only reflects tool call metadata.                                                                                                                               | Add streaming SSE endpoint and richer step telemetry.                                        |
| `backend/services/db.py`       | Connection pool, query execution, EXPLAIN, safety enforcement.      | `init_db()`, `close_db()`, `execute_sql()`, `execute_explain()`, `test_connection()`, `_check_safety()`, `_strip_semicolon()`.        | `asyncpg`, `config`.                               | Called by routes and agent tools.                                                   | Working, with design limitations.           | Fetches the full result set before truncating, which can be expensive; safety is keyword-based and not a full parser. The new semicolon stripping and EXPLAIN normalization reduce avoidable failures. | Stream rows or paginate; use stronger read-only enforcement if needed.                       |
| `backend/services/schema.py`   | Schema and index introspection against PostgreSQL metadata.         | `get_full_schema()`, `get_table_indexes()`.                                                                                           | `services.db.pool`.                                | Called by query route and agent tools.                                              | Broken due to stale import bug.             | Imports `pool` by value from `services.db`, so it stays `None` after `init_db()` reassigns the module variable. This likely breaks schema and index introspection everywhere.                          | Import the module or access `services.db.pool` dynamically; add tests for pool availability. |
| `backend/middleware/safety.py` | HTTP-layer SQL safety filter.                                       | `QuerySafetyMiddleware.dispatch()`, `_check()`.                                                                                       | FastAPI/Starlette middleware.                      | Runs before protected query routes.                                                 | Working but heuristic.                      | Keyword scanning can miss clever bypasses and duplicates safety logic from `services.db`.                                                                                                              | Replace with a parser-based safety policy or a single source of truth.                       |
| `backend/agent/state.py`       | LangGraph state schema and reducers.                                | `AgentState` TypedDict.                                                                                                               | LangGraph message reducer.                         | Used by `agent.graph` and agent nodes.                                              | Working.                                    | State is broad and mostly unvalidated; some fields are currently unused.                                                                                                                               | Tighten field use or split state into smaller typed objects.                                 |
| `backend/agent/tools.py`       | All agent tools exposed to the LLM.                                 | `run_query()`, `run_explain_analyze()`, `get_schema()`, `get_indexes()`, `check_query_safety()`, `_summarize_plan()`, `_walk_plan()`. | `services.db`, `services.schema`, `config`.        | Called by LangGraph tool execution.                                                 | Partially working.                          | Tools relying on schema/index lookup inherit the broken schema pool issue.                                                                                                                             | Add tool-level tests and richer structured outputs.                                          |
| `backend/agent/nodes.py`       | LLM node and continuation logic.                                    | `agent_node()`, `should_continue()`, `tool_node`.                                                                                     | `ChatGroq`, LangGraph `ToolNode`, settings, tools. | Called by LangGraph graph runtime.                                                  | Working.                                    | Uses a fixed model name and Groq key; no fallback model provider.                                                                                                                                      | Add provider abstraction and better loop telemetry.                                          |
| `backend/agent/graph.py`       | LangGraph wiring and compilation.                                   | `build_agent_graph()`, `agent_graph`.                                                                                                 | LangGraph `StateGraph`, agent nodes.               | Imported by agent route.                                                            | Working.                                    | Graph is simple and single-path; limited explicit branching.                                                                                                                                           | Add richer routing for error recovery or mode-specific flows.                                |

### Frontend App / State / API

| File                                | Purpose / Responsibilities                        | Main Functions                                                                                      | Dependencies                                                  | Called By / Calls                | Status   | Potential Problems                                                                                                                                  | Future Improvements                                                       |
| ----------------------------------- | ------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | -------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| `frontend/src/main.jsx`             | React bootstrap.                                  | `createRoot(...).render(...)`.                                                                      | React DOM, `App`, global CSS.                                 | Browser entry point.             | Working. | None major.                                                                                                                                         | None necessary.                                                           |
| `frontend/src/App.jsx`              | Global layout and responsive panel orchestration. | `App()`.                                                                                            | `useAppState`, panels, `react-resizable-panels`, `useEffect`. | Renders all major UI components. | Working. | Mobile/tablet state logic is locally managed and somewhat duplicated.                                                                               | Centralize layout breakpoints if future complexity grows.                 |
| `frontend/src/store/useAppState.js` | App-wide reducer state and history persistence.   | `reducer()`, `useAppState()`, `addHistory()`, `CLEAR_ALL_HISTORY`.                                  | React `useReducer`, `localStorage`.                           | Consumed by app and panels.      | Working. | History is still localStorage-only, but `LOAD_HISTORY_ITEM` is now restore-only and `CLEAR_ALL_HISTORY` gives users an explicit destructive action. | Add persistence beyond localStorage if cross-device continuity is needed. |
| `frontend/src/api/client.js`        | API client for backend routes.                    | `runQuery()`, `explainQuery()`, `getSchema()`, `analyzeQuery()`, `runAgent()`, `sendChatMessage()`. | Axios, `fetch`, env `VITE_API_URL`.                           | Called by editor/chat panels.    | Working. | The old streaming client path is gone, so assistant output is currently synchronous.                                                                | Add a streaming client only after the backend route exists.               |

### Frontend Components

| File                                      | Purpose / Responsibilities                                              | Main Functions                                                                                     | Dependencies                                      | Called By / Calls                                    | Status                | Potential Problems                                                                                                                               | Future Improvements                                                                       |
| ----------------------------------------- | ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------- | ---------------------------------------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| `frontend/src/components/TopBar.jsx`      | Mode selection, SQL/NL toggle, sidebar and AI panel controls.           | `TopBar()`, `handleModeClick()`.                                                                   | `lucide-react`, `clsx`, store actions.            | Used by `App`; dispatches global actions.            | Working.              | NL mode uses `sql`/`nl` state split that depends on the editor panel behavior.                                                                   | Add clearer mode affordances when more modes are introduced.                              |
| `frontend/src/components/Sidebar.jsx`     | Query history viewer and loader.                                        | `formatTime()`, `formatDate()`, `Sidebar()`, `handleLoad()`, `handleDelete()`, `handleClearAll()`. | Store actions, `clsx`, icons.                     | Used by `App`; reads and updates history state.      | Working.              | History loading now restores without clearing; the remaining limitation is localStorage-only persistence.                                        | Persist history beyond the browser if cross-device continuity is required.                |
| `frontend/src/components/EditorPanel.jsx` | SQL editor, NL prompt input, run/clear actions, auto-run agent results. | `extractSqlFromReport()`, `handleRun()`, `handleClear()`.                                          | Monaco editor, API client, store actions.         | Used by `App`; calls query/agent/analyze endpoints.  | Working with caveats. | Query mode now performs an extra analysis call after successful SQL execution, so AI-panel updates can fail independently from the query itself. | Add more explicit result states and stronger report parsing.                              |
| `frontend/src/components/AIPanel.jsx`     | Displays agent progress, tool steps, markdown report, and errors.       | `parseError()`, `StepItem()`, `MarkdownReport()`, `AIPanel()`, `handleCopy()`.                     | `react-markdown`, store state, clipboard API.     | Used by `App`; consumes agent state.                 | Working.              | Error parsing is duplicated elsewhere; tool-step display is still based on final extracted calls rather than streaming steps.                    | Consolidate error handling and support live streaming events later if streaming is added. |
| `frontend/src/components/ChatPanel.jsx`   | Lightweight conversational chat with SQL context and history.           | `send()`, `ChatPanel()`.                                                                           | `sendChatMessage`, `react-markdown`, local state. | Used by `App`; calls dedicated chat endpoint.        | Working.              | Chat history remains component-local and clears on refresh.                                                                                      | Move chat history to shared state or backend persistence if continuity is required.       |
| `frontend/src/components/BottomPanel.jsx` | Results table and execution plan viewer.                                | `parseError()`, `ResultsTable()`, `PlanNode()`, `ExecutionPlan()`, `BottomPanel()`.                | Store state, `clsx`, icons.                       | Used by `App`; displays query results and plan data. | Working.              | Result rendering assumes tabular rows and plan JSON shape from PostgreSQL EXPLAIN.                                                               | Add support for larger datasets, column formatting, and collapsible plan nodes.           |

### Frontend Config / Static Assets

| File                            | Purpose / Responsibilities                                                | Main Functions                     | Dependencies                                      | Called By / Calls                                  | Status                     | Potential Problems                                                                         | Future Improvements                                                   |
| ------------------------------- | ------------------------------------------------------------------------- | ---------------------------------- | ------------------------------------------------- | -------------------------------------------------- | -------------------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| `frontend/index.html`           | Vite HTML shell and font imports.                                         | N/A.                               | Google Fonts, `src/main.jsx`.                     | Browser entry point.                               | Working.                   | External font dependency can fail offline.                                                 | Consider self-hosted fonts if offline reliability matters.            |
| `frontend/vite.config.js`       | Vite dev server and API proxy.                                            | `defineConfig(...)`.               | Vite, React plugin.                               | Used by Vite dev/build tools.                      | Working.                   | Proxy only targets local backend; deployment requires env reconfiguration.                 | Add deployment-specific notes.                                        |
| `frontend/tailwind.config.js`   | Theme tokens and content paths.                                           | N/A.                               | Tailwind.                                         | Used by Tailwind build.                            | Working.                   | Font stack uses Google fonts but the app falls back to generic system fonts if load fails. | Could expand theme tokens for additional UI states.                   |
| `frontend/postcss.config.js`    | PostCSS pipeline config.                                                  | N/A.                               | Tailwind, Autoprefixer.                           | Used by build tooling.                             | Working.                   | None obvious.                                                                              | None necessary.                                                       |
| `frontend/eslint.config.js`     | ESLint flat config.                                                       | N/A.                               | ESLint, React hooks plugin, React refresh plugin. | Used by lint script.                               | Working.                   | Does not include type-aware linting because the project is JS-only.                        | Add stronger linting if TypeScript is introduced.                     |
| `frontend/package.json`         | Frontend dependencies and scripts.                                        | `dev`, `build`, `lint`, `preview`. | NPM packages.                                     | Used by developers and CI.                         | Working.                   | Build depends on a fairly heavy dependency set for a small app.                            | Consider bundle budgeting if the app grows.                           |
| `frontend/package-lock.json`    | Locked frontend dependency tree.                                          | N/A.                               | NPM lockfile.                                     | Used by npm install/build.                         | Working.                   | Large generated file is not human-maintained.                                              | Keep it committed and regenerated only when dependencies change.      |
| `frontend/public/favicon.svg`   | App favicon.                                                              | N/A.                               | SVG asset.                                        | Browser tab icon.                                  | Working.                   | None.                                                                                      | None necessary.                                                       |
| `frontend/public/icons.svg`     | Collection of icon symbols.                                               | N/A.                               | SVG sprite.                                       | Static asset for UI iconography.                   | Working.                   | It is unused by current React components, which rely on `lucide-react`.                    | Remove if it remains unused or wire it into a dedicated asset system. |
| `frontend/src/assets/vite.svg`  | Default Vite logo asset.                                                  | N/A.                               | SVG asset.                                        | Asset bundle only.                                 | Working but likely unused. | Boilerplate asset from the template.                                                       | Remove if not needed.                                                 |
| `frontend/src/assets/react.svg` | Default React logo asset.                                                 | N/A.                               | SVG asset.                                        | Asset bundle only.                                 | Working but likely unused. | Boilerplate asset from the template.                                                       | Remove if not needed.                                                 |
| `frontend/src/assets/hero.png`  | Decorative visual asset.                                                  | N/A.                               | PNG image.                                        | Likely intended for landing or illustration usage. | Working.                   | Not referenced by current React components.                                                | Either use it intentionally or remove dead asset weight.              |
| `.gitignore`                    | Repo ignore rules for secrets, caches, build artifacts, and editor files. | N/A.                               | Git.                                              | Used by Git.                                       | Working.                   | `.vscode/` is ignored globally, which is fine here but can hide useful shared settings.    | Keep secret exclusions strict.                                        |
| `frontend/.gitignore`           | Frontend-specific ignore rules.                                           | N/A.                               | Git.                                              | Used by Git.                                       | Working.                   | Standard template content.                                                                 | None necessary.                                                       |
| `.vscode/settings.json`         | Workspace setting for Live Server port.                                   | N/A.                               | VS Code.                                          | Used by editor only.                               | Working.                   | Live Server is not central to this Vite app.                                               | Could be removed if unused, but not necessary.                        |

## 5. Frontend Architecture

The frontend is a single-page React application with a shell layout managed in `App.jsx`. It uses a reducer-style store from `useAppState.js` instead of React context, Redux, or Zustand. State is passed down by props into major panels, which keeps the architecture simple but also makes the prop graph fairly broad.

### UI Structure

- `TopBar` controls global mode switches.
- `Sidebar` shows local history entries.
- `EditorPanel` is the primary input surface for SQL and natural language.
- `BottomPanel` shows query results and execution plans.
- `AIPanel` shows the agent’s structured report and step list.
- `ChatPanel` provides a lightweight Q&A mode that also calls the agent.

### State Management

The global state includes:

- SQL text and NL prompt text.
- Query result lifecycle state.
- Agent report, tool steps, and errors.
- History loaded from and written back to `localStorage`.
- UI tab state for results vs plan and query vs chat.

There is no router. The application is a single workspace view with panel resizing and responsive fallback layouts for mobile/tablet.

### Communication Model

```mermaid
flowchart TB
  App --> TopBar
  App --> Sidebar
  App --> EditorPanel
  App --> AIPanel
  App --> ChatPanel
  App --> BottomPanel

  EditorPanel --> APIClient
  ChatPanel --> APIClient
  AIPanel --> State
  BottomPanel --> State
  Sidebar --> State
  TopBar --> State
```

`EditorPanel` is the main orchestration point. In SQL mode it runs direct SQL and EXPLAIN in parallel. In agent modes it invokes the agent, then optionally extracts and reruns final SQL to populate results and execution plan panes.

## 6. Backend Architecture

The backend is a FastAPI application with a small but clear service split.

### FastAPI Structure

- `main.py` creates the app, mounts CORS, installs safety middleware, and registers routes.
- `routes/query.py` handles direct SQL execution and schema retrieval.
- `routes/agent.py` exposes the LangGraph-based assistant.
- `services/db.py` owns the PostgreSQL connection pool and SQL execution.
- `services/schema.py` introspects tables, columns, primary keys, foreign keys, and indexes.
- `middleware/safety.py` blocks unsafe SQL at the HTTP layer.
- `agent/` contains the LangGraph loop and tools.

### Agent Flow

The agent uses a simple loop:

1. System prompt and user message enter the LLM node.
2. The model may emit tool calls.
3. `ToolNode` runs the requested tools.
4. Control returns to the model until it finishes or the iteration cap is reached.

```mermaid
flowchart LR
  START --> AGENT[LLM node]
  AGENT -->|tool calls| TOOLS[Tool node]
  TOOLS --> AGENT
  AGENT -->|final message| END
```

### Important Design Note

The agent prompt strongly encourages schema lookup, safety checks, EXPLAIN analysis, and verification of rewritten SQL. That is good design, but the schema path is currently compromised by the stale pool reference in `services/schema.py`.

## 7. Database

The database setup file creates four tables:

- `users`
- `products`
- `orders`
- `order_items`

### Relationships

- `orders.user_id` references `users.id`
- `order_items.order_id` references `orders.id`
- `order_items.product_id` references `products.id`

### Indexes and Constraints

- Primary keys exist on all tables.
- `users.email` is unique.
- Foreign-key constraints exist, but there are no extra performance indexes on foreign-key columns.

### Sample Data

The seed data creates a small e-commerce-like dataset with user, product, order, and order-item records. This is sufficient for demos, but too small to represent realistic performance characteristics.

### Current Limitations

- No migration tooling.
- No production schema versioning.
- No index tuning beyond primary keys and a single unique email constraint.
- Sample data is synthetic and limited.

## 8. AI Agent Workflow

The current intended flow is:

```mermaid
flowchart TB
  UI[User Input] --> FE[Frontend]
  FE --> API[API client]
  API --> RT[FastAPI Route]
  RT --> LG[LangGraph]
  LG --> TL[Tools]
  TL --> DB[(PostgreSQL)]
  TL --> LLM[LLM]
  LLM --> RT
  RT --> FE
  FE --> REND[Frontend Rendering]
```

### Detailed Sequence

1. The user types SQL or a natural-language request in the editor or chat panel.
2. The frontend sends the request to `/api/query/*` or `/api/agent/run`.
3. The FastAPI route builds a LangGraph initial state.
4. The graph enters the LLM node with a system prompt and user message.
5. The model decides whether to call tools like schema inspection, query execution, EXPLAIN, index lookup, or safety check.
6. Tools call the database services.
7. The final report is returned to the frontend.
8. The frontend optionally reruns extracted final SQL to populate results and the plan viewer.

### Current Reality

This workflow exists in code, but its schema/index branch is broken by the stale pool reference. That means the agent cannot reliably fulfill the part of the workflow where it must inspect schema before generating SQL.

## 9. Streaming Architecture

### Intended Design

The frontend includes a `streamAgent()` helper that expects Server-Sent Events style chunks with `data: ...` lines.

### Current Implementation Status

- Frontend streaming client exists.
- Backend streaming endpoint does not exist.
- No SSE generator, no event schema, and no completion event are implemented server-side.

### Conclusion

Streaming is currently incomplete. The app behaves as a synchronous request/response system even though the frontend contains a partial streaming abstraction.

## 10. SQL Modes

### Query

Purpose: Execute a SQL statement directly and show rows plus EXPLAIN output.

Flow: SQL editor -> `runQuery()` and `explainQuery()` -> results/plan panes.

Current implementation: Fully supported through `/api/query/run` and `/api/query/explain`.

Known bugs: Full result sets are fetched before truncation, which can waste memory on large outputs.

### Explain

Purpose: Explain the meaning of a SQL query in plain English.

Flow: UI mode -> `/api/agent/run` with explain prompt -> markdown report.

Current implementation: Supported by the agent prompt, not by a dedicated backend route.

Known bugs: Depends on the general agent being able to reason correctly; no separate explain-only endpoint exists.

### Debug

Purpose: Find SQL errors and suggest a fix.

Flow: UI mode -> `/api/agent/run` -> agent may inspect schema, run query, and report a fix.

Current implementation: Supported by prompt and tools.

Known bugs: Schema tool failure can block the full debugging loop.

### Optimize

Purpose: Analyze execution plans and suggest faster SQL.

Flow: UI mode -> `/api/agent/run` -> EXPLAIN ANALYZE -> index checks -> final recommendation.

Current implementation: Supported by prompt and tools.

Known bugs: No backend streaming and no dedicated optimizer route; result quality depends on LLM/tool loop.

### NL → SQL

Purpose: Convert a natural-language question into runnable SQL.

Flow: UI mode -> `/api/agent/run` with `nl_to_sql` prompt -> generated SQL -> optional auto-execution.

Current implementation: Supported in the editor and agent route.

Known bugs: If schema introspection fails, generated SQL quality can degrade significantly.

## 11. Features Completed

- SQL execution against PostgreSQL.
- EXPLAIN ANALYZE retrieval and visualization.
- NL-to-SQL agent prompting.
- SQL debugging and optimization prompts.
- Schema inspection endpoints in code, though currently broken by implementation details.
- Query history stored in `localStorage`.
- Responsive UI with resizable panels.
- AI report rendering with markdown support.
- Agent tool-step display.
- Basic SQL safety blocking for dangerous statements.

## 12. Features Partially Complete

- Streaming assistant output: frontend client exists, backend does not.
- History restoration: UI has the concept, but one dispatch path clears the restored state immediately.
- Execution plan guidance: EXPLAIN is visible, but deeper automated plan interpretation is still prompt-driven.
- Chat memory: chat exists only in component-local state and is lost on refresh.

## 13. Missing Features

| Feature                                             | Priority | Difficulty |     Estimated Effort | Dependencies                                              |
| --------------------------------------------------- | -------- | ---------: | -------------------: | --------------------------------------------------------- |
| Backend SSE or streaming endpoint                   | High     |     Medium |             1-3 days | FastAPI streaming response, event schema, frontend wiring |
| Fix schema/index introspection pool bug             | High     |        Low |            1-2 hours | `services/schema.py` and tests                            |
| Robust test suite                                   | High     |     Medium |             2-4 days | Pytest, frontend testing choice, fixtures                 |
| Production-ready auth                               | Medium   |       High |             3-7 days | User/session model, frontend auth state                   |
| History persistence beyond localStorage             | Medium   |     Medium |             1-3 days | Backend persistence, schema or file store                 |
| Query parameterized execution for safer data access | Medium   |     Medium |             1-3 days | SQL API redesign, UI changes                              |
| Dedicated migrations                                | Medium   |     Medium | 1-2 days to scaffold | Alembic or equivalent                                     |
| Better performance telemetry                        | Medium   |     Medium |             1-3 days | Logging, metrics, plan summaries                          |

## 14. Bugs Found

| Description                                                            | Cause                                                                                                                                            | Affected Files                                                                    | Severity | Suggested Solution                                                                                                                                       |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Schema and index introspection likely fail after DB init.              | `services/schema.py` imports `pool` by value from `services.db`, so it stays `None` even after `init_db()` reassigns the module variable.        | `backend/services/schema.py`, `backend/routes/query.py`, `backend/agent/tools.py` | Critical | Reference `services.db.pool` dynamically or import the module rather than the variable; add a test that initializes the pool and calls schema functions. |
| History restoration is undone immediately after loading an item.       | `Sidebar.handleLoad()` dispatches `LOAD_HISTORY_ITEM` and then `CLEAR_RESULTS`, which wipes restored query results, plan data, and agent output. | `frontend/src/components/Sidebar.jsx`, `frontend/src/store/useAppState.js`        | High     | Separate restore from reset; preserve loaded results when restoring history.                                                                             |
| The frontend has a streaming client with no matching backend endpoint. | `streamAgent()` posts to `/api/agent/stream`, but no route is implemented in FastAPI.                                                            | `frontend/src/api/client.js`, `backend/routes/agent.py`                           | High     | Either implement the server streaming endpoint or remove the dead client path until it is supported.                                                     |
| Safety logic is duplicated in two backend layers.                      | Both the middleware and DB service perform keyword-based blocking independently.                                                                 | `backend/middleware/safety.py`, `backend/services/db.py`                          | Medium   | Consolidate into one shared policy and one source of truth.                                                                                              |
| Query safety is heuristic rather than parser-based.                    | It relies on uppercase keyword checks, which can miss more complex unsafe patterns.                                                              | `backend/middleware/safety.py`, `backend/services/db.py`                          | Medium   | Replace with a stricter SQL parser or a whitelist-only execution policy.                                                                                 |
| Direct query execution can be memory-heavy on large result sets.       | `execute_sql()` fetches all rows first, then truncates in Python.                                                                                | `backend/services/db.py`                                                          | Medium   | Add limit/pagination or stream rows from the DB if appropriate.                                                                                          |
| The chat panel is ephemeral.                                           | Messages exist only in component-local state.                                                                                                    | `frontend/src/components/ChatPanel.jsx`                                           | Low      | Persist chat history or explicitly label it as session-only.                                                                                             |

### Phase 1 findings and corrections, 11 December 2026

| Area | Confirmed cause | Current behavior |
| --- | --- | --- |
| Catalog | Joining index key numbers to table attributes omitted expression keys and conflated INCLUDE columns with lookup keys. | PostgreSQL supplies each key definition by ordinal. Index records also include the full definition, predicate, leading table column, and primary and unique flags. Lookup is scoped to public tables and partitioned tables. |
| Optimize | Prompt instructions alone governed rewrite equivalence, duplicate advice and performance claims. | Executable output retains the original statement. The report uses plan evidence for timing and scan findings. Concrete index advice requires a simple equality lookup, an observed sequential scan on the public relation, and a successful catalog check. Existing leading keys suppress the suggestion. DDL appears only in recommendations. |
| Debug and agent output | A fenced SQL block could complete the graph without evidence that the final statement ran. The browser could also recover another block from the report after validation failed. | The API parses final SQL and requires rows from a matching successful tool call or verifies it directly. The client consumes the returned rows. Trace entries retain order and outcome, including repeated, failed and skipped calls. |
| Execution boundary | Independent keyword checks differed between middleware, tools and services. JOIN result dictionaries lost repeated labels. | One PostgreSQL grammar check accepts a single read query and rejects explicit calls to restricted file, session-control and external I/O routines. Query and EXPLAIN execute in read-only transactions, including when the legacy destructive-query flag is set. Values are mapped by ordinal to collision-free labels. Empty results retain their columns. |
| UI and history | Some completion paths discarded analysis or marked a failed fetch successful. An older request could update a restored session. | Per-request snapshots include mode, editor contents, verified SQL, rows, report, trace, plan and independent errors. Restoring or clearing invalidates earlier completions. A custom modal confirms history deletion. Storage failures are visible. |
| Chat and copy | Unmounting the chat tab lost the conversation. Clipboard success was displayed before the write resolved. | Chat state lives for the app session. Errors render as text and error replies are excluded from follow-up context. Copy controls report the clipboard result. The SQL editor and worker load locally after browser testing exposed a CDN dependency. |

## 15. Testing Report

### Phase 1 regression run, 11 December 2026

| Check | Result | Scope |
| --- | --- | --- |
| Backend unittest suite | 13 passed | PostgreSQL parser, FastAPI boundary, scripted LangGraph tool loop, corrected SQL verification, failed and skipped calls, catalog-gated recommendations, measured reports, chat context and JOIN results. |
| PostgreSQL integration | Included in the 13 | PostgreSQL 18 started from a fresh temporary data directory. The fixture verified expression, composite, INCLUDE, primary and unique indexes, duplicate rows and columns, empty-result metadata, a JSON plan and the transaction's read-only setting. |
| Frontend state regressions | 2 passed | Delayed responses after restoration, legacy NL entries and partial failures. |
| Browser regressions | 2 passed | Production UI in headless Edge with fixture API responses and an isolated clipboard. All five modes, report copy control for SQL, refresh and history restore, plan display, chat follow-ups, cancel and confirm, failed verification and repeated trace entries. |
| Frontend lint and production build | Passed | The lazy-loaded Monaco chunk exceeds Vite's size-warning threshold. |

Run backend tests from the root with `python -B -m unittest discover -s backend/tests -v` using the declared Python dependencies. Set `SQLAGENT_TEST_PG_BIN` to the PostgreSQL binary directory to include the temporary-cluster test. With that variable absent the database test is skipped. The suite substitutes fixture settings and a scripted model before importing application code.

Run `node --test tests/state.test.js` and `npm run lint` from `frontend`. For browser tests install Python Playwright and Edge, point `SQLAGENT_TEST_DIST` at a fixture production build with the default local API URL, and run `python -B -m unittest discover -s frontend/tests -p test_browser.py -v` from the root. Browser tests intercept API requests and use a fresh profile.

### What Has Been Tested

- Frontend production build succeeds.
- Backend startup path reaches Uvicorn successfully.
- Workspace diagnostics show no syntax/lint errors in the current files.

### What Has Not Been Tested

- No automated unit tests are present in the repo.
- No integration tests against a live PostgreSQL instance were run during this audit.
- No agent prompt quality tests or golden-output tests were found.
- No streaming test exists because the backend streaming route is missing.

### Edge Cases and Gaps

- Large query results.
- Empty query results.
- Broken PostgreSQL connectivity.
- Broken Groq quota or rate limits.
- Schema-introspection failure.
- History restoration after refresh or item load.

## 16. API Documentation

| Method | Path                          | Request                             | Response                                               | Used By                                                  | Status                                          |
| ------ | ----------------------------- | ----------------------------------- | ------------------------------------------------------ | -------------------------------------------------------- | ----------------------------------------------- |
| GET    | `/health`                     | None                                | `{ status, database }`                                 | Ops / backend checks                                     | Working                                         |
| POST   | `/api/query/run`              | `{ sql }`                           | `{ rows, row_count, truncated, total_count, columns }` | `EditorPanel`, `frontend/src/api/client.js`              | Working                                         |
| POST   | `/api/query/explain`          | `{ sql }`                           | `{ plan }`                                             | `EditorPanel`, `frontend/src/api/client.js`              | Working                                         |
| POST   | `/api/query/analyze`          | `{ sql }`                           | `{ analysis }`                                         | `EditorPanel`, `frontend/src/api/client.js`              | Working                                         |
| GET    | `/api/query/schema?table=...` | Query parameter `table` optional    | Schema JSON                                            | Future or current schema viewers                         | Broken in practice because of stale pool import |
| POST   | `/api/agent/run`              | `{ message, sql, mode }`            | `{ report, final_sql, steps, iteration_count }`        | `EditorPanel`, `ChatPanel`, `frontend/src/api/client.js` | Working                                         |
| POST   | `/api/chat/send`              | `{ message, history, context_sql }` | `{ reply }`                                            | `ChatPanel`, `frontend/src/api/client.js`                | Working                                         |

No backend streaming endpoint currently exists, but the frontend no longer calls a dead streaming helper.

## 17. State Management

### Global State Variables

| State             | Stored In                      | Updated By                           | Consumed By                                   |
| ----------------- | ------------------------------ | ------------------------------------ | --------------------------------------------- |
| `mode`            | `useAppState` reducer          | `TopBar`, `EditorPanel`              | `TopBar`, `EditorPanel`, `App`                |
| `sql`             | `useAppState` reducer          | `EditorPanel`, `TopBar`              | `EditorPanel`, `ChatPanel`, `Sidebar` restore |
| `nlQuery`         | `useAppState` reducer          | `EditorPanel`                        | `EditorPanel`, `Sidebar` restore              |
| `queryStatus`     | `useAppState` reducer          | `EditorPanel`                        | `BottomPanel`, `EditorPanel`                  |
| `queryResult`     | `useAppState` reducer          | `EditorPanel`                        | `BottomPanel`, `Sidebar` restore              |
| `queryError`      | `useAppState` reducer          | `EditorPanel`, `BottomPanel`         | `BottomPanel`                                 |
| `executionPlan`   | `useAppState` reducer          | `EditorPanel`                        | `BottomPanel`, `Sidebar` restore              |
| `agentStatus`     | `useAppState` reducer          | `EditorPanel`                        | `AIPanel`, `EditorPanel`                      |
| `agentReport`     | `useAppState` reducer          | `EditorPanel`, `Sidebar` restore     | `AIPanel`, clipboard copy                     |
| `agentSteps`      | `useAppState` reducer          | `EditorPanel`, `Sidebar` restore     | `AIPanel`                                     |
| `agentFinalSql`   | `useAppState` reducer          | `EditorPanel`, `Sidebar` restore     | `Sidebar` restore, future workflows           |
| `history`         | `localStorage` + reducer state | `addHistory`, remove history actions | `Sidebar`                                     |
| `activeResultTab` | `useAppState` reducer          | `BottomPanel` tab buttons            | `BottomPanel`                                 |
| `activeMode`      | `useAppState` reducer          | `TopBar` mode buttons                | `TopBar`, `EditorPanel`                       |
| `chatMessages`    | `ChatPanel` local state        | `ChatPanel`                          | `ChatPanel`                                   |

### Storage Notes

- History is stored in `localStorage` under the `queryHistory` key.
- Each entry stores enough data to restore a prior session, and the restore path now keeps the loaded outputs intact.
- Chat messages remain component-local and reset on refresh.

## 18. Component Communication

The app uses prop drilling rather than a context tree. `App` owns the layout state and the reducer state, then passes `state`, `dispatch`, and `addHistory` down to children.

```mermaid
flowchart TB
  App --> TopBar
  App --> Sidebar
  App --> EditorPanel
  App --> AIPanel
  App --> ChatPanel
  App --> BottomPanel

  TopBar -->|dispatch actions| Store
  Sidebar -->|dispatch actions| Store
  EditorPanel -->|runQuery / explainQuery / runAgent| Backend
  ChatPanel -->|runAgent| Backend
  AIPanel -->|reads| Store
  BottomPanel -->|reads| Store
```

This design is straightforward and easy to reason about, but it creates a wide prop surface. If the app grows, a dedicated state context or data layer may reduce repetition.

## 19. AI Assistant Analysis

### Current Capabilities

- Debug SQL.
- Explain SQL in natural language.
- Optimize SQL based on EXPLAIN ANALYZE.
- Convert natural language to SQL.
- Call tools autonomously in a loop.
- Return a structured markdown report.

### Limitations

- No streaming response path.
- Schema and index tools are still broken by the pool import issue.
- No memory beyond the current request unless the frontend stores the result in history or chat state.
- Final reports depend heavily on prompt compliance and model behavior.

### New Assistant Paths

- The dedicated chat route answers general SQL/database questions without calling tools.
- Query mode now gets a direct analysis response after successful execution.
- The old frontend streaming path is gone, so assistant responses are currently fully synchronous.

### Report Generation Flow

1. The backend builds a user message from the request mode and SQL.
2. LangGraph runs the LLM/tool loop.
3. The last assistant message becomes the final report.
4. The frontend renders it with markdown.

For Query mode, a separate analysis call now happens after the SQL run succeeds, so the AI panel can show a summary even when the user did not explicitly invoke the agent. For chat, the backend now receives a short history list and current editor SQL context, then answers without tools.

### Future Improvements

- Stream intermediate tool steps and partial reasoning.
- Add structured tool-result panels.
- Persist conversation memory.
- Add a safer SQL generation policy for NL-to-SQL.

## 20. History System

History is implemented entirely on the client.

### How It Is Stored

- Key: `queryHistory`
- Format: JSON array
- Stored fields include mode, SQL, NL query, result payloads, report text, step data, execution plan, status, timestamp, and ID.

### Restoration

- Clicking a history item dispatches a load action.
- The restore path no longer clears the loaded state immediately.
- A separate clear-all history action was added in the sidebar.

### Current Limitations

- No backend persistence.
- No cross-device sync.
- No separation between successful and partially successful executions beyond simple status labels.

### Known Issues

- Restoration bug described above.
- Chat panel has no history integration.

## 21. Execution Plan

### Current Implementation

- SQL queries in Query mode automatically trigger `EXPLAIN ANALYZE`.
- The plan is rendered as a tree in the bottom panel.
- The agent prompt encourages plan analysis and index checking.
- Query mode now also triggers the new AI analysis route after successful execution.

### Missing Implementation

- No dedicated optimization service.
- No query rewrite diff viewer.
- No automated index recommendation executor.
- No plan comparison history.

### Future Improvements

- Summarize the plan in more human terms.
- Detect repeated seq scans more explicitly.
- Surface index recommendations as structured actions.

## 22. Security Review

### SQL Injection

The app accepts raw SQL text from the user. For read-only workflows this is expected, but it is not parameterized. Safety is enforced only by keyword checks and middleware, which is not a full defense against all unsafe SQL patterns.

### Prompt Injection

The agent accepts raw user text and passes it directly to the LLM with system instructions. There is no robust prompt-injection isolation layer, so malicious user content could influence the model’s tool use or output.

### Authentication

There is no authentication or authorization layer.

### Secrets

Environment variables are referenced for database and LLM credentials, but secret files themselves were not inspected. No secret values are exposed in the source.

### Unsafe Code / Vulnerabilities

- Keyword-based SQL blocking is bypass-prone.
- Direct SQL execution is powerful and must be treated as a privileged feature.
- No rate limiting or auth throttling is present.
- CORS is restricted, which is good, but not a substitute for auth.

## 23. Performance Review

### Frontend

- Monaco editor and large bundle size are the main frontend costs.
- The build output is sizable but acceptable for an internal tool.
- Resizable panels and markdown rendering are lightweight relative to the editor.

### Backend

- `execute_sql()` fetches all rows before truncating, which can be expensive.
- Agent loops can take multiple iterations and depend on Groq latency.
- Schema/index introspection would be cheap if the pool bug were fixed.

### Database

- Sample dataset is tiny, so current performance is not representative.
- Missing foreign-key indexes may matter once data grows.

### Streaming

- Streaming is currently absent, so all assistant responses wait for complete generation.

### Memory Usage

- Frontend history can grow up to 50 entries, which is small.
- Query results are kept in memory and localStorage, which is fine for the current scale.

## 24. Code Quality Review

### Naming

Naming is generally clear and domain-oriented. Mode names and component names are easy to understand.

### Structure

The structure is good. Backend and frontend are both split into reasonable modules.

### Readability

Most files are readable and intentionally small. The main exceptions are the reducer and editor orchestration, which are a bit dense but still manageable.

### Maintainability

Maintainability is moderate to good, but the duplicated safety logic and broken schema import reduce confidence.

### Complexity

Complexity is appropriate for an MVP-style tool. The LangGraph loop is simple and understandable.

### Duplication

The biggest duplication is safety logic and error parsing.

### Overall Quality Score

Score: 7.4 / 10

## 25. Technical Debt

| Debt Item                 | Why It Exists                                        | Risk                                                | Future Impact                                | Priority |
| ------------------------- | ---------------------------------------------------- | --------------------------------------------------- | -------------------------------------------- | -------- |
| Broken schema pool import | Subtle module-import choice in `services/schema.py`. | Critical agent failure for schema/index inspection. | Agent quality and query helpers degrade.     | High     |
| Missing streaming backend | Frontend client was added before server support.     | Dead code and missed UX expectations.               | Limits responsiveness and live step display. | High     |
| History restore bug       | Restore and clear actions were wired together.       | Users lose restored context.                        | Reduces trust in history.                    | High     |
| Keyword-based SQL safety  | Quick heuristic solution.                            | Bypass risk.                                        | Security and reliability concerns.           | Medium   |
| No tests                  | Project was built without a visible test suite.      | Regressions can slip in silently.                   | Slower safe iteration.                       | High     |
| No migration layer        | Seed SQL is manually managed.                        | Schema drift risk.                                  | Harder productionization.                    | Medium   |
| Chat state is local only  | Fast UX choice.                                      | No persistence across refresh.                      | Poorer continuity for assistant use.         | Low      |

## 26. Timeline of Development

This timeline is inferred from the codebase shape rather than git history.

1. Initial foundation: Vite + React frontend and FastAPI backend scaffolding.
2. Database demo layer: PostgreSQL seed schema and direct SQL execution endpoints.
3. Agentic layer: LangGraph, tools, and Groq-based LLM integration.
4. UX expansion: results viewer, execution plan tree, history sidebar, and AI report panel.
5. Recent phase: chat panel, query analysis, and backend chat endpoint were added, while streaming support remains incomplete.

Current phase: integration hardening. The remaining work is less about feature invention and more about making the existing flows reliable and complete.

## 27. Current Project Status

### What Is Working Well

- Core backend bootstraps successfully.
- Direct SQL execution works.
- EXPLAIN output is rendered in the UI.
- The main React layout is functional and responsive.
- The agent route and tools are wired together.
- Query analysis now gives direct SQL runs a quick AI summary.
- The dedicated chat endpoint handles conversational follow-up questions.
- Query analysis now gives direct SQL runs a quick AI summary.
- The dedicated chat endpoint handles conversational follow-up questions.

### What Is Acceptable

- Basic history storage in localStorage.
- Static styling and responsive layout choices.
- Markdown rendering of reports.

### What Is Unstable

- Agent quality when schema/index introspection is needed.
- Query history persistence across refreshes.
- Long-running assistant interactions without streaming.
- Chat memory after refresh.

### What Is Broken

- Schema/index introspection path due to stale pool import.
- Streaming support is still absent, but the dead frontend helper path has been removed.

### What Is Unfinished

- Streaming architecture.
- Automated tests.
- Persistent chat memory.
- Production auth and hardening.

## 28. Recommended Next Steps

1. Fix `backend/services/schema.py` pool access first. This is the most damaging confirmed bug because it affects both the UI schema endpoint and the agent’s reasoning tools.
2. Add tests for query execution, schema lookup, query analysis, and chat behavior.
3. Decide whether streaming is a product requirement. If yes, add `/api/agent/stream` and wire it into the UI.
4. Persist chat memory if the assistant is meant to be conversational across refreshes.
5. Improve SQL safety by replacing heuristic keyword filtering with a stricter policy.
6. Add backend persistence or export for history if cross-device continuity is needed.

## 29. Handover Guide

If another AI or developer continues this project, start here:

### Current Architecture

- Frontend state is centered in `frontend/src/store/useAppState.js`.
- Main UI orchestration lives in `frontend/src/App.jsx`.
- API calls are centralized in `frontend/src/api/client.js`.
- Backend HTTP entrypoints live in `backend/routes/`.
- Database access and schema inspection live in `backend/services/`.
- Agent logic lives in `backend/agent/`.

### Important Files

- `backend/main.py`
- `backend/routes/query.py`
- `backend/routes/agent.py`
- `backend/services/db.py`
- `backend/services/schema.py`
- `backend/agent/nodes.py`
- `backend/agent/tools.py`
- `frontend/src/App.jsx`
- `frontend/src/store/useAppState.js`
- `frontend/src/api/client.js`
- `frontend/src/components/EditorPanel.jsx`
- `frontend/src/components/BottomPanel.jsx`
- `frontend/src/components/AIPanel.jsx`
- `frontend/src/components/Sidebar.jsx`

### Where New Features Should Go

- New SQL routes: `backend/routes/query.py` or a new route module.
- New agent tools: `backend/agent/tools.py`.
- New DB helpers: `backend/services/db.py` or `backend/services/schema.py`.
- New UI panels: `frontend/src/components/`.
- New shared state: `frontend/src/store/useAppState.js`.
- New API calls: `frontend/src/api/client.js`.

### Coding Conventions

- Keep backend modules small and direct.
- Keep frontend state transitions in the reducer rather than scattering them through components.
- Preserve the dark UI theme and compact panel layout.
- Prefer explicit data flow over implicit globals.

### Things Not To Modify Lightly

- The user-visible history key in localStorage.
- The query safety behavior without a replacement plan.
- The core route shapes used by the frontend.
- The sample schema unless the UI and docs are updated together.

### Common Pitfalls

- Importing mutable module state by value in backend helpers.
- Adding UI features without wiring their backend endpoint.
- Clearing global state as a side effect of restore actions.
- Assuming the sample database is representative of production scale.

### Suggested Development Order

1. Fix the schema pool bug.
2. Add automated tests.
3. Implement or remove streaming.
4. Repair history restore.
5. Harden safety and improve observability.

## 30. Executive Summary

Overall completion: 79%.

Biggest strengths: the app already has a coherent full-stack shape, a usable React workbench UI, direct SQL execution, EXPLAIN visualization, query analysis, and both agentic and conversational AI paths.

Biggest weaknesses: schema/index introspection is still broken at the backend service layer, streaming remains absent, and chat/history are still client-local rather than durable.

Highest priority fixes: repair `backend/services/schema.py`, decide on streaming, and persist chat/history if the conversational experience matters.

Estimated work remaining: roughly 1-2 days to fix the critical integration bugs, plus several more days to add tests and harden the chat/streaming experience.

Overall project health: Good, with one critical backend bug still outstanding.

### Phase 1 verification and limitations, 11 December 2026

The pool lifecycle, graph termination, agent request validator and EXPLAIN input convention were retained. Backend changes are in the agent nodes and tools, agent/query/chat routes, middleware registration and safety checks, DB and catalog services, and the new SQL policy, reporting and optimization modules. The parser dependency is declared in `backend/requirements.txt`.

Frontend changes cover App, the API client, editor and mode controls, results and report panels, chat, sidebar, and session state. Monaco is now a direct dependency in the frontend manifest and lockfile. Regression files are `backend/tests/test_phase1.py`, `frontend/tests/state.test.js` and `frontend/tests/test_browser.py`.

The database tests used fixture data. Live Groq responses, production schema permissions, and production performance remain unverified. Query and chat explanations still depend on model quality. Optimize reports use database evidence and deliberately limit concrete index suggestions to supported predicates. General equivalence of AI-generated rewrites is unproven, so Optimize returns the original SQL. Query execution still fetches all returned rows before applying the display cap. Browser storage quotas can limit history persistence. Historical entries can restore only fields originally saved.

The executing database role's privileges and installed functions still matter. Read-only transactions enforce PostgreSQL's documented restrictions on writes. They do not sandbox arbitrary function side effects. [PostgreSQL transaction access modes](https://www.postgresql.org/docs/current/sql-set-transaction.html)

### Phase 1 follow-up validation, 11 December 2026

**Status.** The local application and PostgreSQL integration passed. Phase 1 sign-off is pending authenticated Groq verification. This follow-up extends the earlier Phase 1 findings.

| Area | Implementation and verification |
| --- | --- |
| Verified SQL rewrites | Optimize recognizes scalar `COUNT(*) > 0`, `COUNT(*) <> 0` and `COUNT(*) = 0` existence tests. It constructs an EXISTS or NOT EXISTS query from the PostgreSQL syntax tree. The rule covers ordinary public tables, with optional supported integer predicates. Catalog checks exclude views, row-level security, inheritance and unsupported filter types. Both complete scalar results and their column names/types must match under one read-only, repeatable-read snapshot. The API returns the accepted SQL, its rows, its measured plan and a verification trace. Unsupported shapes, mismatches and failed checks keep the original query. A matching sample from an arbitrary model rewrite is insufficient for acceptance. |
| Index analysis | Single-table range predicates and AND combinations of equalities with one range column now receive catalog-checked B-tree suggestions after a measured public-table sequential scan. Equality keys precede the range key. Duplicate detection considers the ordered key prefix, permits permutations of equality keys, distinguishes expression positions, and excludes INCLUDE columns. Partial indexes with matching keys conservatively suppress automatic advice. All index DDL remains advisory. |
| Memory, timeouts and pool lifecycle | A cursor fetches batches of 256 rows, retains the configured display limit and preserves the exact total count. A request deadline covers acquisition and traversal. Direct database timeouts return HTTP 504. The API lifespan closes the pool after a failed startup health check or interrupted lifespan. |
| Schema and API consistency | Primary-key metadata joins include schema and table identity. Multi-column foreign keys pair local and referenced columns by their catalog ordinals. Debug, Explain and Optimize validate that their required source SQL is present. |
| Browser integration | A new Edge test drives the production build over HTTP through the application lifespan, routes, graph, tools and a fresh PostgreSQL cluster. It exercises all five modes, verified optimization, Debug correction, returned rows, plans, traces, chat, SQL copy and restored history. Only the provider is scripted in this run. Separate browser regressions cover failed requests, late or stale output, and clear-history confirmation. |

#### Verification results

| Check | Result |
| --- | --- |
| Backend unit, route, graph and PostgreSQL suite | 15 passed, including termination, timeout, rewrite acceptance and rejection, output metadata, index catalog, composite foreign keys, actual plans and retained-row cap. |
| Frontend state regressions | 2 passed. |
| Browser regressions | 3 passed: two fixture-API tests and one full-stack test with a scripted provider. |
| ESLint, Vite production build and diff whitespace check | Passed. The build still emits the lazy Monaco chunk size warning and a Browserslist data-age notice. |
| Authenticated Groq browser run | Skipped before any provider request because the process had no configured Groq authentication. No live model outcome is included in the pass count. |

**Performance fixture.** PostgreSQL 18, 100,000 generated rows, a broad integer range, one warm-up per statement and seven alternating measured EXPLAIN ANALYZE runs per statement. Median database execution time in the final run was **8.908 ms** for COUNT and **0.021 ms** for the verified EXISTS query. This measures one warmed fixture and excludes HTTP, provider and rewrite-verification time. On a large match set, EXISTS can stop after finding a qualifying row. [PostgreSQL EXISTS documentation](https://www.postgresql.org/docs/current/functions-subquery.html)

**Monaco investigation.** The production build reported a 414.96 to 415.02 kB application chunk across the two Phase 1 passes. The lazy SQL editor chunk measured 3,642.73 kB minified and 929.52 kB gzip. A second isolated build omitted the explicit full-editor contribution import and produced the same editor size. The existing lazy load and local worker remain. No warning threshold was raised.

**Changed files in this follow-up.** Backend files are `backend/services/optimization.py`, `db.py` and `schema.py` in that directory, `backend/routes/agent.py`, `backend/routes/query.py`, and `backend/main.py`. UI changes are in `frontend/src/components/AIPanel.jsx`. Tests are in `backend/tests/test_phase1.py`, the shared temporary-cluster fixture `backend/tests/pg_fixture.py` and `frontend/tests/test_stack_browser.py`. This report was extended in place.

**Reproduction and remaining limits.** The backend and reducer commands in section 15 still apply. For the full browser suite, build with `VITE_API_URL=/`, set `SQLAGENT_TEST_DIST` to that build and `SQLAGENT_TEST_PG_BIN` to the PostgreSQL binary directory, then run `python -B -m unittest discover -s frontend/tests -v` with backend dependencies, Playwright and Edge available. The full-stack test starts its own server and database. The opt-in live variant uses `SQLAGENT_TEST_LIVE_GROQ=1` and authentication supplied externally to the provider SDK. Local secret files are unnecessary for this harness. Production permissions, arbitrary SQL equivalence, provider behavior, end-to-end production latency and production workload performance remain unverified. SQL safety continues to depend on the privileges of the configured database role and installed functions.

### Authenticated Groq acceptance, 11 December 2026

**Final Phase 1 status: complete.** This run closes the live-provider blocker recorded in the previous validation section.

The live harness previously required an exported `GROQ_API_KEY` before application initialization, then substituted a settings object with an empty provider field. The backend normally obtains provider configuration through `config.get_settings()`. The live harness now uses that loader and copies its settings with isolated database, server and test-limit overrides before importing the application. Scripted tests continue to use fixture-only settings. No credential export, secret-file edit or user intervention was required.

Authenticated model discovery succeeded. The Query analysis model `llama-3.3-70b-versatile` was absent from the model list visible to this account, and the first live Query analysis returned HTTP 500. Query analysis now uses the available `openai/gpt-oss-120b` model already used by the agent and chat, with a 2,048-token completion budget.

| Final check | Actual result |
| --- | --- |
| Authenticated browser and API acceptance | Passed in 98.946 s through the production browser build, FastAPI and a temporary PostgreSQL cluster. Query returned a substantive AI analysis and a plan. Debug returned executable corrected SQL. Optimize returned a verified EXISTS rewrite with rows and a plan. Explain and Natural Language completed with the expected result. SQL copy and history restoration passed. |
| Conversational chat and Auto | Included in the same authenticated run. Both chat turns returned nonempty replies. The Auto API returned completed status and the expected row. |
| Scripted full-stack regression | Same acceptance scenario passed in 11.480 s, including Auto. |
| Affected backend agent and chat regressions | Six tests passed, covering graph execution, Debug verification, timeout, termination, tool traces, optimization fallback and chat context. |

Changed files in this follow-up are `frontend/tests/test_stack_browser.py`, `backend/routes/query.py` and this report. To repeat the authenticated check, use the fixture build and PostgreSQL settings documented above, set `SQLAGENT_TEST_LIVE_GROQ=1` and run `python -B -m unittest discover -s frontend/tests -p test_stack_browser.py -v` from the repository root. The application settings loader supplies provider configuration. These results apply to the tested model access, prompts and fixture data.

## 31. Phase 2 authentication and user management

### Implementation and data boundary

FastAPI now requires an authenticated member or an unexpired guest session on every query, schema, EXPLAIN, analysis, agent and chat endpoint. The health endpoint remains public. Guest entry creates a fresh two-hour server session. Registration and sign-in replace the current browser session, including guest sessions. Successful password registration requires control of the supplied email address or international phone number.

The application uses two asyncpg pools. The SQL Agent only receives the workspace pool. The account pool connects under a different login to a dedicated database on the same PostgreSQL cluster. Startup compares cluster identifiers, database names, role identities and privileges before running the additive account migration. It rejects a workspace role with privileged attributes, granted role memberships, ownership of the account database or CONNECT privilege on it. The database itself denies connections from the reader. A rejected check stops startup and closes the pools.

| Account table | Purpose |
| --- | --- |
| `account.users` | UUID, full name, salted Argon2id password hash when present, account status and timestamps. |
| `account.identities` | Verified email, E.164 phone and Google subject. Unique per kind/value and per user/kind. |
| `account.challenges` | Registration, recovery, contact-change and deletion requests. Binds a keyed OTP digest to a challenge, purpose, destination, expiry, attempt count and applicable account/session. |
| `account.sessions` | Server-side member or guest session, access digest, fixed expiry, persistence flag and creation/refresh timestamps. |
| `account.refresh_tokens` | One-way refresh digests, family membership and spent status for replay detection. |
| `account.buckets` and `account.google_nonces` | Shared, expiring abuse counters and one-use Google sign-in nonces. |

The migration uses database constraints, foreign keys with cascading cleanup, and indexes on identities, session ownership, refresh families and expiration. An advisory transaction lock serializes concurrent startup migrations. No existing installation or user database was migrated during testing.

### Authentication and session flows

- Email addresses are validated and normalized under a case-insensitive account policy. Phone numbers must include a country code and normalize to E.164. New passwords require confirmation, 12 to 128 characters and at least five distinct characters. Argon2id uses unique salts, 19 MiB of memory, two iterations and one lane. Unknown logins also run password verification against a dummy hash. [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- Six-digit verification codes expire after ten minutes. Each challenge allows five attempts. Resending rotates the code and requires a 60-second cooldown. Per-destination and per-IP budgets also cover newly created challenges. Registration and recovery return opaque challenge identifiers for eligible and ineligible identities. Production responses and delivery-failure logs omit codes. SMTP uses implicit TLS, and SMS uses Twilio's authenticated HTTPS API. Failed deliveries can be retried through resend.
- Verification and account mutation are transactional. Recovery rechecks identity ownership, consumes the challenge, changes the hash and revokes all sessions. Password changes require the current password. Contact changes require password verification or a recent Google-only sign-in and verification of the new contact. Deletion requires typing DELETE and verifying an existing contact. It removes owned account records and outstanding challenges for those contacts.
- Google Identity Services supplies an OIDC ID token. The server verifies Google's signature, issuer, audience and expiration, checks the verified-email claim and consumes a browser-bound, five-minute nonce. The provider subject identifies the account. An existing password account is never silently linked by email. Google-authoritative Gmail and hosted-domain addresses can be recorded as verified. Other Google accounts can add a recovery contact through OTP. [Google ID token verification](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
- Random access and refresh secrets travel in HttpOnly, SameSite=Strict cookies. The default uses Secure, host-only cookies with the `__Host-` prefix. Access lasts ten minutes. The server caps regular sessions at 12 hours, remembered sessions at 30 days, and guests at two hours. Remembered cookies persist across browser restarts. Refresh rotation marks the prior digest spent and revokes the session family on reuse. Logout, device revocation, password changes and account deletion invalidate sessions server-side.
- Mutating API calls require a custom request header. Browser Origins must match the configured frontend origin and credentialed CORS permits only that origin. Account validation errors omit submitted values. React renders account fields as text. Guest workspace requests are rate-limited by session and peer IP. The application uses the ASGI peer address, so proxy trust settings affect how clients share IP limits. [OWASP CSRF prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

### API and frontend

All paths below are relative to `/api/auth`. Mutations require `X-Workspace-Request: 1`. The frontend sends credentials, coordinates refreshes and rechecks identity on cross-tab account changes.

| Methods and paths | Behavior |
| --- | --- |
| GET /options, POST /guest, GET /me | Public Google client ID availability, temporary guest entry and current identity. |
| POST /register, /login, /forgot | Start verified signup, password sign-in with optional remember, or account recovery. |
| POST /resend, /verify | Rotate an eligible challenge or complete it. Reset verification also requires the new password and confirmation. |
| POST /google/nonce, /google | Begin and complete a Google sign-in. |
| POST /refresh, /logout, /logout-all | Rotate tokens, end the browser session or revoke every member session. |
| PATCH /profile, POST /identity, /password, /delete | Update the name, start a verified contact change, change password or request verified deletion. |
| GET /sessions, DELETE /sessions/{id} | List active sessions or revoke an owned session. Ownership comes from the authenticated session. |

The entry screen supports email or phone, password visibility, recovery, Google sign-in when configured, and guest entry. Account screens support verification, profile changes, session management and explicit deletion. The workspace and chat remount on identity changes. Query history uses tab-local sessionStorage under a session-specific key. Existing unscoped Phase 1 localStorage data is left intact and is never assigned to a member or guest. No account secrets or long-lived tokens are stored in browser storage. Cross-device history remains outside Phase 2.

### Operator configuration

Use `backend/auth/configuration.example` as the safe placeholder reference. Supply actual values through the application's existing settings mechanism or a secret manager. No existing sensitive files need to be displayed.

1. On the same PostgreSQL cluster as the dataset, have the database administrator provision two fresh LOGIN roles and a new dedicated database. The example below is for psql. Replace the workspace database and approved table names with the intended dataset. Set the new role passwords privately at the interactive prompts.

    ```sql
    CREATE ROLE sqlagent_reader LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOREPLICATION NOBYPASSRLS;
    CREATE ROLE sqlagent_accounts LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOREPLICATION NOBYPASSRLS;
    \password sqlagent_reader
    \password sqlagent_accounts
    CREATE DATABASE sqlagent_accounts OWNER sqlagent_accounts;
    REVOKE ALL ON DATABASE sqlagent_accounts FROM PUBLIC;
    GRANT CONNECT ON DATABASE workspace_database TO sqlagent_reader;
    \connect workspace_database
    GRANT USAGE ON SCHEMA public TO sqlagent_reader;
    GRANT SELECT ON TABLE public.approved_table TO sqlagent_reader;
    GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO sqlagent_reader;
    \connect sqlagent_accounts
    GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO sqlagent_accounts;
    ```

2. Set the existing workspace DB settings to the restricted reader, including `DB_USER` and `DB_PASSWORD`. Set `AUTH_DB_DSN` to the private account database using the account role. Use verified TLS for remote connections and password-authenticated PostgreSQL host rules. Keep the workspace role free of additional memberships, sensitive user mappings, and privileged user-defined functions. The trust authentication used by the disposable loopback fixtures is specific to tests. [PostgreSQL privilege reference](https://www.postgresql.org/docs/current/ddl-priv.html)
3. Generate an independent high-entropy `AUTH_PEPPER` in a secret manager, at least 32 random bytes. All app instances use the same value. Replacing it invalidates existing token and OTP digests. Set `FRONTEND_URL` to the exact browser origin, without a trailing slash. Use HTTPS and `AUTH_SECURE_COOKIES=true`. For loopback HTTP development only, set it to false. Serve UI and API on the same site for strict cookies. `VITE_API_URL=/` works with a same-origin API or the existing development proxy.
4. Enable OTP email with an approved SMTP sender and implicit TLS. Supply `SMTP_HOST`, `SMTP_PORT` (465 by default), `SMTP_FROM`, and the provider's `SMTP_USER` and `SMTP_PASSWORD` when authentication is required. Enable OTP SMS with a Twilio messaging account, authorized recipient where required, SMS-capable sender, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_FROM`. Provider outages can delay delivery until resend. [Twilio message API](https://www.twilio.com/docs/messaging/api/message-resource)
5. In Google Auth Platform, configure branding and audience, create a Web application client and add the exact UI origin under Authorized JavaScript origins. For local development include the exact localhost origin and port. Set `GOOGLE_CLIENT_ID` to the web client ID. The browser button and verifier use the same ID. This sign-in flow requires no Google client secret in the frontend. Install the updated backend requirements before starting the API. [Google Identity Services setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)

### Files and verification

- Backend implementation: `backend/config.py`, `backend/main.py`, `backend/requirements.txt`, and `backend/auth/` containing `__init__.py`, `001_accounts.sql`, `configuration.example`, `forms.py`, `providers.py`, `routes.py` and `store.py`.
- Frontend implementation: `frontend/src/main.jsx`, `App.jsx`, `api/client.js`, `components/Access.jsx`, `components/TopBar.jsx` and `store/useAppState.js`.
- Test changes: `backend/tests/pg_fixture.py`, `backend/tests/test_auth_providers.py`, `frontend/tests/account_cases.py`, `frontend/tests/test_browser.py` and `frontend/tests/test_stack_browser.py`. The fixture provisions separate databases and roles and uses only synthetic identities and ephemeral accounts.

| Validation | Actual result |
| --- | --- |
| Backend unittest suite | 18 passed. Includes the 15 Phase 1 regressions, identity normalization, SMTP/Twilio transport contracts, and Google signature, audience, issuer and expiry verification using an ephemeral signing key and fixture certificate service. |
| Frontend state suite | 2 passed. |
| Production-build browser and HTTP acceptance suite | 10 passed in the final run (23.573 s). The application used a real FastAPI server, temporary PostgreSQL databases, a restricted workspace role, a scripted AI provider, fixture OTP delivery and an isolated Google assertion provider. |
| Authenticated live Groq workspace regression | 1 passed in 92.152 s. The guest entered the production browser workspace and exercised Query analysis, Debug, Optimize, Explain, Natural Language, chat and Auto against Groq. Only fixture SQL/data was sent. |
| Frontend lint and production build | Passed. The known lazy Monaco chunk-size warning and Browserslist data-age notice remain. |
| Live SMTP delivery, live Twilio SMS delivery, interactive Google user consent | Unexecuted. The transport, verification and browser paths were exercised with isolated providers. Real delivery and consent require an approved sender, test recipient and authorized Google web client/test user. |

The account acceptance cases exercised guest-to-member transition, email and phone registration and normalization, duplicate handling, incorrect credentials, password validation, OTP expiration, resend cooldown, exhausted attempts, reuse rejection, login limits, recovery, change password, verified contact changes, profile changes, explicit deletion, remember-me and session-only cookies, restored sessions, refresh rotation and replay, individual and all-device revocation, guest request limits and expiration, ownership checks, CSRF origin checks, database-level CONNECT denial and actual schema/index tool isolation. Mobile registration and verification, browser recovery, remembered login, reload, device display and deletion ran through the UI. Both the browser Google callback and actual cryptographic token verification were tested locally, in separate tests.

**Reproduction.** Install the updated backend requirements and the test dependencies (Python Playwright with Edge, requests and cryptography). Use the temporary PostgreSQL binary directory and fixture frontend build described in section 30. Run `python -B -m unittest discover -s backend/tests -v` and `python -B -m unittest discover -s frontend/tests -v` from the root. From `frontend` run `node --test tests/state.test.js`, `npm run lint` and `npm run build`. For just the live Groq regression set `SQLAGENT_TEST_LIVE_GROQ=1` and select `-p test_stack_browser.py -k test_five_modes` in frontend unittest discovery. The fixture provisions its own users and databases. No production migration or destructive user-data operation was executed.

**Phase 2 status.** Implementation and isolated acceptance are complete under the specified test-provider option. Real installation requires the new database roles, private database and secret settings above. External delivery and real Google consent remain operator acceptance steps. OTP dispatch occurs after challenge creation and has no durable delivery queue; resend covers failed or interrupted deliveries. Expired records are rejected immediately and reclaimed opportunistically. Browsers without Web Locks may require a new login after simultaneous refreshes from different tabs trigger replay protection. Future phases and deployment remain out of scope.

## 32. Phase 3 - Persistent SQL history and conversations

### Storage and migration

The private Phase 2 account database now owns the workspace library. Backend startup applies the additive, idempotent `backend/auth/002_history.sql` after the account migration, under the same transaction and PostgreSQL advisory lock. Use the private database, role grants and application settings in section 31. Starting the updated backend applies the migration. Existing accounts acquire a library on first use. Tests provisioned separate disposable databases and roles.

| Table in the account schema | Purpose |
| --- | --- |
| libraries | One owner per library, enforced by mutually exclusive user and guest-session foreign keys and unique constraints. Guest libraries carry an absolute expiration. |
| query_history | Original input and SQL, final SQL, mode, creation time, completion state, wall-clock request duration, and a bounded JSONB restoration snapshot. Owner and request UUID together identify a submission. |
| conversations | Owner, title, timestamps, revision and a reservation for one in-flight model reply. |
| messages | Ordered user and assistant messages, SQL context, errors and shortening flags. A unique constraint covers conversation, request and role. |

Deletion cascades from account to library to executions and threads, and from thread to messages. Owner/time indexes support listing. PostgreSQL full-text GIN indexes cover execution text, thread titles and messages. Search matches lexemes with the simple dictionary. The SQL execution pool and schema inspection tools retain their restricted workspace database connection.

### API and restoration

All routes below are under `/api`. Requests use the existing session, origin and mutation-header checks. Clients cannot choose an owner. Individual resource reads and writes include the session-derived library ID. API responses use the existing no-store cache policy.

| Operation | Routes and behavior |
| --- | --- |
| Execute and save | POST `/query/run` (also `/history/run`) and `/agent/run`. A UUID in `Idempotency-Key` reserves an execution before work starts. Repeated submission receives 409. Query mode with `full: true` returns rows, analysis and plan in one response. |
| Restore and search SQL | GET `/history` accepts q, mode, inclusive start, exclusive end, limit and offset. GET `/history/{id}` reads a saved snapshot. The browser restores results, SQL, mode, available report, trace, plan, measured timings and errors without invoking execution. |
| Manage saved executions | DELETE `/history/{id}` or POST `/history/delete` with selected IDs or an explicit clear-all flag. The browser asks for confirmation. |
| Manage threads | GET and POST `/conversations`, GET, PATCH and DELETE `/conversations/{id}`. Search covers titles and message bodies. Rename checks the revision. Message pages use ascending sequence numbers and an after cursor. |
| Chat | POST `/chat/send` reserves a turn and stores its user message before the external call. The backend reconstructs up to 12 prior successful messages of 1,500 characters each, plus up to 8,000 characters of current SQL context. Retrying a completed request ID returns its saved answer. The database connection is released during inference. |
| Guest transition | POST `/history/transfer` with an explicit accept or discard decision. Login or registration moves the guest library into a pending state tied to that member session. Accept transfers ownership transactionally. Discard deletes the temporary library. Another member session cannot claim it. |

The sidebar groups records by the browser's local calendar date. It supports incremental loading, date and mode filters, text search and custom deletion dialogs. New and restored chats keep their own messages. Request identities prevent delayed execution responses from replacing a restored query. Session changes remount the workspace. The transfer dialog defers mounting the member workspace until the choice is saved.

### Limits and privacy

| Optional application setting | Default | Effect |
| --- | ---: | --- |
| HISTORY_DAYS | 90 | Execution age or conversation inactivity window. Expired records are filtered on read. Cleanup runs at startup and every five minutes. |
| HISTORY_ROWS | 100 | Maximum saved result rows, also subject to the byte budget. The snapshot retains the actual total and saved count. |
| HISTORY_FIELD_BYTES | 65536 | Budget for retained text, result data, plans and traces. Restored snapshots identify shortening, redaction or omission. Measured plan timings are retained separately when present. |
| HISTORY_QUERY_LIMIT | 500 | Per-library execution cap. Old completed records age out when reserving a new execution. |
| HISTORY_THREAD_LIMIT | 100 | Per-library conversation cap. Reaching the limit returns a conflict. |
| HISTORY_MESSAGE_LIMIT | 400 | Per-thread message cap, counting user and assistant records. |

Headers, cookies, login bodies, verification challenges and provider configuration are outside the history schema. Saved workspace content passes through pattern and sensitive-column redaction. Free-form SQL and chat can contain private business data or an unlabelled secret that resembles ordinary text. Redaction is heuristic. Stored Markdown uses React rendering and remote Markdown images are suppressed. Guest history expires with the guest session. History created before this migration in browser session storage is not imported.

### Implementation and validation

Backend changes cover `auth/002_history.sql`, `auth/store.py`, `auth/routes.py`, `history_repo.py`, `routes/library.py`, the existing query/agent/chat entry points, `middleware/safety.py`, `main.py`, and `config.py`. Frontend changes cover the API client, App, Access, Sidebar, TopBar, EditorPanel, AIPanel, BottomPanel, ChatPanel, useAppState, useChat and dateGroups. Regression coverage lives in `backend/tests/test_phase1.py`, `frontend/tests/test_browser.py`, `frontend/tests/test_stack_browser.py` and `frontend/tests/state.test.js`.

Validation found three workflow defects. The Windows service startup banner could prevent startup on a legacy console encoding. The chat editor accepted Enter while a new thread was still loading. Mounting the member sidebar before consent could display an empty list immediately after transfer. Startup now uses plain logging, chat input waits for the selected conversation, and the member sidebar first loads after the transfer decision.

A signed-in live test also returned `validation_failed` in Explain. Inspection identified a path where a final model answer without a parseable SQL section ended analysis before the database could verify the original query. Explain and Optimize now use the submitted SQL for verification in this case. A regression checks the prose-only answer, failed database verification and Debug's requirement for a corrected candidate. Agent deadlines and iteration-limit handling still apply.

To reproduce, use the temporary PostgreSQL binary directory, fixture production build, and dependency setup from sections 30 and 31. Run `python -B -m unittest discover -s backend/tests -v`, `python -B -m unittest discover -s frontend/tests -v`, and from the frontend run `node --test tests/state.test.js` and `npm run lint`. The live-only command is `python -B -m unittest discover -s frontend/tests -p test_stack_browser.py -k test_five_modes -v` with `SQLAGENT_TEST_LIVE_GROQ=1`. It loads application configuration normally, overrides the databases with disposable fixtures, registers a fixture member using a simulated verification delivery, and signs in via the browser. Groq receives fixture SQL and conversation text.

| Verification on 12 December 2026 | Observed outcome |
| --- | --- |
| Backend regressions and isolated PostgreSQL integration | 21 passed in 11.401 seconds. Includes the original SQL verification fallback, history redaction, explicit zero-row storage limits and measured timing preservation. |
| Production-build browser and API suite | 13 passed in 33.342 seconds. Includes two mocked-HTTP browser cases and eleven full-stack cases with a scripted AI provider, fixture account verification, disposable database and real browser or HTTP clients. |
| Frontend state and calendar grouping | 4 passed. ESLint and the Vite production build passed. The lazy Monaco chunk and Browserslist data-age warnings remain. |
| Authenticated live Groq | The guest workspace run passed in 155.439 seconds. A separate signed-in member run initially failed in Explain. After the verification change, the member run passed in 103.837 seconds across Query analysis, Debug, Optimize, Explain, Natural Language, Auto and two chat turns. The test retrieved stored messages in order and verified persisted execution records, plan display, copying SQL and restoration after refresh. |
| Diff validation | `git diff --check` passed. |

The browser acceptance cases closed Edge and launched a fresh process, signed back in, searched the library, restored a result and conversation, and deleted the conversation. HTTP cases covered independent member sessions, cross-owner read/delete denial, simultaneous duplicate submissions, guest expiration and consent acceptance/discard, per-record retention, pagination, account deletion cascades and the restricted SQL role. Physical second-device testing and testing another browser engine were not performed. The suite used simulated Phase 2 identity providers. Live Groq used the application's existing settings loader and required no credential change.

**Phase 3 status.** Implementation and isolated acceptance are complete with no outstanding implementation blocker. The project has not been deployed. Legacy browser-only history remains outside the private database, free-form redaction has the limitations described above, and size-limited snapshots restore the retained data with explicit notices.

## 33. Phase 4 - Settings and additional features

### Ownership, configuration and migration

Settings use the private Phase 3 library. Members share preferences across valid sessions. Guest preferences belong to their expiring guest library. Guest history transfer moves eligible activity only. Public sign-in appearance and language choices have their own device keys. Signing out clears the account appearance hint and unmounts the workspace.

Startup applies the additive `backend/auth/003_preferences.sql` after the account and history migrations using the existing migration lock. It adds JSONB preferences, an update revision and an optional JPEG avatar to each library, and client-family and activity fields to sessions. Foreign keys cascade notifications and temporary retry keys when a library is removed. There is no new public database connection or credential setting. Install the updated backend requirements, including Pillow. Existing private database configuration and grants apply. Verification used disposable databases only.

A PATCH supplies changed fields and the last observed revision. Under a row lock, the server validates the merged preferences against an allowlist and the configured retention ceiling. A stale revision returns 409. The client reloads the current settings before another save. Defaults apply to existing libraries without a data backfill. Resetting preferences leaves saved history intact.

### Settings, appearance, language and layout

The workspace opens a central settings screen covering General, Appearance, Profile, Account, Devices and sessions, Language, AI preferences, Voice input, Notifications, Privacy and data controls, History management and Workspace preferences. Profile editing, verified contacts, account deletion and password reverification use the existing account flows. Google linkage is displayed as connection status. Session entries show their creation time, last observed activity (updated at most once per minute) and recognized browser/OS families derived from the client header. Older or unrecognized clients have an unavailable or unknown label. Members can revoke one session, every other session, or all sessions.

A document theme attribute controls workspace colors, dialogs, account screens and the Monaco theme. Light, dark and system choices take effect immediately. System mode follows the browser color-scheme media query. A pre-paint bootstrap applies the tab's last appearance or the public device setting, and the signed-in workspace waits for its preferences. English is the default. Hindi and Telugu use keyed dictionaries with English fallback, and locale-aware dates and row counts. SQL identifiers, database cell text and saved user messages keep their original contents.

The application and AI language settings are independent. Request-scoped instructions constrain response language, explanation depth, technical level and keyword style. The model can detect the question language in automatic mode. Generated SQL remains subject to the existing parser, execution safety policy and final verification. The optimization report translates fixed server-owned prose before interpolating identifiers and measurements. Required section names stay stable for the report parser.

Desktop retains horizontal sidebar/center/assistant resizing and a separate vertical editor/results group. The execution plan shares the results panel. Editor and results can expand and restore. Small screens use a vertical editor/assistant/results group and an overlay sidebar. Resize handles support keyboard input. Device-local layout keys include the private library identifier and the visible panel combination. Layout sizes are validated on restore, and settings include a layout reset. A browser regression exposed a lost last resize on immediate refresh. The application now saves panel dimensions on the layout event.

### Voice, notifications and privacy

Voice controls appear in both chat and Natural Language input after opt-in. Each recognition session requires a Start action. The client shows intermediate text, allows stop/cancel, and leaves the final transcript editable. It aborts recognition when the control unmounts or the document becomes hidden. The application does not store recordings or transmit audio to its backend. Recognition availability and remote speech processing depend on the browser. Typed input remains available after permission denial or provider failure. [MDN SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)

Account sign-in, profile, verified contact, password and long-running execution events generate bounded personal notifications. Runs reaching ten seconds generate one completion event per request key. Notification payloads contain event categories and timestamps. The center shows unread items, individual and bulk read actions, deletion and preferences. Browser delivery requires explicit permission on that browser. Verified-email security notices reuse the existing SMTP transport only after opt-in. Maintenance claims pending notices in batches; delivery failure leaves the in-app copy and avoids duplicate mail retries. Live SMTP activation was outside this phase. [MDN notification permission](https://developer.mozilla.org/en-US/docs/Web/API/Notification/requestPermission_static)

Query and conversation storage can be switched off independently. Query admission checks policy under the library lock. With query storage disabled, deduplication retains only an opaque request ID, owner and one-hour expiry, capped at 2,048 entries per library. No submitted SQL or results are stored for these requests. Temporary chat uses bounded context supplied from the current view and creates no thread or message records. Existing history remains available. Separately configurable retention windows apply on reads, exports and scheduled cleanup, subject to the server maximum. Shortening a window and destructive activity controls require UI confirmation. Members can choose to be asked about guest transfer or discard guest activity on sign-in.

Personal JSON export streams the account's profile, verified contact information, avatar, preferences, retained query snapshots, conversations and notifications within one consistent private database snapshot. The export schema omits authentication material, request keys and internal session records. Avatar uploads are limited to 2 MiB and four megapixels. The server decodes static PNG, JPEG or WebP content and produces a fresh RGB JPEG thumbnail of at most 256 pixels per side. Fetch, replace and remove use the authenticated member's library.

### API and files

| API under /api | Purpose |
| --- | --- |
| GET, PATCH /settings | Restore, partially update or reset validated preferences and report server limits. |
| GET, PUT, DELETE /settings/avatar | Retrieve, replace and remove the current member's picture. |
| GET /settings/notifications | Retrieve the current library's 100 most recent events. |
| POST /settings/notifications/read, DELETE /settings/notifications/{id} | Mark one or all events read and delete an event. |
| DELETE /settings/activity/{scope}, GET /settings/export | Clear queries, chats or all activity, and download member data. |
| GET /auth/me, GET /auth/sessions, POST /auth/sessions/revoke-others | Return Google linkage, session metadata and revoke other sessions. |

Backend additions are `auth/003_preferences.sql`, `preferences.py`, `routes/settings.py` and `services/report_language.py`. Integration changes are in the account store/routes/providers, main application, history repository, library/query/chat routes, agent nodes, optimization reporting and requirements. Frontend additions are Settings, PreferenceProvider, PublicAppearance, Phrase, VoiceInput, the preferences and translations modules, and layout storage. Existing changes span the HTML bootstrap, CSS, App, Access, TopBar, EditorPanel, BottomPanel, AIPanel, ChatPanel, Sidebar and useChat. Tests are in `frontend/tests/preference_cases.py`, `preferences.test.js`, `test_stack_browser.py` and `test_browser.py`.

### Verification and status - 12 December 2026

| Check | Observed result |
| --- | --- |
| Backend regression suite | 21 passed in 8.938 s, including isolated PostgreSQL execution, policy and provider regressions. |
| Production-build browser and HTTP acceptance | 17 passed in 38.432 s. Two cases intercept the HTTP API. The other fifteen exercise the disposable application stack with a scripted AI provider and isolated account verification. |
| Frontend state, layout and dictionary tests | 6 passed. |
| ESLint, production build and diff checks | Passed. The known lazy Monaco size and Browserslist age notices remain. |
| Signed-in live Groq workspace | 1 end-to-end test passed in 140.999 s across Query analysis, Debug, Optimize, Explain, Natural Language, Auto and persistent two-turn chat. |
| Signed-in live Groq preferences | 1 test passed in 20.789 s. For each of Hindi and Telugu it checked the requested script in chat, query analysis and Natural Language agent reports. Generated SQL executed against the fixture and returned the requested column name and integer value. |

Coverage includes a cross-session settings conflict, guest defaults, independent signed-in browser contexts, light and OS theme changes, a Telugu interface switch, keyboard resizing and immediate reload, avatar decoding and cross-owner denial, private activity export, zero new history while storage is disabled, request replay, separate retention cleanup, and revoked session denial. The browser tests exercised editable voice transcripts, stop/cancel, denied permission and unsupported-browser fallback with simulated speech recognition. Browser notification permission and delivery were simulated. The execution-duration threshold used a controlled clock, and security-email delivery used an isolated transport mock.

Use the isolated setup from sections 30-32. Run both Python discovery suites, then `node --test tests/state.test.js tests/preferences.test.js` and `npm run lint` in the frontend. For authenticated Groq tests, enable `SQLAGENT_TEST_LIVE_GROQ=1` in the test process and separately select `test_five_modes` and `test_ai_preference_language` from the stack browser suite. The application loader supplies provider configuration. No credential export is required.

**Phase 4 status.** Implementation and isolated acceptance are complete. Physical microphone capture, real OS notification presentation, delivery to a live email recipient and a second physical device were not verified. Language assertions check the script and the unchanged fixture results; they do not assess translation quality. Technical diagnostics and untranslated interface strings fall back to English. Browser notifications are checked while the application is open, and email delivery is best-effort. No production migration, deployment or external identity-provider activation was performed.

## 34. Phase 5 - SQL Atelier workspace redesign

### Visual system and entry experience

The frontend presents the SQL Agent application as **SQL Atelier**. A terracotta asterisk identifies the workspace. Light mode combines ivory surfaces, warm paper and charcoal text. Dark mode uses graphite, ivory and a muted coral accent. CSS variables in `frontend/src/index.css` define the palette, type families, borders, focus indicators and transition timings; Tailwind utilities reference the same palette. DM Sans serves interface text, Instrument Serif serves greetings and editorial headings, and a system monospace serves executable SQL and data. The two bundled font families include license notices under `frontend/public/licenses`. The application no longer requests fonts from Google at runtime.

Authentication uses a full-height, two-column composition with an original generated landscape engraving, `frontend/public/art/meridian.webp`. A local-time greeting pairs the calendar date with a sunrise, sun, sunset or moon symbol. On first entry the greeting moves upward and the form appears. Users can interact immediately. The tab remembers the introduction, reduced motion disables it, and returning sessions open the workspace directly. Narrow screens use a compact horizontal illustration above the form. Registration, verification, recovery, Google and guest entry retain their existing handlers.

### Workspace and account flows

The workspace header groups the brand, library toggle, execution modes and assistant toggle. The desktop library provides query and conversation search, new chat, notification and settings access, and the account menu. A native modal contains the mobile library. Desktop and mobile retain separate layout dimensions, keyboard resize controls and the Phase 4 restore behavior.

Monaco has coordinated light and dark SQL themes, a keyboard run hint, a status line, editor copying and explicit PostgreSQL formatting. Formatting is loaded on demand, creates an undoable editor edit and does not submit SQL. Query results retain sticky headers and scrolling, numeric alignment, actual row counts and truncation notices. The execution plan exposes expandable parent/child nodes with the supplied relation, index, join type, estimated and actual rows, loops, planner costs and measured times. The sibling-cost annotation compares available estimates only.

The assistant separates messages, code blocks, report sections and chronological tool calls. Markdown tables use GitHub-flavored Markdown. Trace disclosures display recorded tool inputs and a duration only when supplied. Reports continue to use backend findings and validation. Settings use section navigation on desktop and a section selector on small screens. Account controls reuse the existing private data and verification services. The redesign required no database migration or backend service change.

### Implementation and verification artifacts

The implementation spans `frontend/src/App.jsx`, the components Access, PublicAppearance integration, TopBar, Sidebar, EditorPanel, SqlEditor, BottomPanel, AIPanel, ChatPanel and Settings, plus new Identity, WorkspaceNav and MobileLibrary components. Theme and build integration touch the stylesheet, Tailwind configuration, HTML entry, main React entry, package manifest and lockfile. The SQL formatter, Markdown extension and fonts ship with the frontend. Axe runs only in the test environment.

The rendered regression case in `frontend/tests/design_cases.py` launches Edge against the production frontend, FastAPI and an isolated PostgreSQL cluster. It checks layout overflow, keyboard focus, editor formatting, fixture results, six representative axe scans and a coarse image comparison. The stack and preference browser tests reflect the new navigation. To regenerate screenshots, run the editorial workspace case once with `SQLAGENT_CAPTURE_DESIGN=1`; leave that variable unset to compare the current render with the saved images. Use the fixture environment described in sections 30-33.

Representative PNGs are stored in [docs/screenshots/phase-5](docs/screenshots/phase-5). The gallery covers light and dark welcome screens, registration, mobile guest entry, the SQL workspace and results, plan details, Debug and Optimize reports, persistent chat and history, tablet layout, settings, profile, Hindi settings and Telugu mobile settings. All displayed records belong to test fixtures.

Browser inspection exposed low contrast in the Monaco placeholder, undersized history controls and trace targets, and a stale revision when renaming a conversation immediately after receiving a reply. The UI now supplies explicit placeholder contrast, larger targets and a fresh revision when opening the rename dialog. Comparing localized screenshots also exposed a success message in the previous interface language. The message now resolves in the active locale.

### Verification and completion - 13 December 2026

| Verification | Observed result |
| --- | --- |
| Backend regression suite | 21 passed in 18.755 s on disposable PostgreSQL. Earlier runs hit the existing timeout on the 100,000-row fixture. The final standalone rerun passed with the original timeout and assertions. |
| Frontend unit tests | 6 passed, covering state restoration, layout validation, ownership scoping and translation dictionaries. |
| Final production-build browser and API suite | 18 passed in 58.793 s. The run included both mocked HTTP UI cases and isolated full-stack cases using the scripted provider. |
| Visual regression and accessibility | All 16 PNG baselines matched the coarse comparison on a fresh run. Axe reported zero violations in its selected WCAG A/AA rules on the six scanned states. Keyboard focus, reduced motion, overflow and editor formatting also ran against the rendered application. |
| Authenticated live Groq | The signed-in fixture member passed Query analysis, Debug, Optimize, Explain, Natural Language conversion, SQL copying and restoration, two-turn chat and Auto in 159.746 s. An earlier attempt failed before obtaining query analysis. |
| Tooling | ESLint, frontend production build and diff checks passed. The existing Monaco chunk warning and Browserslist age notice remain. |

**Phase 5 status.** The redesign and its scoped acceptance checks are complete. Screenshot and accessibility checks used Edge with desktop, tablet and mobile viewport sizes. The visual comparison is intentionally coarse and automated accessibility checks do not constitute a full WCAG conformance assessment. Physical-device testing, manual screen-reader verification and other browser engines remain unverified. External identity-provider activation and deployment remain outside this phase.

## 35. Phase 6 — advanced engineering and verification

### Architecture and reliability

The application keeps its React workspace, FastAPI boundary, LangGraph tool loop and separate workspace and account databases. Reviewing the call paths exposed several issues. Each model iteration could fan out into an uncapped batch, the next model turn received full database rows, Query analysis fetched an entire schema only to build a table-name string, and tool-dispatch exceptions could abort an entire batch. Query analysis now sends the submitted SQL through the shared privacy filter and skips that redundant catalog operation. The graph limits cumulative tool calls and serialized context, rejects malformed tool identifiers, allows one repair turn for malformed provider output and handles unknown tools and invalid arguments per call. The workflow deadline and iteration cap also cover recovery. Rate-limit messages preserve the provider signal without assuming a free plan or daily quota.

The application retains tool results for final verification while sending row counts and column names, or a compact plan summary, to the next model turn. Schema grounding omits column defaults from model requests and filters foreign-key metadata by schema and column privileges. NL and Debug can ask a focused question before selecting executable SQL. Debug reports distinguish successful execution from confirmation of business intent. The interface displays clarification as a report and keeps query execution idle. Hindi and Telugu have localized server-owned evidence when a generated NL explanation is empty or in the wrong script.

### SQL optimization, verification and index advice

- PostgreSQL AST rules now recognize more scalar COUNT existence tests, redundant DISTINCT in a restricted EXISTS projection, and integer addition by zero in simple filters. The last rule can expose a plain indexed column to PostgreSQL. Raw model rewrites stay advisory in Optimize.
- Eligibility is deliberately narrow. Rules check the AST, catalog, integer types, search path, table kind, inheritance and row policies. Multi-row verification compares prepared result names and types, then compares complete integer/NULL tuples with multiplicity in one repeatable-read, read-only transaction. Ordered results require sequence equality. Limits, offsets, volatile expressions, custom types, unsupported operators and projections are outside the multi-row rule. A mismatch, exception or resource limit retains the original SQL. One matching snapshot is evidence on that dataset.
- Sequential-scan evidence and catalog checks still gate DDL advice. A narrow plain-column projection can produce an INCLUDE suggestion. Aliased column lists are excluded. A broad measured filter can suppress an index suggestion, and recommendations describe storage and write costs. Covering columns are optional design candidates, with no assertion that an index-only scan will occur. Automatic join elimination, date/time rewrites and arbitrary AI substitutions remain outside these proven rules.
- Added regressions exercise NULLs, duplicate multiplicity, sort direction, changed result types, row budgets and excluded statement shapes. No index was applied to an existing workspace.

### Security, privacy and observability

The review used the resource-limiting guidance in [OWASP API4](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/). JSON bodies are bounded before parsing, including streamed requests. Avatar uploads retain their existing independent limit. Per-worker admission control caps active and waiting SQL/agent/chat requests and returns 503 with Retry-After when saturated. PostgreSQL receives statement and lock timeouts. Startup checks now also reject workspace roles with schema creation or public table write privileges. Account and workspace fixtures use separate databases and roles.

The shared privacy module handles provider context, SQL diagnostics, tool traces and history fields. Site-specific structured keys can be added via SENSITIVE_FIELD_NAMES. Public validation errors omit submitted values and internal contexts. Structured telemetry records server-generated request and workflow IDs, route templates, elapsed times, tool activity, token counts when supplied by the agent provider, status and pool occupancy. X-Request-ID correlates responses. The existing health check is complemented by /ready, which checks both pools within two seconds and returns 503 when degraded. Detailed telemetry is available to the server log operator. There is no public metrics exporter. Free-form detection has false positives and false negatives. Local SQL output, authorized account exports and independently configured server/access logs need appropriate handling.

The legacy runtime inventory contained 53 advisory records across eight packages. The project now pins the tested FastAPI, Uvicorn, LangGraph, LangChain Core/Groq, Pydantic, HTTPX and dotenv releases and removes unused top-level LangChain and SQLAlchemy dependencies. An isolated installation was used for verification. The final backend audit queried 65 resolved distributions including enabled extras with zero reported advisories. Npm updates and a compatible DOMPurify override cleared the frontend audit. The initial attempt to upgrade Monaco did not build with its existing module imports and still resolved an affected sanitizer. The final build retains the compatible editor version. Audits are point-in-time package checks.

### Engineering evidence and reproduction

From the repository root, install backend/requirements.txt into a fresh Python 3.11 environment. Test tools include Playwright, requests, cryptography, psutil, coverage, Bandit and pip-audit. Set SQLAGENT_TEST_PG_BIN to a local PostgreSQL binary directory. In frontend, install from the lockfile, set VITE_API_URL to / for the fixture build, then run npm run build and npm run lint. Set SQLAGENT_TEST_DIST to the absolute build directory. All database measurements provision a new temporary loopback cluster. The benchmark has no existing-database argument.

| Command | Evidence |
|---|---|
| python -B -m unittest discover -s backend/tests -v | Backend unit, API and temporary PostgreSQL regressions |
| python -B -m unittest discover -s frontend/tests -v | Production build, HTTP fixtures, full-stack Edge, account, visual and accessibility checks |
| node --test frontend/tests/preferences.test.js frontend/tests/state.test.js | Frontend state and preference tests |
| python engineering/phase6/measure.py | results.json with script-driven graph evaluation, plans, verification and request load |
| python engineering/phase6/provider_eval.py | provider-fixture.json using the existing browser suite's deliberately limited provider |
| SQLAGENT_TEST_LIVE_GROQ=1, then python engineering/phase6/provider_eval.py | provider-live.json with the same independent expectations and genuine provider responses |
| python engineering/phase6/browser_timings.py | Chromium production-build measurements with fresh contexts |
| python engineering/phase6/audit.py | Public package versions and advisory IDs in python-audit.json |

Live tests use the application configuration loader. No credential export is required. To reproduce the authenticated six-mode flow and language checks, enable SQLAGENT_TEST_LIVE_GROQ only for the test process and run frontend unittest discovery with -p test_stack_browser.py -k test_five_modes -k test_ai_preference_language. For alternate engines install the matching Playwright browser and set SQLAGENT_TEST_BROWSER to chromium, firefox or webkit. The screenshot baselines remain Edge-specific.

### Evaluation and database results

The scripted graph suite passed all 15 expectations. It covers tool recovery, provider failure, clarification, an invalid reference, DDL rejection, CTEs, a window correction, NULL duplicates, Query analysis, chat history and three languages. These cases exercise server behavior with controlled model outputs. A separate seven-case signed-in API dataset scores independently specified row values, validation, preservation, verified rewrite or clarification. The fixture provider met 3/7 expectations. Its fixed fallback SQL does not solve grouping, NL aggregation, Auto windows or ambiguity. The authenticated provider met 7/7, with six valid executable final SELECTs, both Debug corrections, one verified multi-row rewrite, and one clarification without execution. No missing table/column SQLSTATE was observed on these seven live flows. This is a small observed error proxy, not an estimate of general hallucination frequency. Provider-selected tools and case latency are recorded per case. An acceptable tool sequence can vary by question. The benchmark does not assert a universal tool-selection accuracy score.

PostgreSQL 18.1 ran on a 12-logical-CPU Windows host with 128 MB shared buffers and 4 MB work_mem. Each of three synthetic table sizes had one warm-up and seven measured EXPLAIN ANALYZE runs per query, alternating traversal order. Values below are median server execution times in milliseconds. Verification includes a catalog check and a separate execution comparison. Its cost is additional to the displayed query timings. The JSON also records planning time, shared hits, percentiles, sorting, range and join/aggregation workloads.

| Rows | Original COUNT | EXISTS | Original integer expression | Plain integer filter | COUNT verification wall time |
|---:|---:|---:|---:|---:|---:|
| 10,000 | 0.486 | 0.024 | 0.646 | 0.022 | 31.217 |
| 100,000 | 4.364 | 0.019 | 6.510 | 0.024 | 37.998 |
| 1,000,000 | 96.956 | 0.058 | 101.441 | 0.051 | 166.342 |

The load harness calls the real FastAPI agent handler via ASGI, with actual graph execution, admission control, PostgreSQL and a fixture provider. It excludes browser/network transport and private account/history middleware. Three waves at each level produced 273 responses with zero failures or busy rejections. The connection pool returned to idle after each level. Median, p95, p99, sampled pool occupancy, client process CPU seconds and sampled process RSS are in results.json. Throughput is noisy at these short run lengths.

| Concurrent requests | Responses/s | Median ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|
| 1 | 63.84 | 13.29 | 20.33 | 20.33 |
| 5 | 40.87 | 114.56 | 156.38 | 156.38 |
| 10 | 39.86 | 151.91 | 484.53 | 485.65 |
| 25 | 163.35 | 121.39 | 145.40 | 145.66 |
| 50 | 149.78 | 187.51 | 367.04 | 375.02 |

### Frontend measurements and compatibility

The workspace and settings now load on demand. The retained results table is memoized, has an accessible name and can be distinguished from tables in AI reports. Editor submissions use an immediate in-flight guard. AI and database panels use one error formatter. Explicit SQL token colors improve Monaco contrast. The worker, SQL contribution, themes, editing commands and undoable formatter remain available. Unused CodeMirror dependencies were removed. The production build no longer emits the Browserslist data-age notice. The Monaco chunk still exceeds the warning threshold.

| Production build asset | At start | Final |
|---|---:|---:|
| Entry JS, minified / gzip kB | 521.39 / 162.62 | 296.13 / 96.11 |
| Monaco JS, minified / gzip kB | 3643.28 / 929.69 | 3637.77 / 928.54 |
| Editor worker kB | 279.94 | 279.92 |

A matched control built from the final source with eager imports produced a 537.90 kB entry chunk. On the same local machine, Chromium used one warm-up and five fresh contexts per build. The table reports medians. Host load, browser scheduling and local database latency contribute to these measurements. Heap use rose by about 0.68 MB. These observations apply to this build and workload.

| Measurement | Eager control | Lazy workspace |
|---|---:|---:|
| Navigation to guest button, ms | 569.5 | 373.0 |
| Guest entry to Monaco first visible line, ms | 2993.8 | 2612.9 |
| Switch to NL mode, ms | 106.7 | 79.1 |
| JS heap after switch, bytes | 17020096 | 17703904 |

Run node tests/eager-control.mjs from frontend with the same fixture VITE_API_URL. The script prints a temporary directory. Point SQLAGENT_TEST_DIST there with SQLAGENT_EAGER_CONTROL=1 and run the timing harness. Reset that flag and use the final build for the second run. Both browser JSON files contain individual observations.

### Verification and modified files

Backend discovery passed 26 tests in 22.736 seconds with 56% statement coverage of the backend excluding tests. The coverage run excludes the separate browser/API processes. The 100,000-row regression originally timed out under concurrent instrumentation. The cursor now fetches retained rows and moves over the remainder server-side to preserve the total. The benchmark table above records the earlier run before this cursor change. Six frontend unit tests, ESLint and the production build passed. The live case dataset recorded a median API wall time of 6312.91 ms, including provider and database work. Provider-only latency and token counts are observable when supplied, with no aggregate token cost inferred.

Chromium, Firefox and WebKit each passed two fixture checks covering the account lifecycle across mobile/desktop viewports and the full SQL, chat, copy and restore flow. WebKit initially exposed an incomplete clipboard mock. The updated test supplies the async write API Monaco expects. A live test initially selected a cell in both the AI report and the query result. Assertions now target the labeled result table. Tests use simulated clipboard access. The separate authenticated Hindi and Telugu regression passed after a missing local-language explanation led to adding a verified-result fallback. A provider 429 and an incomplete Debug response also occurred in earlier attempts. The graph now requests a corrected format once when required final SQL is missing.

Bandit scanned application Python source with zero scan errors. Seven B608 findings involved internally selected identifiers or fixed SQL fragments with separately bound request values. One B104 flagged the existing configurable bind address. One B110 flagged the optional plan fallback which records an unavailable plan. These findings remain visible for review. The frontend checks cover origin protection, session state, private activity, duplicate requests, revision conflicts and account workflows through disposable fixtures. Operational security still depends on role grants, callable database functions and external configuration.

- Backend changes span config.py, requirements.txt, main.py, auth/store.py, history_repo.py, middleware/safety.py, agent/{graph,nodes,state,tools}.py, routes/{agent,chat,library,query}.py, services/{db,optimization,privacy,report_language,schema,telemetry}.py and tests/test_phase1.py.
- Frontend changes span package.json and its lockfile, src/api/errors.js, components/{Access,AIPanel,BottomPanel,EditorPanel,SqlEditor}.jsx and tests/{browser_engine,design_cases,preference_cases,test_browser,test_stack_browser}.py plus tests/eager-control.mjs.
- The engineering/phase6 directory contains the evaluation and benchmark harnesses, versioned datasets, timing measurements and advisory inventories. This report was extended in place.
- Updated dependencies require a refreshed Python environment and npm install from the lockfile. Optional settings default to AGENT_MAX_TOOL_CALLS=20, AGENT_CONTEXT_CHARS=64000, VERIFICATION_MAX_ROWS=2000, VERIFICATION_TIMEOUT_SECONDS=5 and EXECUTION_SLOTS=16. The custom sensitive field list defaults to empty. Role checks can stop startup where a workspace role can create objects or write public data. No existing role grants or user data were modified.

### Acceptance evidence and limits

The final Edge run passed 19 tests in 174.777 seconds. All 16 coarse visual comparisons passed and axe reported zero selected-rule violations in six scanned states. A previous scan flagged Monaco token contrast. Explicit operator, delimiter, numeric and identifier colors addressed that finding. A missing final SQL section now gets one format repair within the existing graph limits. Git diff whitespace checks passed.

The six-mode authenticated flow passed together in an earlier 66.787-second run. On the latest complete attempt, Query analysis and plans, Debug, Optimize, Explain, NL generation, copy, restoration and persistent two-turn chat passed. The Auto request then received HTTP 429. This attempt counts as a failed combined run. Live concurrency stress was omitted after the provider throttled sequential requests.

These measurements exclude physical devices, manual screen-reader use, real microphone and OS notification delivery, production workloads, and a full database outage/restart exercise. Session, access-control and failure-path coverage is bounded to the documented fixtures. There is no independent penetration test or full WCAG certification. Additional optimization opportunities involving date boundaries, complex join paths, arbitrary CTEs and correlated expressions require specific semantic guards. Phase 7 infrastructure, production deployment and activation of external identity or delivery services remain outside this work.

**Phase 6 status, 14 December 2026.** The focused authenticated Auto rerun passed in 29.761 seconds, including the expected row and saved mode. All six live paths have passing evidence across runs. Local implementation and the scoped regression gates are complete, with provider throttling still affecting repeatability. Broader reliability and security validation remains partial as described above. No existing user database was used for these tests.
