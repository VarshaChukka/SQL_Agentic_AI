"""
Database service — PostgreSQL connection pool + query execution.
"""
import asyncio
from collections import Counter
import json
import asyncpg
from services.telemetry import observe
from services.sql_policy import validate_select
from config import get_settings

settings = get_settings()
pool: asyncpg.Pool | None = None


class DatabaseQueryError(ValueError):
    """Client-safe PostgreSQL diagnostic with its machine-readable SQLSTATE."""
    def __init__(self, label, cause):
        from services.privacy import safe_text
        super().__init__(f"{label}: {safe_text(cause.args[0], 1000)[0]}")
        self.sqlstate = cause.sqlstate


async def init_db():
    global pool
    pool = await asyncpg.create_pool(
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        min_size=2,
        max_size=10,
        command_timeout=settings.query_timeout_seconds,
        server_settings={"statement_timeout": str(settings.query_timeout_seconds * 1000),
                         "lock_timeout": str(min(settings.query_timeout_seconds * 1000, 2000))},
    )


async def close_db():
    global pool
    if pool:
        await pool.close()
        pool = None


async def execute_sql(sql: str) -> dict:
    with observe("sql.select"):
        return await asyncio.wait_for(_fetch_rows(sql), settings.query_timeout_seconds)


async def _fetch_rows(sql: str) -> dict:
    if pool is None:
        raise RuntimeError("Database pool not initialised.")

    validate_select(sql)
    async with pool.acquire() as conn, conn.transaction(readonly=True):
        try:
            statement = await conn.prepare(sql)
            columns = unique_labels([field.name for field in statement.get_attributes()])
            cursor = await statement.cursor()
            cap = settings.max_result_rows
            records = await cursor.fetch(cap) if cap > 0 else []
            rows = [dict(zip(columns, record)) for record in records]
            total = len(rows)
            if total == cap:
                # Count the tail inside PostgreSQL without transferring discarded rows.
                batch = 2**31 - 1
                while True:
                    moved = await cursor.forward(batch)
                    total += moved
                    if moved < batch:
                        break
            return {
                "rows": rows,
                "row_count": len(rows),
                "truncated": total > len(rows),
                "total_count": total,
                "columns":     columns,
            }
        except asyncpg.QueryCanceledError as e:
            raise TimeoutError("Database query timed out.") from e
        except asyncpg.PostgresError as e:
            raise DatabaseQueryError("PostgreSQL error", e) from e


async def execute_explain(sql: str) -> list:
    with observe("sql.plan"):
        return await asyncio.wait_for(_fetch_plan(sql), settings.query_timeout_seconds)


async def _fetch_plan(sql: str) -> list:
    """
    Run EXPLAIN (ANALYZE, FORMAT JSON) and return parsed plan.
    Handles both asyncpg returning a parsed list and a raw JSON string.
    """
    if pool is None:
        raise RuntimeError("Database pool not initialised.")

    validate_select(sql)

    async with pool.acquire() as conn, conn.transaction(readonly=True):
        try:
            result = await conn.fetchval(
                f"EXPLAIN (ANALYZE, VERBOSE, FORMAT JSON) {sql}"
            )
            # asyncpg may return str or already-parsed list depending on version
            if isinstance(result, str):
                return json.loads(result)
            if result is None:
                return []
            return result
        except asyncpg.QueryCanceledError as e:
            raise TimeoutError("Database plan timed out.") from e
        except asyncpg.PostgresError as e:
            raise DatabaseQueryError("PostgreSQL error during EXPLAIN", e) from e


async def test_connection() -> bool:
    if pool is None:
        return False
    try:
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return True
    except Exception:
        return False


def unique_labels(names):
    reserved = set(names)
    used = set()
    labels = []
    for name in names:
        label = name
        suffix = 2
        while label in used or (label != name and label in reserved):
            label = f"{name}_{suffix}"
            suffix += 1
        used.add(label)
        labels.append(label)
    return labels

async def verify_rewrite(original, candidate, relation, columns, *, integer_rows=False):
    """Verify approved rule output under one snapshot with bounded integer or scalar-boolean results."""
    statement = validate_select(original)
    validate_select(candidate)
    async with pool.acquire() as conn, conn.transaction(isolation="repeatable_read", readonly=True):
        # Exclude temporary/views/inherited tables, row policies, custom operator paths
        # and non-integer filter operands from this algebraic rewrite.
        eligible = await conn.fetchval("""
            SELECT c.relkind = 'r' AND ns.nspname = 'public' AND NOT c.relrowsecurity
                AND NOT c.relhassubclass AND (current_schemas(true))[1] = 'pg_catalog'
                AND NOT EXISTS (
                    SELECT 1 FROM unnest($2::text[]) AS col(name)
                    WHERE NOT EXISTS (SELECT 1 FROM pg_attribute a
                        WHERE a.attrelid = c.oid AND a.attname = col.name AND NOT a.attisdropped
                        AND a.atttypid IN ('pg_catalog.int2'::regtype, 'pg_catalog.int4'::regtype,
                                           'pg_catalog.int8'::regtype)))
            FROM pg_class c JOIN pg_namespace ns ON ns.oid = c.relnamespace
            WHERE c.oid = to_regclass($1)
        """, relation, columns)
        if not eligible:
            return None
        before = await conn.prepare(original)
        after = await conn.prepare(candidate)
        attrs = after.get_attributes()
        if before.get_attributes() != attrs:
            return None
        if integer_rows:
            if not 1 <= len(attrs) <= 16 or any(a.type.oid not in {20,21,23} for a in attrs):
                return None
        elif len(attrs) != 1 or attrs[0].type.oid != 16:
            return None
        limit = getattr(settings,"verification_max_rows",2000) if integer_rows else 1
        async def collect(prepared):
            cursor = await prepared.cursor()
            return [tuple(row) for row in await cursor.fetch(limit + 1)]
        baseline = await collect(before)
        if len(baseline) > limit or (not integer_rows and len(baseline) != 1):
            return None
        rewritten = await collect(after)
        if len(baseline) != len(rewritten):
            return None
        if statement.sortClause:
            if baseline != rewritten:
                return None
        elif Counter(baseline) != Counter(rewritten):
            return None
        plan = await conn.fetchval(f"EXPLAIN (ANALYZE, VERBOSE, FORMAT JSON) {candidate}")
        if isinstance(plan, str):
            plan = json.loads(plan)
        names = unique_labels([a.name for a in attrs])
        rows = [dict(zip(names,row)) for row in rewritten[:settings.max_result_rows]]
        return {"plan": plan, "time_ms": plan[0]["Execution Time"],
                "rows": {"columns": names, "rows": rows, "row_count": len(rows),
                         "total_count": len(rewritten), "truncated": len(rows) < len(rewritten)}}
