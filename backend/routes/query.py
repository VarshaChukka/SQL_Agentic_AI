from services.privacy import safe_text
from preferences import presentation
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from services.reporting import explanatory_text
from services.db import execute_sql, execute_explain

router = APIRouter()


class QueryRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=65536)


async def run_query(request: QueryRequest):
    try:
        return await execute_sql(request.sql)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Database query timed out.")
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/explain")
async def explain_query(request: QueryRequest):
    try:
        plan = await execute_explain(request.sql)
        return {"plan": plan}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Database query timed out.")
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/schema")
async def get_schema(table: Optional[str] = None):
    from services.schema import get_full_schema
    try:
        return await get_full_schema(table)
    except Exception as e:
        raise HTTPException(status_code=503, detail="Schema unavailable.") from e


@router.post("/analyze")
async def analyze_query(request: QueryRequest):
    """AI insights for Query mode — called after results are returned."""
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage, SystemMessage
    from config import get_settings

    settings = get_settings()
    llm = ChatGroq(
        model="openai/gpt-oss-120b",
        api_key=settings.groq_api_key,
        temperature=0,
        max_tokens=2048,
        max_retries=1,
        timeout=settings.agent_timeout_seconds,
    )

    prompt = f"""Analyse this SQL query briefly.

```sql
{safe_text(request.sql)[0]}
```

Use EXACTLY this format (be concise, no repetition):

## 🔍 Query Summary
One sentence: what this query does.

## 📋 Details
- **Tables:** list tables used
- **Operation:** SELECT / JOIN / aggregate / subquery
- **Complexity:** Low / Medium / High — one reason why

Describe query structure only. Omit performance claims, timing estimates and index advice."""

    try:
        r = await llm.ainvoke([
            SystemMessage(content="You are a SQL expert. Be concise and avoid repeating yourself. "+presentation.get()),
            HumanMessage(content=prompt),
        ])
        return {"analysis": explanatory_text(r.content) or "Query executed. See Results and Execution Plan for details."}
    except Exception as e:
        raw = str(e)
        if "429" in raw or "rate_limit" in raw.lower():
            m = re.search(r'try again in ([0-9]+m[0-9.]+s|[0-9]+\.[0-9]+s)', raw, re.I)
            raise HTTPException(429, detail=f"Rate limit. Try again in {m.group(1) if m else 'a few minutes'}.")
        raise HTTPException(500, detail="Query analysis unavailable.")
