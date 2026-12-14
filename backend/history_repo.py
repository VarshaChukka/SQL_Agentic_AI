"""Private workspace library. Resource reads and writes always include the session-derived library."""
import json
import math
import re
from uuid import uuid4

from fastapi import HTTPException
from config import get_settings
from auth import store
from services.privacy import clean, safe_text

DEFAULTS = {"days":90, "rows":100, "field_bytes":65536, "query_limit":500,
            "thread_limit":100, "message_limit":400}
SEARCH = "to_tsvector('simple',original_sql || ' ' || user_input || ' ' || final_sql)"
def setting(name):
    return getattr(get_settings(), "history_" + name, DEFAULTS[name])


def encode(value):
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",",":"), allow_nan=False)


def bounded_snapshot(snapshot):
    saved = dict(snapshot)
    notes = list(saved.get("storageNotes", []))
    budget = setting("field_bytes")
    for field in ("agentReport","queryError","agentError","planError","agentFinalSql","sql","nlQuery"):
        if saved.get(field):
            saved[field], changed = safe_text(saved[field])
            if changed:
                notes.append(field + " shortened or redacted")
    plan = saved.get("executionPlan")
    if isinstance(plan,list) and plan and isinstance(plan[0],dict):
        saved["planMetrics"] = {k:plan[0][k] for k in ("Planning Time","Execution Time")
                                if isinstance(plan[0].get(k),(int,float)) and math.isfinite(plan[0][k])}
    for field in ("executionPlan","agentSteps"):
        value = saved.get(field)
        if value:
            sanitized = clean(value)
            if len(encode(sanitized).encode()) > budget:
                saved[field] = [] if field == "agentSteps" else None
                notes.append(field + " omitted (storage limit)")
            else:
                saved[field] = sanitized
                if sanitized != value:
                    notes.append(field + " shortened or redacted")
    result = saved.get("queryResult")
    if result is not None:
        columns = result.get("columns", [])
        rows = []
        used = len(encode(columns).encode())
        if used > budget:
            columns = []
            notes.append("column metadata omitted (storage limit)")
        total = result.get("total_count", result.get("row_count", len(result["rows"])))
        for row in result["rows"][:setting("rows")]:
            safe = clean(row)
            used += len(encode(safe).encode())
            if used > budget:
                break
            rows.append(safe)
            if safe != row and "result values shortened or redacted" not in notes:
                notes.append("result values shortened or redacted")
        if len(rows) < total:
            notes.append(f"Stored {len(rows)} of {total} result rows")
        saved["queryResult"] = {"rows":rows,"columns":clean(columns),"row_count":len(rows),
                                "total_count":total,"truncated":len(rows)<total}
    saved["storageNotes"] = list(dict.fromkeys(notes))
    return saved


async def library(session):
    user = session["user_id"]
    field = "user_id" if user else "guest_session"
    key = user or session["id"]
    async with store.pool.acquire() as conn:
        found = await conn.fetchval(f"SELECT id FROM account.libraries WHERE {field}=$1",key)
        if found:
            return found
        return await conn.fetchval(f"""INSERT INTO account.libraries({field},expires) VALUES($1,$2)
            ON CONFLICT({field}) DO UPDATE SET {field}=excluded.{field} RETURNING id""",
            key,None if user else session["expires"])


async def cleanup():
    days = setting("days")
    async with store.pool.acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM account.private_request_keys WHERE expires<=now()")
        await conn.execute("DELETE FROM account.libraries WHERE expires<=now()")
        await conn.execute("DELETE FROM account.query_history q USING account.libraries l WHERE l.id=q.library_id AND q.created_at < now()-least($1::float,coalesce((l.preferences->>'query_days')::int,$1))*interval '1 day'",float(days))
        await conn.execute("DELETE FROM account.conversations q USING account.libraries l WHERE l.id=q.library_id AND q.updated_at < now()-least($1::float,coalesce((l.preferences->>'chat_days')::int,$1))*interval '1 day'",float(days))
        await conn.execute("""UPDATE account.query_history SET status='error',
            snapshot=snapshot || '{"queryStatus":"error","queryError":"Execution was interrupted."}'::jsonb
            WHERE status='running' AND created_at<now()-interval '1 hour'""")


async def reserve(lib, key, mode, original, user_input):
    sql, shortened = safe_text(original)
    text, clipped = safe_text(user_input)
    notes = ["Original input shortened or redacted"] if shortened or clipped else []
    async with store.pool.acquire() as conn, conn.transaction():
        enabled = await conn.fetchval("SELECT coalesce((preferences->>'store_queries')::boolean,true) FROM account.libraries WHERE id=$1 FOR UPDATE",lib)
        if await conn.fetchval("SELECT true FROM account.private_request_keys WHERE library_id=$1 AND request_id=$2 AND expires>now()",lib,key):
            raise HTTPException(409,"This execution has already been submitted.")
        if not enabled:
            if await conn.fetchval("SELECT true FROM account.query_history WHERE library_id=$1 AND request_id=$2",lib,key):
                raise HTTPException(409,"This execution has already been submitted.")
            await conn.execute("DELETE FROM account.private_request_keys WHERE library_id=$1 AND expires<=now()",lib)
            if await conn.fetchval("SELECT count(*) FROM account.private_request_keys WHERE library_id=$1",lib)>=2048:
                raise HTTPException(429,"Temporary request limit reached.")
            await conn.execute("INSERT INTO account.private_request_keys(library_id,request_id) VALUES($1,$2)",lib,key)
            return None, []
        row = await conn.fetchrow("""INSERT INTO account.query_history(library_id,request_id,mode,original_sql,user_input,status,snapshot)
            VALUES ($1,$2,$3,$4,$5,'running',$6::jsonb) ON CONFLICT(library_id,request_id) DO NOTHING RETURNING id""",
            lib,key,mode,sql,text,encode({"storageNotes":notes}))
        if not row:
            raise HTTPException(409,"This execution has already been submitted. Open its history entry.")
        await conn.execute("""DELETE FROM account.query_history WHERE library_id=$1 AND id IN (
            SELECT id FROM account.query_history WHERE library_id=$1 AND status<>'running'
            ORDER BY created_at DESC,id DESC OFFSET $2)""",lib,setting("query_limit")-1)
        count = await conn.fetchval("SELECT count(*) FROM account.query_history WHERE library_id=$1",lib)
        if count > setting("query_limit"):
            raise HTTPException(429,"Too many simultaneous executions.")
        return row["id"], notes


async def finish(lib, id, snapshot, elapsed):
    value = bounded_snapshot(snapshot)
    await store.pool.execute("""UPDATE account.query_history SET snapshot=$3::jsonb, final_sql=$4,
        elapsed_ms=$5,status=$6 WHERE library_id=$1 AND id=$2""",
        lib,id,encode(value),value.get("agentFinalSql") or "",elapsed,value["status"])


def missing():
    raise HTTPException(404,"Resource unavailable.")


def detail(r):
    data = json.loads(r["snapshot"])
    return {**data,"id":r["id"],"timestamp":r["created_at"],"originalSql":r["original_sql"],
            "originalInput":r["user_input"],"sql":data.get("sql") or r["original_sql"],
            "nlQuery":r["user_input"] if r["mode"]=="nl_to_sql" else "",
            "activeMode":r["mode"],"mode":"nl" if r["mode"]=="nl_to_sql" else "sql",
            "status":r["status"],"elapsedMs":r["elapsed_ms"]}


async def transfer(session, accept):
    if not session["user_id"]:
        raise HTTPException(403,"Sign in to transfer guest history.")
    target = await library(session)
    async with store.pool.acquire() as c, c.transaction():
        source = await c.fetchval("SELECT id FROM account.libraries WHERE guest_session=$1 AND expires>now() FOR UPDATE",session["id"])
        if not source:
            return {"transferred": False}
        if accept:
            await c.execute("SELECT id FROM account.libraries WHERE id=$1 FOR UPDATE",target)
            for table,limit in (("query_history","query_limit"),("conversations","thread_limit")):
                count = await c.fetchval(f"SELECT count(*) FROM account.{table} WHERE library_id=ANY($1::uuid[])",[source,target])
                if count>setting(limit):
                    raise HTTPException(409,"Make room in your library before transferring.")
            if await c.fetchval("""SELECT EXISTS(SELECT 1 FROM account.query_history WHERE library_id=$1 AND status='running')
                OR EXISTS(SELECT 1 FROM account.conversations WHERE library_id=$1 AND pending_at>now()-interval '5 minutes')""",source):
                raise HTTPException(409,"Guest requests are finishing. Try again shortly.")
            await c.execute("""UPDATE account.query_history q SET request_id=gen_random_uuid()
                WHERE library_id=$1 AND EXISTS(SELECT 1 FROM account.query_history t WHERE t.library_id=$2 AND t.request_id=q.request_id)""",source,target)
            for table in ("query_history","conversations"):
                await c.execute(f"UPDATE account.{table} SET library_id=$2 WHERE library_id=$1",source,target)
        await c.execute("DELETE FROM account.libraries WHERE id=$1",source)
    return {"transferred":accept}
