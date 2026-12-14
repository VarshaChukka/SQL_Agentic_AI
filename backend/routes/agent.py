"""
Agent routes — exposes the LangGraph agent via HTTP.
"""
import re
import asyncio
import asyncpg
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
from typing import Optional, Literal
from langchain_core.messages import HumanMessage, ToolMessage
import json
from uuid import uuid4
from services.telemetry import workflow_id, observe


from services.reporting import explanatory_text
from services.report_language import language, report_text
from services.privacy import clean
from services.sql_policy import validate_select
from services.optimization import (distinct_exists_rewrite, existence_rewrite, filter_columns,
                                   integer_predicate_rewrite, optimization_report)
from services import db, schema
from agent.graph import agent_graph
from agent.state import AgentState
from config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

router = APIRouter()


class AgentRequest(BaseModel):
    message: str = Field(max_length=16000)
    sql:     Optional[str] = Field(default=None, max_length=65536)
    mode: Literal["auto", "debug", "optimize", "explain", "nl_to_sql"] = "auto"

    @model_validator(mode="after")
    def validate_input(self):
        if self.mode in {"optimize", "explain", "debug"} and not (self.sql or "").strip():
            raise ValueError("SQL is required for this mode.")

        if self.mode == "nl_to_sql" and not self.message.strip():
            raise ValueError("Message cannot be empty in nl_to_sql mode.")

        if not self.message.strip() and not (self.sql or "").strip():
            raise ValueError("Message and SQL cannot both be empty.")

        return self

class AgentResponse(BaseModel):
    report: str
    final_sql: Optional[str] = None
    query_result: Optional[dict] = None
    execution_plan: Optional[list] = None
    steps: list = []
    iteration_count: int = 0
    status: str = "completed"


def _build_user_message(request: AgentRequest) -> str:
    mode_prompts = {
        "debug":     "Debug this SQL query. Find all errors, explain them, and provide a working fix.",
        "optimize":  "Optimize this SQL query for maximum performance. Analyze the execution plan and suggest improvements.",
        "explain":   "Explain what this SQL query does in plain English. Break it down step by step.",
        "nl_to_sql": "Convert this natural language question into a correct SQL query for the connected database.",
        "auto":      request.message,
    }
    base = mode_prompts.get(request.mode, request.message)
    msg  = base if request.mode == "auto" else f"{base}\n\nUser context: {request.message}"
    if request.sql:
        msg += f"\n\nSQL Query:\n```sql\n{request.sql}\n```"
    return msg


def _clean_error(raw: str) -> str:
    if "429" in raw or "rate_limit_exceeded" in raw.lower():
        wait_match = re.search(r'try again in ([0-9]+m[0-9.]+s|[0-9]+\.[0-9]+s)', raw, re.IGNORECASE)
        wait_time  = wait_match.group(1) if wait_match else "a few minutes"
        return f"AI provider rate limit reached. Please try again in {wait_time}."
    if "ECONNREFUSED" in raw or "connection refused" in raw.lower():
        return "Database connection refused. Check your DB_HOST and DB_PORT settings."
    if "password authentication" in raw.lower():
        return "Database authentication failed. Check DB_USER and DB_PASSWORD in .env."
    return raw


def _extract_steps(messages: list) -> list:
    steps = []
    tool_results = {}

    # Collect actual tool responses by their unique call IDs.
    for msg in messages:
        if isinstance(msg, ToolMessage):
            tool_results[msg.tool_call_id] = msg

    # Match each requested tool call with its response.
    for msg in messages:
        for tc in getattr(msg, "tool_calls", []) or []:
            call_id = tc.get("id")
            tool_name = tc.get("name")

            step = {
                "tool": tool_name,
                "input": tc.get("args", {}),
                "status": "skipped",
                "tool_call_id": call_id,
            }

            result = tool_results.get(call_id) if call_id else None

            if result is not None:
                content = result.content
                elapsed = result.additional_kwargs.get("duration_ms")
                if isinstance(elapsed, (int, float)):
                    step["duration_ms"] = elapsed

                # Tool results may be serialized JSON strings.
                if isinstance(content, str):
                    try:
                        content = json.loads(content)
                    except (json.JSONDecodeError, TypeError):
                        pass

                if getattr(result, "status", None) == "error":
                    step["status"] = "failed"

                elif isinstance(content, dict):
                    if content.get("error"):
                        step["status"] = "failed"
                        if content.get("sqlstate"):
                            step["sqlstate"] = content["sqlstate"]

                    elif content.get("is_safe") is False:
                        step["status"] = "blocked"

                    else:
                        step["status"] = "completed"

                else:
                    step["status"] = "unknown"

            steps.append(step)

    return steps


async def run_agent(request: AgentRequest):
    user_message = _build_user_message(request)

    initial_state: AgentState = {
        "messages":        [HumanMessage(content=user_message)],
        "original_sql":    request.sql,
        "mode":            request.mode,
        "current_sql":     request.sql,
        "query_result":    None,
        "execution_plan":  None,
        "schema_context":  None,
        "last_error":      None,
        "final_report":    None,
        "iteration_count": 0,
        "status": "running",
    }

    async def run_verified():
        token = workflow_id.set(uuid4().hex)
        try:
            with observe("agent.workflow"):
                state = await agent_graph.ainvoke(
                    initial_state, config={"recursion_limit": settings.agent_max_iterations * 2 + 5},
                )
                response = await finalize_response(request, state)
                response.steps = clean(response.steps)
                return response
        finally:
            workflow_id.reset(token)

    try:
        return await asyncio.wait_for(run_verified(), timeout=settings.agent_timeout_seconds)

    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504,
            detail={
                "status": "timeout",
                "message": (
                    "The agent exceeded its execution time "
                    f"limit of {settings.agent_timeout_seconds} "
                    "seconds."
                ),
            },
        )

    except Exception as e:
        logger.error(
            "Agent execution failed: %s",
            type(e).__name__,
        )

        description = _clean_error(str(e))

        if (
            "rate limit" in description.lower()
            or "rate_limit_exceeded" in str(e).lower()
            or getattr(e, "status_code", None) == 429
        ):
            raise HTTPException(
                status_code=429,
                detail=description if description.startswith("AI provider rate limit reached.") else "AI provider rate limit reached.",
            )

        if getattr(e, "status_code", None) is not None:
            raise HTTPException(
                status_code=502,
                detail={
                    "status": "provider_error",
                    "message": (
                        "The AI provider could not complete "
                        "the request."
                    ),
                },
            )

        raise HTTPException(
            status_code=500,
            detail="Agent execution failed.",
        )



async def finalize_response(request, state):
    steps = _extract_steps(state["messages"])
    response = AgentResponse(report=state.get("final_report") or "Analysis incomplete.",
                             steps=steps, iteration_count=state.get("iteration_count", 0),
                             status=state.get("status", "validation_failed"))
    # Explain and Optimize already verify the submitted SQL. A prose-only final
    # answer can use that same path without taking executable SQL from prose.
    if (response.status == "validation_failed" and request.mode in {"explain","optimize"}
            and request.sql and not state.get("current_sql") and state.get("final_report")):
        response.status = "completed"
    if response.status != "completed":
        if response.status == "validation_failed":
            response.report = "The agent did not provide a valid final SQL section."
        return response

    sql = state.get("current_sql")
    if request.mode in {"optimize", "explain"} and request.sql:
        sql = request.sql
    outputs = {msg.tool_call_id: msg for msg in state["messages"] if isinstance(msg, ToolMessage)}

    def tool_evidence(tool, arguments):
        for step in reversed(steps):
            if step["tool"] == tool and step["input"] == arguments:
                if step["status"] != "completed":
                    return {}
                content = outputs[step["tool_call_id"]].content
                return json.loads(content) if isinstance(content, str) else content
        return {}

    try:
        statement = validate_select(sql or "")
        rows = tool_evidence("run_query", {"sql": sql})
        if isinstance(rows.get("rows"), list) and isinstance(rows.get("columns"), list):
            response.query_result = rows
        if response.query_result is None:
            step = {"tool": "run_query", "input": {"sql": sql}, "status": "failed"}
            response.steps.append(step)
            response.query_result = await db.execute_sql(sql)
            step["status"] = "completed"
    except (ValueError, RuntimeError, TimeoutError) as exc:
        if getattr(exc,"sqlstate",None) and response.steps:
            response.steps[-1]["sqlstate"] = exc.sqlstate
        response.status = "validation_failed"
        response.report = f"Final SQL verification failed: {exc}"
        return response

    response.final_sql = sql
    if request.mode == "optimize":
        async def inspect(tool, fn, arguments, field):
            evidence = tool_evidence(tool, arguments).get(field)
            if isinstance(evidence, list):
                return evidence
            step = {"tool": tool, "input": arguments, "status": "failed"}
            response.steps.append(step)
            try:
                value = await fn(**arguments)
            except Exception:
                return None
            step["status"] = "completed"
            return value

        response.execution_plan = await inspect("run_explain_analyze", db.execute_explain, {"sql": sql}, "plan")
        key = filter_columns(statement)
        indexes = await inspect("get_indexes", schema.get_table_indexes, {"table_name": key[0]}, "indexes") if key else None
        baseline_plan = response.execution_plan
        candidate = existence_rewrite(statement)
        rule = "count_exists"
        if not candidate:
            candidate = distinct_exists_rewrite(statement)
            rule = "distinct_exists"
        if not candidate:
            candidate = integer_predicate_rewrite(statement)
            rule = "integer_predicate"
        verified = None
        if candidate:
            step = {"tool": "verify_equivalence", "input": {"sql": candidate[0]}, "status": "failed"}
            response.steps.append(step)
            try:
                verified = await asyncio.wait_for(db.verify_rewrite(sql, *candidate, integer_rows=rule=="integer_predicate"),
                                                  timeout=getattr(settings, "verification_timeout_seconds", 5))
            except (asyncpg.PostgresError, ValueError, RuntimeError, TimeoutError):
                verified = None
            if verified:
                verified["rule"] = rule
                step["status"] = "completed"
                response.final_sql = candidate[0]
                response.query_result = verified["rows"]
                response.execution_plan = verified["plan"]
        response.report = optimization_report(response.final_sql, statement, baseline_plan, indexes, verified)
    else:
        explanation = explanatory_text(response.report)
        if request.mode == "nl_to_sql":
            script = {"hi": r"[\u0900-\u097f]", "te": r"[\u0c00-\u0c7f]"}.get(language.get())
            if not explanation or (script and not re.search(script, explanation)):
                columns = ", ".join(response.query_result.get("columns", []))
                rows = response.query_result.get("total_count",response.query_result.get("row_count"))
                explanation = report_text("PostgreSQL returned {} rows. Result columns are {}.",rows,columns)
        if request.mode == "debug" and sql != request.sql:
            explanation += "\n\n" + report_text("PostgreSQL executed this correction. Confirm that the results match your intended business logic.")
        if request.mode == "explain" and state.get("current_sql") not in (None, sql):
            explanation = "The agent supplied a different statement. The original query was verified."
        response.report = f"{explanation}\n\n## Final SQL\n```sql\n{sql}\n```".strip()
        plan = tool_evidence("run_explain_analyze", {"sql": sql}).get("plan")
        if isinstance(plan, list) and plan:
            response.execution_plan = plan
    return response
