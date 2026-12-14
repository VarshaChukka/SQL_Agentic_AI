import asyncio
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import asyncpg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException

from preferences import member_event
from config import get_settings
from services import db

pool = None
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe(32))
hash_slots = asyncio.Semaphore(4)


async def verify_isolation(workspace, auth):
    identity = await workspace.fetchrow("""
        SELECT current_user AS role, current_database() AS db, system_identifier AS cluster,
            (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb OR r.rolreplication OR r.rolbypassrls
             OR EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid)
             OR has_database_privilege(current_database(),'CREATE')
             OR has_schema_privilege('public','CREATE')
             OR EXISTS (
                 SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                 WHERE n.nspname='public' AND c.relkind IN ('r','p','v','f')
                   AND (c.relowner=r.oid OR has_table_privilege(c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
                        OR has_any_column_privilege(c.oid,'INSERT,UPDATE')))
            ) AS privileged
        FROM pg_roles r, pg_control_system() WHERE r.rolname=current_user
    """)
    safe = await auth.fetchval("""
        SELECT current_database() <> $1 AND current_user <> $2
           AND (SELECT datdba FROM pg_database WHERE datname=current_database()) <> (SELECT oid FROM pg_roles WHERE rolname=$2::name)
           AND system_identifier=$3 AND NOT has_database_privilege($2::name,current_database(),'CONNECT')
        FROM pg_control_system()
    """, identity["db"], identity["role"], identity["cluster"])
    if identity["privileged"] or not safe:
        raise RuntimeError("Workspace role or authentication database isolation is unsafe.")


async def start():
    global pool
    cfg = get_settings()
    if not cfg.auth_db_dsn or len(cfg.auth_pepper.encode()) < 32:
        raise RuntimeError("Configure an isolated authentication database and a strong AUTH_PEPPER.")
    if not cfg.auth_secure_cookies and (getattr(cfg, "env", "development") == "production"
            or cfg.frontend_url.split("://")[-1].split(":")[0] not in {"localhost", "127.0.0.1"}):
        raise RuntimeError("Secure cookies are required outside loopback development.")
    try:
        new_pool = await asyncpg.create_pool(cfg.auth_db_dsn, min_size=1, max_size=8, command_timeout=15)
    except Exception:
        raise RuntimeError("Could not establish the private account database connection.") from None
    try:
        async with db.pool.acquire() as workspace, new_pool.acquire() as auth:
            await verify_isolation(workspace, auth)
            async with auth.transaction():
                await auth.execute("SELECT pg_advisory_xact_lock(58130021)")
                for migration in ("001_accounts.sql", "002_history.sql", "003_preferences.sql"):
                    await auth.execute(Path(__file__).with_name(migration).read_text(encoding="utf-8"))
    except BaseException:
        await new_pool.close()
        raise
    pool = new_pool


async def stop():
    global pool
    if pool:
        await pool.close()
        pool = None


def digest(domain, value):
    return hmac.digest(get_settings().auth_pepper.encode(), (domain + ":" + value).encode(), hashlib.sha256)


async def hash_password(password):
    async with hash_slots:
        return await asyncio.to_thread(hasher.hash, password)


async def matches(encoded, password):
    async with hash_slots:
        try:
            result = await asyncio.to_thread(hasher.verify, encoded or dummy, password)
            return bool(encoded and result)
        except VerifyMismatchError:
            return False


async def limit(namespace, key, maximum, seconds):
    hits = await pool.fetchval("""
        INSERT INTO account.buckets AS b VALUES ($1,1,now()+$2::int*interval '1 second')
        ON CONFLICT(key) DO UPDATE SET hits=CASE WHEN b.expires<=now() THEN 1 ELSE b.hits+1 END,
          expires=CASE WHEN b.expires<=now() THEN excluded.expires ELSE b.expires END RETURNING hits
    """, digest(namespace, key), seconds)
    if hits > maximum:
        raise HTTPException(429, "Too many requests. Try again later.")
    if secrets.randbelow(128) == 0:
        for table in ("buckets", "sessions", "challenges", "google_nonces"):
            await pool.execute(f"DELETE FROM account.{table} WHERE expires<=now()")


def cookie_name(name):
    return ("__Host-" if get_settings().auth_secure_cookies else "") + "sqlagent_" + name


def cookie(response, name, value, max_age=None):
    response.set_cookie(cookie_name(name), value, max_age=max_age, secure=get_settings().auth_secure_cookies,
                        httponly=True, samesite="strict", path="/")


def clear(response):
    for name in ("access", "refresh", "google"):
        cookie(response, name, "", 0)


def secret(request, name):
    return request.cookies.get(cookie_name(name), "")[:256]


async def principal(request, member=False, conn=None):
    session = await (conn or pool).fetchrow("""
        SELECT s.id,s.user_id,s.expires,s.persistent,u.name FROM account.sessions s
        LEFT JOIN account.users u ON u.id=s.user_id WHERE access_hash=$1 AND access_until>now()
        AND expires>now() AND (s.user_id IS NULL OR u.status='active')
    """, digest("access", secret(request, "access")))
    if not session:
        raise HTTPException(401, "Session expired. Please sign in.")
    if member and not session["user_id"]:
        raise HTTPException(403, "An account is required.")
    await (conn or pool).execute("UPDATE account.sessions SET last_active=now() WHERE id=$1 AND (last_active IS NULL OR last_active<now()-interval '1 minute')",session["id"])
    return session


async def forget_current(conn, request):
    await conn.execute("""DELETE FROM account.sessions WHERE access_hash=$1 OR id IN
        (SELECT session_id FROM account.refresh_tokens WHERE digest=$2 AND NOT spent)""",
        digest("access", secret(request, "access")), digest("refresh", secret(request, "refresh")))


def client_description(agent):
    # Client-reported families only. Avoid retaining arbitrary header contents.
    browsers = (("Edg/","Edge"),("Firefox/","Firefox"),("Chrome/","Chrome"),("Safari/","Safari"))
    systems = (("Android","Android"),("iPhone","iOS"),("iPad","iPadOS"),("Windows","Windows"),
               ("Macintosh","macOS"),("Linux","Linux"))
    return " / ".join(next((label for marker,label in pairs if marker in agent),unknown)
                      for pairs,unknown in ((browsers,"Unknown browser"),(systems,"Unknown OS")))


async def issue(conn, request, response, user_id, remember=False):
    sid = uuid4()
    lifetime = (30*86400 if remember else 12*3600) if user_id else 2*3600
    access = secrets.token_urlsafe(32)
    await conn.execute("""INSERT INTO account.sessions(id,user_id,access_hash,access_until,expires,persistent)
        VALUES($1,$2,$3,now()+interval '10 minutes',now()+$4::int*interval '1 second',$5)""",
        sid, user_id, digest("access", access), lifetime, remember)
    await conn.execute("UPDATE account.sessions SET client_info=$2,last_active=now() WHERE id=$1",sid,client_description(request.headers.get("user-agent","")[:512]))
    if user_id:
        await member_event(conn,user_id,"new_sign_in")
        # Keep the verified guest library pending on this new session until the member chooses.
        await conn.execute("""UPDATE account.libraries l SET guest_session=$1 FROM account.sessions old
            WHERE l.guest_session=old.id AND old.user_id IS NULL AND old.expires>now()
            AND l.expires>now() AND (old.access_hash=$2 AND old.access_until>now() OR EXISTS (
                SELECT 1 FROM account.refresh_tokens t WHERE t.session_id=old.id AND t.digest=$3 AND NOT t.spent))""",
            sid,digest("access",secret(request,"access")),digest("refresh",secret(request,"refresh")))
    if user_id:
        await conn.execute("""DELETE FROM account.libraries WHERE guest_session=$1 AND EXISTS(SELECT 1 FROM account.libraries WHERE user_id=$2 AND preferences->>'guest_transfer'='discard')""",sid,user_id)
    await forget_current(conn, request)
    await refresh_cookie(conn, response, sid, access, lifetime if remember else None)
    return {"session_id": str(sid), "guest": user_id is None}


async def refresh_cookie(conn, response, sid, access, age):
    token = secrets.token_urlsafe(48)
    await conn.execute("INSERT INTO account.refresh_tokens VALUES($1,$2,false)", digest("refresh", token), sid)
    cookie(response, "access", access, min(600,age) if age is not None else None)
    cookie(response, "refresh", token, age)


async def rotate(request, response):
    key = digest("refresh", secret(request, "refresh"))
    async with pool.acquire() as conn, conn.transaction():
        s = await conn.fetchrow("""SELECT s.*,r.spent FROM account.refresh_tokens r
            JOIN account.sessions s ON s.id=r.session_id WHERE r.digest=$1 AND s.expires>now()
            AND (s.user_id IS NULL OR EXISTS(SELECT 1 FROM account.users u WHERE u.id=s.user_id AND u.status='active'))
            FOR UPDATE OF s,r""", key)
        if s and s["spent"]:
            await conn.execute("DELETE FROM account.sessions WHERE id=$1", s["id"])
        elif s:
            await conn.execute("UPDATE account.refresh_tokens SET spent=true WHERE digest=$1", key)
            access = secrets.token_urlsafe(32)
            await conn.execute("""UPDATE account.sessions SET access_hash=$2,access_until=now()+interval '10 minutes',
                refreshed_at=now() WHERE id=$1""", s["id"], digest("access", access))
            remaining = int((s["expires"] - datetime.now(timezone.utc)).total_seconds())
            await refresh_cookie(conn, response, s["id"], access, remaining if s["persistent"] else None)
            return {"session_id": str(s["id"]), "guest": s["user_id"] is None}
    raise HTTPException(401, "Session expired. Please sign in.")
