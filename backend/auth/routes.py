from preferences import member_event
import hmac
import logging
import secrets
from uuid import UUID, uuid4

import asyncpg
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response

from auth import forms, providers, store
from config import get_settings

router = APIRouter()
logger = logging.getLogger(__name__)


def ip(req):
    return req.client.host if req.client else "unknown"


async def workspace(req: Request):
    session = await store.principal(req)
    if session["user_id"] is None:
        await store.limit("guest-work-ip", ip(req), 180, 600)
        await store.limit("guest-work-session", str(session["id"]), 90, 600)
    return session


async def member(req: Request):
    return await store.principal(req, member=True)


async def send_code(kind, destination, code):
    try:
        await providers.deliver(kind, destination, code)
    except Exception:
        logger.warning("Verification delivery failed for channel %s", kind)


async def send_budget(kind, dest, req):
    if not providers.available(kind):
        raise HTTPException(503, "Verification delivery is unavailable for this channel.")
    await store.limit("delivery-ip", ip(req), 30, 3600)
    await store.limit("delivery-hour", dest, 8, 3600)
    await store.limit("delivery-cooldown", dest, 1, 60)


def make_code(cid):
    code = f"{secrets.randbelow(1000000):06d}"
    return code, store.digest("otp:" + str(cid), code)


async def challenge(tasks, purpose, kind, dest, *, owner=None, sid=None, name=None, encoded=None, enabled=True):
    cid = uuid4()
    code, digest = make_code(cid)
    await store.pool.execute("""INSERT INTO account.challenges
        (id,purpose,kind,destination,user_id,session_id,name,pending_hash,digest,expires)
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,now()+interval '10 minutes')""",
        cid,purpose if enabled else "inactive",kind,dest,owner,sid,name,encoded,digest)
    if enabled:
        tasks.add_task(send_code, kind, dest, code)
    return {"challenge":str(cid),"message":"If eligible, a verification code will be delivered."}


@router.get("/options")
async def options():
    return {"google_client_id": get_settings().google_client_id}


@router.post("/register")
async def register(data: forms.Register, req: Request, tasks: BackgroundTasks):
    kind,dest = forms.normalize(data.identity)
    forms.password_pair(data.password, data.confirmation)
    await send_budget(kind,dest,req)
    encoded = await store.hash_password(data.password)
    exists = await store.pool.fetchval("SELECT true FROM account.identities WHERE kind=$1 AND value=$2",kind,dest)
    return await challenge(tasks,"register",kind,dest,name=data.name,encoded=encoded,enabled=not exists)


@router.post("/forgot")
async def forgot(data: forms.Identity, req: Request, tasks: BackgroundTasks):
    kind,dest = forms.normalize(data.identity)
    await send_budget(kind,dest,req)
    uid = await store.pool.fetchval("SELECT user_id FROM account.identities WHERE kind=$1 AND value=$2",kind,dest)
    return await challenge(tasks,"reset",kind,dest,owner=uid,enabled=uid is not None)


@router.post("/resend")
async def resend(data: forms.Challenge, req: Request, tasks: BackgroundTasks):
    await store.limit("resend-ip", ip(req), 12, 600)
    c = await store.pool.fetchrow("SELECT * FROM account.challenges WHERE id=$1 AND expires>now()",data.challenge)
    if c:
        await send_budget(c["kind"],c["destination"],req)
        code,digest = make_code(data.challenge)
        updated = await store.pool.fetchval("""UPDATE account.challenges SET sent_at=now(),digest=$2,attempts=0,
            expires=now()+interval '10 minutes' WHERE id=$1 AND expires>now() AND sent_at<=now()-interval '60 seconds'
            RETURNING true""",data.challenge,digest)
        if updated and c["purpose"] != "inactive":
            tasks.add_task(send_code,c["kind"],c["destination"],code)
    return {"message":"If eligible, a verification code will be delivered."}


async def complete(conn, c, data, req, response):
    purpose, uid = c["purpose"], c["user_id"]
    if c["session_id"]:
        current = await store.principal(req, member=True, conn=conn)
        if current["id"] != c["session_id"] or current["user_id"] != uid:
            raise HTTPException(403,"Verification belongs to another session.")
    if purpose == "register":
        uid = uuid4()
        await conn.execute("INSERT INTO account.users(id,name,password_hash) VALUES($1,$2,$3)",uid,c["name"],c["pending_hash"])
        await conn.execute("INSERT INTO account.identities(kind,value,user_id) VALUES($1,$2,$3)",c["kind"],c["destination"],uid)
        return await store.issue(conn,req,response,uid)
    if purpose == "reset":
        forms.password_pair(data.password,data.confirmation)
        still_owned = await conn.fetchval("SELECT true FROM account.identities WHERE user_id=$1 AND kind=$2 AND value=$3 FOR UPDATE",
                                         uid,c["kind"],c["destination"])
        if not still_owned:
            raise HTTPException(400,"Verification is no longer valid.")
        encoded = await store.hash_password(data.password)
        await member_event(conn,uid,"password_changed")
        await conn.execute("UPDATE account.users SET password_hash=$2,updated_at=now() WHERE id=$1",uid,encoded)
        await conn.execute("DELETE FROM account.sessions WHERE user_id=$1",uid)
        await conn.execute("DELETE FROM account.challenges WHERE user_id=$1",uid)
        await store.forget_current(conn,req)
        store.clear(response)
        return {"message":"Password reset. Sign in again."}
    if purpose == "identity":
        await conn.execute("""INSERT INTO account.identities(kind,value,user_id) VALUES($1,$2,$3)
            ON CONFLICT(user_id,kind) DO UPDATE SET value=excluded.value,verified_at=now()""",c["kind"],c["destination"],uid)
        await member_event(conn,uid,"contact_changed")
        await conn.execute("UPDATE account.users SET updated_at=now() WHERE id=$1",uid)
        await conn.execute("DELETE FROM account.challenges WHERE user_id=$1",uid)
        return {"message":"Verified contact updated."}
    if purpose == "delete":
        await conn.execute("""DELETE FROM account.challenges AS c USING account.identities AS i
            WHERE i.user_id=$1 AND c.kind=i.kind AND c.destination=i.value""",uid)
        await conn.execute("DELETE FROM account.users WHERE id=$1",uid)
        store.clear(response)
        return {"message":"Account deleted."}
    raise HTTPException(400,"Unknown verification request.")


@router.post("/verify")
async def verify(data: forms.Verify, req: Request, response: Response):
    await store.limit("verify-ip", ip(req), 40, 600)
    try:
        async with store.pool.acquire() as conn, conn.transaction():
            # Serialize recovery and identity changes before locking individual challenges.
            await conn.fetchval("""SELECT u.id FROM account.users u JOIN account.challenges c ON c.user_id=u.id
                WHERE c.id=$1 AND u.status='active' FOR UPDATE OF u""",data.challenge)
            c = await conn.fetchrow("""UPDATE account.challenges SET attempts=attempts+1
                WHERE id=$1 AND attempts<5 AND expires>now() AND (user_id IS NULL OR EXISTS
                    (SELECT 1 FROM account.users u WHERE u.id=user_id AND u.status='active')) RETURNING *""",data.challenge)
            if c and c["purpose"] != "inactive" and hmac.compare_digest(c["digest"],store.digest("otp:"+str(data.challenge),data.code)):
                result = await complete(conn,c,data,req,response)
                await conn.execute("DELETE FROM account.challenges WHERE id=$1",data.challenge)
                return result
    except asyncpg.UniqueViolationError:
        raise HTTPException(400,"Verification could not be completed.") from None
    raise HTTPException(400,"Invalid or expired verification code.")


@router.post("/login")
async def login(data: forms.Login, req: Request, response: Response):
    kind,dest = forms.normalize(data.identity)
    await store.limit("login-ip",ip(req),45,900)
    await store.limit("login-id",dest,10,900)
    async with store.pool.acquire() as conn, conn.transaction():
        u = await conn.fetchrow("""SELECT u.* FROM account.users u JOIN account.identities i ON i.user_id=u.id
            WHERE i.kind=$1 AND i.value=$2 AND u.status='active' FOR UPDATE OF u""",kind,dest)
        if not await store.matches(u["password_hash"] if u else None,data.password):
            raise HTTPException(401,"Invalid identity or password.")
        return await store.issue(conn,req,response,u["id"],data.remember)


@router.post("/guest")
async def guest(req: Request, response: Response):
    await store.limit("guest-ip",ip(req),12,3600)
    async with store.pool.acquire() as conn, conn.transaction():
        return await store.issue(conn,req,response,None)


@router.get("/me")
async def me(req: Request):
    s = await store.principal(req)
    contacts = await store.pool.fetch("SELECT kind,value FROM account.identities WHERE user_id=$1 AND kind<>'google'",s["user_id"])
    pending = s["user_id"] is not None and await store.pool.fetchval("""SELECT EXISTS(
        SELECT 1 FROM account.libraries l WHERE guest_session=$1 AND expires>now() AND
        (EXISTS(SELECT 1 FROM account.query_history WHERE library_id=l.id) OR
         EXISTS(SELECT 1 FROM account.conversations WHERE library_id=l.id)))""",s["id"])
    linked = await store.pool.fetchval("SELECT EXISTS(SELECT 1 FROM account.identities WHERE user_id=$1 AND kind='google')",s["user_id"])
    return {"google_connected":linked,"pending_guest":bool(pending),"session_id":str(s["id"]),"guest":s["user_id"] is None,"name":s["name"],
            "contacts":{r["kind"]:r["value"] for r in contacts}}


@router.post("/refresh")
async def refresh(req: Request, response: Response):
    await store.limit("refresh-ip",ip(req),100,600)
    return await store.rotate(req,response)


@router.post("/logout")
async def logout(req: Request, response: Response):
    async with store.pool.acquire() as conn:
        await store.forget_current(conn,req)
    store.clear(response)
    return {"message":"Signed out."}


@router.post("/logout-all")
async def logout_all(response: Response,s=Depends(member)):
    await store.pool.execute("DELETE FROM account.sessions WHERE user_id=$1",s["user_id"])
    store.clear(response)
    return {"message":"All devices signed out."}


@router.get("/sessions")
async def sessions(s=Depends(member)):
    rows = await store.pool.fetch("""SELECT id,created_at,last_active,client_info,refreshed_at,expires,id=$2 AS current
        FROM account.sessions WHERE user_id=$1 AND expires>now() ORDER BY created_at DESC""",s["user_id"],s["id"])
    return [dict(r) for r in rows]


@router.post("/sessions/revoke-others")
async def revoke_others(s=Depends(member)):
    await store.pool.execute("DELETE FROM account.sessions WHERE user_id=$1 AND id<>$2",s["user_id"],s["id"])
    return {"ok":True}


@router.delete("/sessions/{sid}")
async def revoke(sid: UUID,response: Response,s=Depends(member)):
    await store.pool.execute("DELETE FROM account.sessions WHERE user_id=$1 AND id=$2",s["user_id"],sid)
    if sid == s["id"]:
        store.clear(response)
    return {"message":"Session revoked."}


@router.patch("/profile")
async def profile(data: forms.Name,s=Depends(member)):
    async with store.pool.acquire() as c,c.transaction():
        await c.execute("UPDATE account.users SET name=$2,updated_at=now() WHERE id=$1",s["user_id"],data.name)
        await member_event(c,s["user_id"],"profile_changed")
    return {"message":"Profile updated."}


@router.post("/password")
async def password(data: forms.ChangePassword,req: Request,response: Response,s=Depends(member)):
    forms.password_pair(data.password,data.confirmation)
    await store.limit("password",str(s["user_id"]),8,600)
    async with store.pool.acquire() as conn, conn.transaction():
        encoded = await conn.fetchval("SELECT password_hash FROM account.users WHERE id=$1 FOR UPDATE",s["user_id"])
        if not await store.matches(encoded,data.current):
            raise HTTPException(400,"Current password is incorrect.")
        await member_event(conn,s["user_id"],"password_changed")
        await conn.execute("UPDATE account.users SET password_hash=$2,updated_at=now() WHERE id=$1",
                           s["user_id"],await store.hash_password(data.password))
        await conn.execute("DELETE FROM account.sessions WHERE user_id=$1",s["user_id"])
        await conn.execute("DELETE FROM account.challenges WHERE user_id=$1",s["user_id"])
    store.clear(response)
    return {"message":"Password changed. Sign in again."}


@router.post("/identity")
async def identity(data: forms.UpdateIdentity,req: Request,tasks: BackgroundTasks,s=Depends(member)):
    kind,dest = forms.normalize(data.identity)
    await store.limit("identity-change",str(s["user_id"]),8,600)
    encoded = await store.pool.fetchval("SELECT password_hash FROM account.users WHERE id=$1",s["user_id"])
    if encoded:
        if not await store.matches(encoded,data.current):
            raise HTTPException(400,"Current password is incorrect.")
    elif not await store.pool.fetchval("SELECT created_at>now()-interval '5 minutes' FROM account.sessions WHERE id=$1",s["id"]):
        raise HTTPException(403,"Sign in again with Google to change a contact.")
    await send_budget(kind,dest,req)
    other = await store.pool.fetchval("SELECT true FROM account.identities WHERE kind=$1 AND value=$2 AND user_id<>$3",
                                      kind,dest,s["user_id"])
    return await challenge(tasks,"identity",kind,dest,owner=s["user_id"],sid=s["id"],enabled=not other)


@router.post("/delete")
async def delete(data: forms.Delete,req: Request,tasks: BackgroundTasks,s=Depends(member)):
    kind,dest = forms.normalize(data.identity)
    if not await store.pool.fetchval("SELECT true FROM account.identities WHERE kind=$1 AND value=$2 AND user_id=$3",
                                     kind,dest,s["user_id"]):
        raise HTTPException(400,"Choose your verified email or phone number.")
    await send_budget(kind,dest,req)
    return await challenge(tasks,"delete",kind,dest,owner=s["user_id"],sid=s["id"])


@router.post("/google/nonce")
async def google_nonce(req: Request,response: Response):
    if not get_settings().google_client_id:
        raise HTTPException(503,"Google sign-in is unavailable.")
    await store.limit("google-ip",ip(req),40,600)
    nonce = secrets.token_urlsafe(32)
    await store.pool.execute("INSERT INTO account.google_nonces VALUES($1,now()+interval '5 minutes')",store.digest("google",nonce))
    store.cookie(response,"google",nonce,300)
    return {"nonce":nonce}


@router.post("/google")
async def google(data: forms.Google,req: Request,response: Response):
    if not get_settings().google_client_id:
        raise HTTPException(503,"Google sign-in is unavailable.")
    await store.limit("google-verify",ip(req),30,600)
    nonce = store.secret(req,"google")
    valid = await store.pool.fetchval("DELETE FROM account.google_nonces WHERE digest=$1 AND expires>now() RETURNING true",
                                     store.digest("google",nonce))
    if not valid:
        raise HTTPException(401,"Start Google sign-in again.")
    claims = await providers.google_claims(data.credential)
    if not hmac.compare_digest(nonce,claims.get("nonce","")) or not claims.get("sub") or claims.get("email_verified") is not True:
        raise HTTPException(401,"Google verification failed.")
    _, email = forms.normalize(claims.get("email",""))
    async with store.pool.acquire() as conn, conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended($1,0))",claims["sub"])
        uid = await conn.fetchval("SELECT user_id FROM account.identities WHERE kind='google' AND value=$1",claims["sub"])
        if uid is None:
            uid = uuid4()
            await conn.execute("INSERT INTO account.users(id,name) VALUES($1,$2)",uid,(claims.get("name") or email)[:120])
            await conn.execute("INSERT INTO account.identities(kind,value,user_id) VALUES('google',$1,$2)",claims["sub"],uid)
            if email.endswith("@gmail.com") or claims.get("hd"):
                inserted = await conn.fetchval("""INSERT INTO account.identities(kind,value,user_id) VALUES('email',$1,$2)
                    ON CONFLICT DO NOTHING RETURNING true""",email,uid)
                if not inserted:
                    raise HTTPException(409,"Use your existing sign-in method.")
        if not await conn.fetchval("SELECT status='active' FROM account.users WHERE id=$1 FOR UPDATE",uid):
            raise HTTPException(403,"Account unavailable.")
        store.cookie(response,"google","",0)
        return await store.issue(conn,req,response,uid,data.remember)
