import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from preferences import deliver_pending
import history_repo
from routes.settings import router as settings_router
from routes.library import owner, router as library_router
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from auth import store as accounts
from auth.routes import router as auth_router
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from services.db import init_db, close_db, test_connection
from services import db, telemetry
from time import perf_counter
from uuid import uuid4
from middleware.safety import ExecutionCapacity, JsonBodyLimit, QuerySafetyMiddleware
from routes.query import router as query_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.getLogger(__name__).info("Starting SQL AI Agent backend")
    await init_db()
    try:
        ok = await test_connection()
        if not ok:
            raise RuntimeError("Could not connect to PostgreSQL — check your .env settings.")
        logging.getLogger(__name__).info("PostgreSQL connected")
        logging.getLogger(__name__).info("SQL AI Agent ready")
        await accounts.start()
        async def maintain_history():
            while True:
                await asyncio.sleep(300)
                try:
                    await history_repo.cleanup()
                    await deliver_pending(accounts.pool)
                except Exception:
                    logging.getLogger(__name__).warning("History cleanup will retry.")
        await history_repo.cleanup()
        maintenance = asyncio.create_task(maintain_history())
        try:
            yield
        finally:
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance
    finally:
        try:
            await accounts.stop()
        finally:
            await close_db()



app = FastAPI(
    title="SQL AI Agent",
    description="Agentic AI system for SQL debugging, optimization and execution plan analysis",
    version="1.0.0",
    lifespan=lifespan,
)

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    if request.url.path.startswith("/api/auth/"):
        return JSONResponse({"detail": "Invalid or missing account information."}, status_code=422)
    # Pydantic errors can carry the full submitted value and exception context.
    return JSONResponse({"detail": [{"loc": err["loc"], "type": err["type"],
                                     "msg": "Invalid or missing value."} for err in exc.errors()]},
                        status_code=422)


@app.middleware("http")
async def browser_boundary(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if request.headers.get("x-workspace-request") != "1" or (origin and origin != settings.frontend_url):
            return JSONResponse({"detail": "Request origin could not be verified."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.add_middleware(QuerySafetyMiddleware)
app.add_middleware(JsonBodyLimit)
app.add_middleware(ExecutionCapacity, slots=getattr(settings,"execution_slots",16))
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(settings_router,prefix="/api",tags=["Settings"])
app.include_router(library_router, prefix="/api", tags=["Workspace history"])
app.include_router(auth_router, prefix="/api/auth", tags=["Account"])
app.include_router(query_router, prefix="/api/query", dependencies=[Depends(owner)], tags=["Query"])


@app.middleware("http")
async def measure_request(request, call_next):
    identifier = uuid4().hex
    token = telemetry.request_id.set(identifier)
    start = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = identifier
        return response
    finally:
        # Use framework route templates only. URLs and query strings may contain private data.
        route = getattr(request.scope.get("route"), "path", "unmatched")
        telemetry.event("http", perf_counter() - start, status, route=route,
                        pool_size=db.pool.get_size() if db.pool else 0,
                        pool_idle=db.pool.get_idle_size() if db.pool else 0)
        telemetry.request_id.reset(token)


@app.get("/ready")
async def readiness():
    async def probe():
        if accounts.pool is None or not await test_connection():
            return False
        return await accounts.pool.fetchval("SELECT 1") == 1
    try:
        ready = await asyncio.wait_for(probe(), 2)
    except Exception:
        ready = False
    return JSONResponse({"ready": ready}, status_code=200 if ready else 503)




@app.get("/health")
async def health():
    db_ok = await test_connection()
    return {
        "status":   "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }
