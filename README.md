<div align="center">

<img src="assets/hero.svg" alt="SQL Agentic AI — SQL debugging and agent evaluation" width="100%" />

[![Python](https://img.shields.io/badge/Python-3.10+-6979C9?style=flat-square&logo=python&logoColor=white)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-API-7762C5?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![SQLite](https://img.shields.io/badge/SQLite-In--memory-587DC9?style=flat-square&logo=sqlite&logoColor=white)](https://sqlite.org/) [![Docker](https://img.shields.io/badge/Docker-Container-8265C9?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)

**A lightweight environment for executing SQL actions, evaluating results and returning structured feedback to agents.**

[Overview](#overview) · [Architecture](#architecture) · [Getting started](#getting-started) · [API](#api-reference) · [Evaluation](#evaluation)

</div>

## Overview

SQL Agentic AI implements a SQL debugging environment with an OpenEnv configuration. It exposes natural-language tasks and database schemas through a FastAPI service, executes submitted SQL against an isolated in-memory SQLite database created on reset, and evaluates returned rows against predefined expected results.

The included rule-based agent demonstrates the observation–action–reward interaction pattern. The environment provides a foundation for experimenting with more advanced SQL agents; the current implementation does not perform LLM inference or reinforcement learning training.

## Key features

| Capability | Implementation |
|---|---|
| Progressive SQL tasks | Three predefined retrieval, filtering and join exercises |
| Environment reset | Recreates and seeds an in-memory database for the selected task |
| SQL execution | Executes submitted SQL and captures result rows or exceptions |
| Reward feedback | Exact-match and row-count-based partial scoring |
| Structured interaction | Pydantic action, observation and reward definitions |
| Agent evaluation | Rule-based inference script with per-task step and reward logs |
| Deployment | FastAPI, Uvicorn, Docker and OpenEnv metadata |

## Architecture

```mermaid
flowchart LR
 A[Rule-based agent] -->|POST reset| B[FastAPI]
 B --> C[SQL environment]
 C --> D[Task definitions]
 C --> E[(In-memory SQLite)]
 C -->|Observation| B
 B -->|Problem and schema| A
 A -->|POST step: SQL| B
 E -->|Result rows| C
 C --> F[Grader]
 F -->|Score and feedback| C
 C -->|Observation, reward, done, info| B
 classDef agent fill:#e8dfff,stroke:#8972c8,color:#30234d
 classDef service fill:#e0eaff,stroke:#7191ce,color:#233b65
 class A,F agent
 class B,C,D,E service
```

The API holds a single environment instance. Reset selects a task and executes its setup statements. Step executes the SQL action, grades the result, and returns a four-element JSON array. A perfect score marks the task complete; SQL exceptions return error feedback without completing the task.

## Task catalogue

| ID | Level | Objective | Example solution |
|---|---|---|---|
| 0 | Easy | Get all users | `SELECT * FROM users` |
| 1 | Medium | Get users with id > 1 | `SELECT * FROM users WHERE id > 1` |
| 2 | Hard | Join users and orders | `SELECT users.id, users.name, orders.amount FROM users JOIN orders ON users.id = orders.user_id` |

## Getting started

Clone the repository and install the dependencies:

```bash
git clone https://github.com/VarshaChukka/SQL_Agentic_AI.git
cd SQL_Agentic_AI
python -m venv .venv
```

Activate the environment (Windows CMD: `.venv\Scripts\activate`; macOS/Linux: `source .venv/bin/activate`), then run:

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) to interact with the API. Reset a task before submitting a query or requesting state.

### Docker

```bash
docker build -t sql-agentic-ai .
docker run --rm -p 7860:7860 sql-agentic-ai
```

The container serves the API on port 7860. The local scripts default to port 8000.

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Service message |
| GET | `/tasks` | List available task IDs and levels |
| POST | `/reset?task_id=0` | Initialize a task; invalid IDs return HTTP 400 |
| POST | `/step` | Execute and grade a SQL action |
| GET | `/state` | Current problem and schema |
| GET | `/grader` | Grading information message |
| GET | `/baseline` | Baseline execution guidance |

### Example interaction

```bash
curl -X POST "http://127.0.0.1:8000/reset?task_id=0"
curl -X POST "http://127.0.0.1:8000/step" -H "Content-Type: application/json" -d '{"sql_query":"SELECT * FROM users"}'
```

The following is the expected response for the seeded easy task (illustrative, not a recorded benchmark):

```json
[
  {"problem":"Get all users","db_schema":"users(id, name)","last_error":null,"query_result":"[(1, 'A'), (2, 'B')]"},
  {"score":1.0,"feedback":"Perfect"},
  true,
  {}
]
```

On Windows CMD, use Swagger UI or escape the JSON double quotes when using curl.

## Evaluation

<img src="assets/rewards.svg" width="100%" alt="Reward levels: 1.0 perfect, 0.7 same row count, 0.3 nonempty result, 0.0 incorrect or SQL error" />

The grader checks exact Python list equality first, then compares row counts, then checks whether the result is nonempty. Partial rewards are heuristic and do not guarantee semantic correctness. Row ordering affects exact equality.

### Agent runner

`inference.py` resets and attempts each of the three tasks once, using keyword-based SQL generation. It logs task start, action, reward, completion and task end. It reads `API_BASE_URL` (default `http://127.0.0.1:8000`), `MODEL_NAME` (default `gpt-4.1-mini`) and requires `HF_TOKEN` at startup. Despite initializing an OpenAI client, it does not call the model. The token requirement is therefore unnecessary for the implemented generation logic; remove the unused client initialization in a future code cleanup rather than supplying a real secret solely for this baseline.

### Testing and known issues

- `test_all.py` contains checks for task listing, reset, query scoring, state and invalid task handling.
- `baseline/run_agent.py` and `test_all.py` still call reset using GET. Change these calls to POST before running them; the invalid-task check should explicitly assert HTTP 400.
- No measured benchmark or verified test-pass rate is included in the supplied repository.

## Project structure

```text
SQL_Agentic_AI/
├── app/
│   ├── main.py          # FastAPI routes
│   ├── env.py           # Environment lifecycle and execution
│   ├── tasks.py         # Task setup and expected results
│   ├── grader.py        # Reward calculation
│   └── models.py        # Pydantic schemas
├── baseline/
│   └── run_agent.py     # Rule-based baseline
├── server/
│   └── app.py           # Uvicorn entry point (7860)
├── inference.py         # Agent evaluation logs
├── test_all.py          # API smoke checks
├── openenv.yaml         # Environment metadata
├── pyproject.toml       # Package configuration
├── requirements.txt    # Runtime dependencies
├── uv.lock              # Dependency lockfile
└── Dockerfile           # Container configuration
```

## Limitations and future directions

The current environment is a small prototype with three fixed tasks, one shared environment instance, unrestricted SQL execution against the temporary database, and heuristic rewards. It is not designed for untrusted multi-user production workloads. Potential extensions include session isolation, read-only query enforcement, execution limits, semantic result comparison, additional tasks, and a genuine LLM-based agent that retries using feedback.

---
<div align="center">

**Developed by [Varsha Sri Chukka](https://github.com/VarshaChukka)**

SQL · AI agents · Environment engineering

</div>
