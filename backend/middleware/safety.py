"""Apply the execution service's SELECT policy at the HTTP boundary."""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from services.sql_policy import validate_select
import asyncio


class ExecutionCapacity:
    """Per-worker admission control shared by SQL, agent and chat entry points."""
    paths = {"/api/query/run", "/api/history/run", "/api/query/analyze", "/api/query/explain",
             "/api/agent/run", "/api/chat/send"}

    def __init__(self, app, slots=16, queue_timeout=2):
        self.app = app
        self.available = asyncio.Semaphore(slots)
        self.capacity = 4 * slots
        self.pending = 0
        self.queue_timeout = queue_timeout

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] not in self.paths:
            return await self.app(scope, receive, send)
        busy = JSONResponse({"detail":"Workspace is busy. Try again shortly."}, status_code=503,
                            headers={"Retry-After":"2"})
        if self.pending >= self.capacity:
            return await busy(scope, receive, send)
        self.pending += 1
        try:
            try:
                await asyncio.wait_for(self.available.acquire(), self.queue_timeout)
            except TimeoutError:
                return await busy(scope, receive, send)
            try:
                await self.app(scope, receive, send)
            finally:
                self.available.release()
        finally:
            self.pending -= 1


class JsonBodyLimit:
    """Bound API request bodies before JSON parsing, including requests without Content-Length."""
    def __init__(self, app, maximum=1024 * 1024):
        self.app = app
        self.maximum = maximum

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] not in {"POST","PATCH","PUT"}
                or not scope["path"].startswith("/api/") or scope["path"] == "/api/settings/avatar"):
            return await self.app(scope, receive, send)
        body = bytearray()
        clock = asyncio.get_running_loop().time
        deadline = clock() + 15
        while True:
            try:
                message = await asyncio.wait_for(receive(), deadline-clock())
            except TimeoutError:
                return await JSONResponse({"detail":"Request body timed out."},status_code=408)(scope,receive,send)
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.maximum:
                return await JSONResponse({"detail":"Request body too large."}, status_code=413)(scope,receive,send)
            body.extend(chunk)
            if not message.get("more_body"):
                break
        first = True

        async def replay():
            nonlocal first
            if first:
                first = False
                return {"type":"http.request","body":bytes(body),"more_body":False}
            return await receive()

        await self.app(scope, replay, send)


class QuerySafetyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "POST" and request.url.path in {"/api/query/explain"}:
            try:
                body = await request.json()
            except (ValueError, UnicodeError):
                body = None
            if isinstance(body, dict) and isinstance(body.get("sql"), str):
                try:
                    validate_select(body["sql"])
                except ValueError as exc:
                    return JSONResponse({"detail": str(exc)}, status_code=403)
        return await call_next(request)
