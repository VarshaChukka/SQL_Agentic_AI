"""Allowlisted private preferences and request-scoped model presentation instructions."""
import json
from contextvars import ContextVar
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field

class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    theme: Literal["system","light","dark"] = "system"
    locale: Literal["en","hi","te"] = "en"
    language: Literal["auto","en","hi","te"] = "auto"
    detail: Literal["concise","balanced","detailed"] = "balanced"
    expertise: Literal["beginner","intermediate","advanced"] = "intermediate"
    formatting: Literal["preserve","uppercase","lowercase"] = "preserve"
    voice: bool = False
    security_events: bool = True
    completion_events: bool = True
    email_alerts: bool = False
    browser_alerts: bool = False
    store_queries: bool = True
    store_chats: bool = True
    query_days: int = Field(default=90,ge=1,le=3650)
    chat_days: int = Field(default=90,ge=1,le=3650)
    guest_transfer: Literal["ask","discard"] = "ask"

def values(raw, maximum):
    data = Preferences().model_dump()
    data.update(json.loads(raw or "{}"))
    for field in ("query_days","chat_days"):
        data[field] = min(maximum,data[field])
    return data

presentation = ContextVar("presentation",default="")

def instructions(p):
    language = {"auto":"the user's language","hi":"Hindi","te":"Telugu","en":"English"}[p["language"]]
    return (f"Write explanatory prose in {language}, with {p['detail']} detail for a {p['expertise']} reader. "
            f"SQL keyword style for newly generated SQL: {p['formatting']}. Keep required headings, tool calls, "
            "identifiers, original SQL, literal values and code intact. All safety and evidence rules still apply.")

async def notify(c,lib,kind,key=None):
    flag = "completion_events" if kind=="execution_finished" else "security_events"
    await c.execute("""INSERT INTO account.notifications(library_id,event_key,kind,email_pending)
        SELECT id,$2,$3,coalesce((preferences->>'email_alerts')::boolean,false) AND $3<>'execution_finished' FROM account.libraries WHERE id=$1 AND COALESCE((preferences->>$4)::boolean,true)
        ON CONFLICT DO NOTHING""",lib,key or uuid4(),kind,flag)
    await c.execute("""DELETE FROM account.notifications WHERE library_id=$1 AND id IN
        (SELECT id FROM account.notifications WHERE library_id=$1 ORDER BY id DESC OFFSET 100)""",lib)

async def member_event(c,user,kind):
    lib = await c.fetchval("""INSERT INTO account.libraries(user_id) VALUES($1)
        ON CONFLICT(user_id) DO UPDATE SET user_id=excluded.user_id RETURNING id""",user)
    await notify(c,lib,kind)

async def deliver_pending(pool):
    from auth import providers
    if not providers.available("email"):
        return
    # Claim before delivery to avoid duplicate mail after process interruption.
    async with pool.acquire() as c,c.transaction():
        rows = await c.fetch("""WITH batch AS (
            SELECT n.id,i.value FROM account.notifications n JOIN account.libraries l ON l.id=n.library_id
            JOIN account.identities i ON i.user_id=l.user_id AND i.kind='email'
            WHERE n.email_pending AND (l.preferences->>'email_alerts')::boolean
            ORDER BY n.id LIMIT 8 FOR UPDATE OF n SKIP LOCKED)
            UPDATE account.notifications n SET email_pending=false FROM batch
            WHERE n.id=batch.id RETURNING batch.value,n.kind""")
    for row in rows:
        try:
            await providers.email_message(row["value"],"SQL Agent account activity",
                                          "Account event: "+row["kind"].replace("_"," ")+". Review your active sessions in Settings.")
        except Exception:
            import logging
            logging.getLogger(__name__).warning("Account notification email unavailable.")
