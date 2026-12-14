import asyncio
import base64
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ValidationError
from PIL import Image, UnidentifiedImageError

from auth import store
from auth.routes import member, workspace
import history_repo as repo
from preferences import Preferences, values

router = APIRouter(prefix="/settings")

async def library(s=Depends(workspace)):
    return await repo.library(s)

async def account_library(s=Depends(member)):
    return await repo.library(s)

async def settings(c,lib):
    row = await c.fetchrow("SELECT revision,preferences,avatar IS NOT NULL AS has_avatar FROM account.libraries WHERE id=$1",lib)
    return {"layout_id":str(lib),"revision":row["revision"],"values":values(row["preferences"],repo.setting("days")),
            "has_avatar":row["has_avatar"],"max_days":repo.setting("days"),
            "limits":{key:repo.setting(key) for key in ("query_limit","thread_limit","message_limit","rows","field_bytes")}}

@router.get("")
async def read(lib=Depends(library)):
    return await settings(store.pool,lib)

class Changes(BaseModel):
    revision: int = Field(ge=0)
    changes: dict
    reset: bool = False

@router.patch("")
async def update(data:Changes,lib=Depends(library)):
    async with store.pool.acquire() as c,c.transaction():
        row = await c.fetchrow("SELECT preferences,revision FROM account.libraries WHERE id=$1 FOR UPDATE",lib)
        if row["revision"]!=data.revision:
            raise HTTPException(409,"Settings changed. Reload and try again.")
        prefs = {} if data.reset else {**json.loads(row["preferences"]),**data.changes}
        try:
            Preferences.model_validate(prefs)
        except ValidationError:
            raise HTTPException(422,"Invalid preference name or value.")
        if any(prefs.get(k,1)>repo.setting("days") for k in ("query_days","chat_days")):
            raise HTTPException(422,"Retention exceeds the server limit.")
        await c.execute("UPDATE account.libraries SET preferences=$2::jsonb,revision=revision+1 WHERE id=$1",lib,json.dumps(prefs))
        if data.reset or data.changes.get("email_alerts") is False:
            await c.execute("UPDATE account.notifications SET email_pending=false WHERE library_id=$1 AND email_pending",lib)
        return await settings(c,lib)

@router.get("/notifications")
async def alerts(lib=Depends(library)):
    return [dict(r) for r in await store.pool.fetch("SELECT id,kind,created_at,seen FROM account.notifications WHERE library_id=$1 ORDER BY id DESC",lib)]

@router.post("/notifications/read")
async def mark(lib=Depends(library),id:int|None=None):
    await store.pool.execute("UPDATE account.notifications SET seen=true WHERE library_id=$1 AND ($2::bigint IS NULL OR id=$2)",lib,id)
    return {"ok":True}

@router.delete("/notifications/{id}")
async def dismiss(id:int,lib=Depends(library)):
    await store.pool.execute("DELETE FROM account.notifications WHERE library_id=$1 AND id=$2",lib,id)
    return {"ok":True}

def thumbnail(raw):
    try:
        with Image.open(io.BytesIO(raw),formats=["PNG","JPEG","WEBP"]) as im:
            if im.width*im.height>4000000 or getattr(im,"n_frames",1)!=1:
                raise ValueError()
            im.load()
            im.thumbnail((256,256))
            out = io.BytesIO()
            im.convert("RGB").save(out,format="JPEG",quality=85)
            return out.getvalue()
    except (OSError,ValueError,UnidentifiedImageError,Image.DecompressionBombError):
        raise HTTPException(422,"Choose a static PNG, JPEG or WebP under four megapixels.")

@router.put("/avatar")
async def upload(request:Request,lib=Depends(account_library)):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>2*1024*1024:
            raise HTTPException(413,"Maximum image size is 2 MiB.")
        raw.extend(chunk)
    img = await asyncio.to_thread(thumbnail,raw)
    await store.pool.execute("UPDATE account.libraries SET avatar=$2 WHERE id=$1",lib,img)
    return {"ok":True}

@router.get("/avatar")
async def image(lib=Depends(account_library)):
    data = await store.pool.fetchval("SELECT avatar FROM account.libraries WHERE id=$1",lib)
    if data is None:
        raise HTTPException(404,"No profile picture.")
    return Response(data,media_type="image/jpeg")

@router.delete("/avatar")
async def remove(lib=Depends(account_library)):
    await store.pool.execute("UPDATE account.libraries SET avatar=NULL WHERE id=$1",lib)
    return {"ok":True}

@router.delete("/activity/{scope}")
async def clear(scope:str,lib=Depends(account_library)):
    if scope not in ("queries","chats","all"):
        raise HTTPException(422,"Unknown activity type.")
    async with store.pool.acquire() as c,c.transaction():
        if scope in ("queries","all"):
            await c.execute("DELETE FROM account.query_history WHERE library_id=$1",lib)
        if scope in ("chats","all"):
            await c.execute("DELETE FROM account.conversations WHERE library_id=$1",lib)
        if scope=="all":
            await c.execute("DELETE FROM account.notifications WHERE library_id=$1",lib)
    return {"ok":True}

@router.get("/export")
async def export(s=Depends(member)):
    lib = await repo.library(s)
    def pack(value):
        return json.dumps(jsonable_encoder(value),ensure_ascii=False,separators=(",",":"))
    async def stream():
        async with store.pool.acquire() as c,c.transaction(isolation="repeatable_read",readonly=True):
            prefs = await settings(c,lib)
            contacts = await c.fetch("SELECT kind,value FROM account.identities WHERE user_id=$1 AND kind<>'google'",s["user_id"])
            image = await c.fetchval("SELECT avatar FROM account.libraries WHERE id=$1",lib)
            header = {"name":s["name"],"contacts":[dict(r) for r in contacts],"preferences":prefs["values"],
                      "avatar_jpeg_base64":base64.b64encode(image).decode() if image else None}
            yield pack(header)[:-1]+',"queries":['
            first = True
            async for row in c.cursor("""SELECT * FROM account.query_history WHERE library_id=$1
                AND created_at>=now()-$2*interval '1 day' ORDER BY created_at,id""",lib,float(prefs["values"]["query_days"]),prefetch=4):
                yield ("" if first else ",")+pack(repo.detail(row))
                first = False
            yield '],"conversations":['
            first = True
            async for thread in c.cursor("""SELECT id,title,created_at,updated_at FROM account.conversations WHERE library_id=$1
                AND updated_at>=now()-$2*interval '1 day' ORDER BY created_at,id""",lib,float(prefs["values"]["chat_days"])):
                yield ("" if first else ",")+pack(dict(thread))[:-1]+',"messages":['
                first = False
                first_msg = True
                async for row in c.cursor("""SELECT role,content,context_sql,created_at,is_error,shortened FROM account.messages
                    WHERE conversation_id=$1 ORDER BY seq""",thread["id"],prefetch=8):
                    yield ("" if first_msg else ",")+pack(dict(row))
                    first_msg = False
                yield ']}'
            notes = await c.fetch("SELECT kind,created_at,seen FROM account.notifications WHERE library_id=$1 ORDER BY id",lib)
            yield '],"notifications":'+pack([dict(n) for n in notes])+'}'
    return StreamingResponse(stream(),media_type="application/json",headers={"Content-Disposition":'attachment; filename="sqlagent-data.json"'})
