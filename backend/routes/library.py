"""Authenticated execution and library endpoints."""
import asyncio
from datetime import datetime
from time import monotonic
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

import history_repo as repo
from services.report_language import language
from preferences import presentation, values, instructions, notify
from auth import store
from auth.routes import workspace
from services.sql_policy import validate_select
from routes import agent, chat, query

router = APIRouter()


async def owner(session=Depends(workspace)):
    lib = await repo.library(session)
    raw = await store.pool.fetchval("SELECT preferences FROM account.libraries WHERE id=$1",lib)
    prefs = values(raw,repo.setting("days"))
    token = presentation.set(instructions(prefs))
    lang = language.set(prefs["language"])
    try:
        yield lib
    finally:
        presentation.reset(token)
        language.reset(lang)


class Execute(query.QueryRequest):
    full: bool = False


async def capture(lib, key, mode, sql, message, operation):
    id, notes = await repo.reserve(lib,key or uuid4(),mode,sql,message)
    started = monotonic()
    snap = {"queryResult":None,"queryStatus":"success","agentStatus":"idle","sql":sql,
            "storageNotes":notes,"status":"success"}
    try:
        result = await operation(snap)
        result["history_id"] = str(id) if id else None
        return result
    except asyncio.CancelledError:
        snap.update(status="error", queryStatus="error", queryError="Request interrupted.")
        raise
    except Exception as exc:
        status = exc.status_code if isinstance(exc,HTTPException) else 500
        detail = exc.detail if isinstance(exc,HTTPException) else "Execution failed."
        error = detail.get("message","Execution failed.") if isinstance(detail,dict) else str(detail)
        snap.update(queryStatus="error",queryError=error,status="blocked" if status==403 else "error")
        if mode != "query":
            snap.update(agentStatus="error",agentError=error)
        raise
    finally:
        elapsed = (monotonic()-started)*1000
        if id:
            await repo.finish(lib,id,snap,elapsed)
        if elapsed>=10000:
            await notify(store.pool,lib,"execution_finished",key)


@router.post("/query/run")
@router.post("/history/run")
async def execute(data: Execute, lib=Depends(owner), request_id: UUID|None=Header(None,alias="Idempotency-Key")):
    async def run(snap):
        try:
            validate_select(data.sql)
        except ValueError as exc:
            raise HTTPException(400 if str(exc).startswith("Invalid PostgreSQL syntax") else 403,str(exc))
        result = await query.run_query(data)
        snap.update(queryResult=result,agentFinalSql=data.sql)
        if not data.full:
            return dict(result)
        plan, report = await asyncio.gather(query.explain_query(data),query.analyze_query(data),return_exceptions=True)
        if isinstance(plan,Exception):
            snap.update(planError=str(getattr(plan,"detail","Execution plan unavailable.")),status="error")
        else:
            snap["executionPlan"] = plan["plan"]
        if isinstance(report,Exception):
            snap.update(agentError=str(getattr(report,"detail","Analysis unavailable.")),agentStatus="error",status="error")
        else:
            snap.update(agentReport=report["analysis"],agentStatus="success")
        return {**result,"analysis":snap.get("agentReport"),"plan":snap.get("executionPlan"),
                "analysis_error":snap.get("agentError"),"plan_error":snap.get("planError")}
    return await capture(lib,request_id,"query",data.sql,data.sql,run)


@router.post("/agent/run")
async def assisted(data: agent.AgentRequest, lib=Depends(owner), request_id: UUID|None=Header(None,alias="Idempotency-Key")):
    async def run(snap):
        if data.sql:
            try:
                validate_select(data.sql)
            except ValueError as exc:
                if not str(exc).startswith("Invalid PostgreSQL syntax"):
                    raise HTTPException(403,str(exc)) from exc
        result = (await agent.run_agent(data)).model_dump()
        ok = result["status"]=="completed" and result["final_sql"] is not None
        snap.update(agentReport=result["report"],agentSteps=result["steps"],agentFinalSql=result["final_sql"],
                    sql=result["final_sql"] or data.sql or "",queryResult=result["query_result"],
                    executionPlan=result["execution_plan"],agentTermination=result["status"],
                    iterations=result["iteration_count"],agentStatus="success" if ok else "error")
        if result["status"] == "clarification_required":
            snap.update(queryStatus="idle",agentStatus="success")
        elif not ok:
            blocked = any(s.get("status")=="blocked" for s in result["steps"])
            snap.update(queryStatus="error",agentError=result["report"],queryError=result["report"],
                        status="blocked" if blocked else "error")
        elif not result["execution_plan"]:
            if data.mode!="optimize":
                try:
                    snap["executionPlan"] = result["execution_plan"] = (await query.explain_query(
                        query.QueryRequest(sql=result["final_sql"])))["plan"]
                except Exception:
                    pass
            if not result["execution_plan"]:
                snap.update(planError="Execution plan unavailable.",status="error")
                result["plan_error"] = snap["planError"]
        return result
    return await capture(lib,request_id,data.mode,data.sql or "",data.message,run)


class Removal(BaseModel):
    ids: list[UUID] = Field(default_factory=list,max_length=200)
    all: bool = False


@router.get("/history")
async def histories(lib=Depends(owner), q: str=Query("",max_length=256), mode: str=Query("",max_length=16),
                    start: datetime|None=None, end: datetime|None=None, offset: int=Query(0,ge=0),limit: int=Query(30,ge=1,le=100)):
    rows = await store.pool.fetch(f"""SELECT id,mode,status,created_at AS timestamp,left(
        CASE WHEN mode='nl_to_sql' THEN user_input ELSE original_sql END,200) AS preview
        FROM account.query_history WHERE library_id=$1 AND created_at>=now()-least($8::float,(SELECT (preferences->>'query_days')::int FROM account.libraries WHERE id=$1))*interval '1 day'
        AND ($2='' OR {repo.SEARCH} @@ plainto_tsquery('simple',$2))
        AND ($3='' OR mode=$3) AND ($4::timestamptz IS NULL OR created_at >= $4)
        AND ($5::timestamptz IS NULL OR created_at < $5)
        ORDER BY created_at DESC,id DESC LIMIT $6 OFFSET $7""",lib,q,mode,start,end,limit+1,offset,float(repo.setting("days")))
    return page(rows,limit)


def page(rows,limit):
    return {"items":[dict(r) for r in rows[:limit]],"more":len(rows)>limit}


@router.get("/history/{id}")
async def history(id:UUID,lib=Depends(owner)):
    r = await store.pool.fetchrow("""SELECT * FROM account.query_history WHERE library_id=$1 AND id=$2
        AND created_at>=now()-least($3::float,(SELECT (preferences->>'query_days')::int FROM account.libraries WHERE id=$1))*interval '1 day'""",lib,id,float(repo.setting("days")))
    if not r:
        repo.missing()
    return repo.detail(r)


@router.delete("/history/{id}")
async def delete_history(id:UUID,lib=Depends(owner)):
    if not await store.pool.fetchval("DELETE FROM account.query_history WHERE library_id=$1 AND id=$2 RETURNING true",lib,id):
        repo.missing()
    return {"deleted":1}


@router.post("/history/delete")
async def delete_many(data:Removal,lib=Depends(owner)):
    if data.all == bool(data.ids):
        raise HTTPException(422,"Select records or explicitly confirm clear-all.")
    result = await store.pool.execute("DELETE FROM account.query_history WHERE library_id=$1 AND ($2 OR id=ANY($3::uuid[]))",
                                      lib,data.all,data.ids)
    return {"deleted":int(result.split()[-1])}


class Transfer(BaseModel):
    accept: bool


@router.post("/history/transfer")
async def transfer(data:Transfer,session=Depends(workspace)):
    return await repo.transfer(session,data.accept)


class NewThread(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    title: str = Field(default="New chat",min_length=1,max_length=120)


class Rename(BaseModel):
    title: str = Field(min_length=1,max_length=120)
    revision: int = Field(ge=1)


async def ensure_thread(c,lib,id,title):
    if not await c.fetchval("SELECT coalesce((preferences->>'store_chats')::boolean,true) FROM account.libraries WHERE id=$1 FOR UPDATE",lib):
        raise HTTPException(409,"Conversation storage is disabled.")
    if await c.fetchval("SELECT true FROM account.conversations WHERE library_id=$1 AND id=$2",lib,id):
        return
    if await c.fetchval("SELECT count(*) FROM account.conversations WHERE library_id=$1",lib)>=repo.setting("thread_limit"):
        raise HTTPException(409,"Conversation limit reached. Delete a conversation to make room.")
    created = await c.fetchval("""INSERT INTO account.conversations(id,library_id,title) VALUES($1,$2,$3)
        ON CONFLICT DO NOTHING RETURNING true""",id,lib,repo.safe_text(title.strip() or "New chat",120)[0])
    if not created:
        repo.missing()


@router.post("/conversations",status_code=201)
async def new_thread(data:NewThread,lib=Depends(owner)):
    async with store.pool.acquire() as c,c.transaction():
        await ensure_thread(c,lib,data.id,data.title)
    return {"id":data.id}


@router.get("/conversations")
async def threads(lib=Depends(owner),q:str=Query("",max_length=256),offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100)):
    rows = await store.pool.fetch("""SELECT id,title,updated_at AS timestamp,created_at,revision
        FROM account.conversations c WHERE library_id=$1 AND updated_at>=now()-least($5::float,(SELECT (preferences->>'chat_days')::int FROM account.libraries WHERE id=$1))*interval '1 day'
        AND ($2='' OR to_tsvector('simple',title) @@ plainto_tsquery('simple',$2)
          OR EXISTS(SELECT 1 FROM account.messages m WHERE m.conversation_id=c.id AND
                to_tsvector('simple',m.content) @@ plainto_tsquery('simple',$2)))
        ORDER BY updated_at DESC,id DESC LIMIT $3 OFFSET $4""",lib,q,limit+1,offset,float(repo.setting("days")))
    return page(rows,limit)


async def thread(c,lib,id,lock=False):
    row = await c.fetchrow("""SELECT * FROM account.conversations WHERE library_id=$1 AND id=$2
        AND updated_at>=now()-least($3::float,(SELECT (preferences->>'chat_days')::int FROM account.libraries WHERE id=$1))*interval '1 day'""" + (" FOR UPDATE" if lock else ""),
        lib,id,float(repo.setting("days")))
    if not row:
        repo.missing()
    return row


@router.get("/conversations/{id}")
async def messages(id:UUID,lib=Depends(owner),after:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=200)):
    async with store.pool.acquire() as c,c.transaction(isolation="repeatable_read",readonly=True):
        conv = await thread(c,lib,id)
        rows = await c.fetch("""SELECT seq AS id,role,content,context_sql,is_error AS "isError",shortened,created_at
            FROM account.messages WHERE conversation_id=$1 AND seq>$2 ORDER BY seq LIMIT $3""",id,after,limit+1)
        return {**page(rows,limit),"title":conv["title"],"revision":conv["revision"]}


@router.patch("/conversations/{id}")
async def rename(id:UUID,data:Rename,lib=Depends(owner)):
    async with store.pool.acquire() as c,c.transaction():
        current = await thread(c,lib,id,True)
        if current["revision"]!=data.revision:
            raise HTTPException(409,"Conversation changed. Reload before renaming.")
        await c.execute("UPDATE account.conversations SET title=$3,revision=revision+1,updated_at=now() WHERE id=$1 AND library_id=$2",
                        id,lib,repo.safe_text(data.title.strip() or "New chat",120)[0])
    return {"id":id}


@router.delete("/conversations/{id}")
async def delete_thread(id:UUID,lib=Depends(owner)):
    if not await store.pool.fetchval("DELETE FROM account.conversations WHERE library_id=$1 AND id=$2 RETURNING true",lib,id):
        repo.missing()
    return {"deleted":1}


class Turn(chat.ChatRequest):
    message: str = Field(min_length=1,max_length=16000)
    context_sql: str|None = Field(None,max_length=64000)
    conversation_id: UUID|None = None
    request_id: UUID = Field(default_factory=uuid4)
    temporary: bool = False
    create: bool = False


@router.post("/chat/send")
async def send(data:Turn,lib=Depends(owner)):
    if not data.message.strip():
        raise HTTPException(422,"Enter a message.")
    private = not await store.pool.fetchval("SELECT coalesce((preferences->>'store_chats')::boolean,true) FROM account.libraries WHERE id=$1",lib)
    if private or data.temporary:
        context = [chat.ChatMessage(role=m.role,content=m.content[:1500]) for m in data.history[-12:]]
        return await asyncio.wait_for(chat.send_message(chat.ChatRequest(message=data.message,context_sql=(data.context_sql or "")[:8000],history=context)),120)
    id,key = data.conversation_id or data.request_id,data.request_id
    content,short = repo.safe_text(data.message)
    sql,cut = repo.safe_text(data.context_sql)
    async with store.pool.acquire() as c,c.transaction():
        if not await c.fetchval("SELECT coalesce((preferences->>'store_chats')::boolean,true) FROM account.libraries WHERE id=$1 FOR UPDATE",lib):
            raise HTTPException(409,"Conversation storage preference changed. Retry.")
        if data.create or data.conversation_id is None:
            await ensure_thread(c,lib,id," ".join(content.split())[:80])
        conv = await thread(c,lib,id,True)
        if conv["pending"] and await c.fetchval("SELECT $1::timestamptz < now()-interval '5 minutes'",conv["pending_at"]):
            await c.execute("""INSERT INTO account.messages(conversation_id,request_id,role,content,is_error)
                VALUES($1,$2,'assistant','Reply interrupted.',true) ON CONFLICT DO NOTHING""",id,conv["pending"])
            await c.execute("UPDATE account.conversations SET pending=NULL,pending_at=NULL WHERE id=$1",id)
        elif conv["pending"]:
            raise HTTPException(409,"A reply is already in progress.")
        prior = await c.fetch("SELECT role,content,is_error,context_sql FROM account.messages WHERE conversation_id=$1 AND request_id=$2",id,key)
        if prior:
            prompt = next(r for r in prior if r["role"]=="user")
            answer = next((r for r in prior if r["role"]=="assistant"),None)
            if prompt["content"]!=content or prompt["context_sql"]!=sql or not answer:
                raise HTTPException(409,"Message identifier already used.")
            if answer["is_error"]:
                raise HTTPException(502,answer["content"])
            return {"reply":answer["content"],"conversation_id":id,"replayed":True}
        count = await c.fetchval("SELECT count(*) FROM account.messages WHERE conversation_id=$1",id)
        if count+2>repo.setting("message_limit"):
            raise HTTPException(409,"Message limit reached. Start a new chat.")
        recent = await c.fetch("""SELECT role,content FROM account.messages m WHERE conversation_id=$1 AND NOT EXISTS
            (SELECT 1 FROM account.messages e WHERE e.conversation_id=m.conversation_id AND e.request_id=m.request_id AND e.is_error)
            ORDER BY seq DESC LIMIT 12""",id)
        await c.execute("""INSERT INTO account.messages(conversation_id,request_id,role,content,context_sql,shortened)
            VALUES($1,$2,'user',$3,$4,$5)""",id,key,content,sql,short or cut)
        await c.execute("""UPDATE account.conversations SET pending=$2,pending_at=now(),updated_at=now(),revision=revision+1,
            title=CASE WHEN title='New chat' AND $3=0 THEN $4 ELSE title END WHERE id=$1""",id,key,count," ".join(content.split())[:80])
    context = [chat.ChatMessage(role=r["role"],content=r["content"][:1500]) for r in reversed(recent)]
    failure = None
    try:
        result = await asyncio.wait_for(chat.send_message(chat.ChatRequest(message=data.message,context_sql=sql[:8000],history=context)),120)
        answer = result["reply"]
    except Exception as exc:
        failure = exc if isinstance(exc,HTTPException) else HTTPException(502,"Chat provider unavailable.")
        answer = str(failure.detail)
    stored, shortened = repo.safe_text(answer)
    async with store.pool.acquire() as c,c.transaction():
        changed = await c.fetchval("""UPDATE account.conversations SET pending=NULL,pending_at=NULL,updated_at=now(),revision=revision+1
            WHERE id=$1 AND library_id=$2 AND pending=$3 RETURNING true""",id,lib,key)
        if not changed:
            repo.missing()
        await c.execute("""INSERT INTO account.messages(conversation_id,request_id,role,content,is_error,shortened)
            VALUES($1,$2,'assistant',$3,$4,$5)""",id,key,stored,failure is not None,shortened)
    if failure:
        raise failure
    return {"reply":answer,"conversation_id":id}
