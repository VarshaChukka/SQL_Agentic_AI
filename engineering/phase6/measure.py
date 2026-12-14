"""Reproduce Phase 6 measurements only on a new local PostgreSQL cluster."""
import asyncio
import json
import math
import os
import platform
import statistics
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend" / "tests"))
from test_phase1 import AIMessage, IsolatedCluster, agent, asyncpg, db
from agent import nodes
from services.optimization import existence_rewrite, integer_predicate_rewrite
from services.sql_policy import validate_select
from pg_fixture import provision_accounts
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
import psutil
from routes import chat, query
from middleware.safety import ExecutionCapacity


def distribution(values):
    ordered = sorted(values)
    return {key: round(value, 4) for key, value in (
        ("median", statistics.median(ordered)), ("p95", ordered[math.ceil(.95*len(ordered))-1]),
        ("p99", ordered[math.ceil(.99*len(ordered))-1]))}


class Measurements(IsolatedCluster, unittest.IsolatedAsyncioTestCase):
    async def test_measure(self):
        asyncio.get_running_loop().set_debug(False)
        await provision_accounts(self.port)
        admin = await asyncpg.connect(host="127.0.0.1", port=self.port, user="fixture", database="postgres")
        self.addAsyncCleanup(admin.close)
        db.pool = await asyncpg.create_pool(host="127.0.0.1", port=self.port, user="fixture_reader",
                                            database="postgres", min_size=2, max_size=10, command_timeout=15)
        self.addAsyncCleanup(db.close_db)
        result = {"os": platform.system(), "cpu": platform.processor(), "logical_cpus": os.cpu_count(),
                  "postgres": await admin.fetchval("SHOW server_version"),
                  "shared_buffers": await admin.fetchval("SHOW shared_buffers"),
                  "work_mem": await admin.fetchval("SHOW work_mem"), "database": [], "load": [], "evaluation": []}
        await admin.execute("CREATE TABLE readings(id integer PRIMARY KEY, grp integer); GRANT SELECT ON readings TO fixture_reader")
        prior = 0
        for size in (10000, 100000, 1000000):
            await admin.execute("INSERT INTO readings SELECT i, i%100 FROM generate_series($1::int,$2::int) i", prior+1, size)
            await admin.execute("ANALYZE readings")
            prior = size
            original = "SELECT count(*) >= 1 AS present FROM readings WHERE grp = 1"
            candidate = existence_rewrite(validate_select(original))
            started = time.perf_counter()
            verified = await db.verify_rewrite(original, *candidate)
            self.assertIsNotNone(verified)
            result["database"].append({"rows": size, "verification_ms": round(1000*(time.perf_counter()-started),3)})
            queries = {"original":original, "rewrite":candidate[0],
                       "range_sort":"SELECT id FROM readings WHERE id BETWEEN 300 AND 900 ORDER BY id DESC LIMIT 25",
                       "join_aggregate":"SELECT a.grp, sum(b.grp) FROM readings a JOIN readings b USING(id) WHERE a.id<5000 GROUP BY a.grp ORDER BY 2"}
            query_sql = "SELECT grp FROM readings WHERE id+0=9999"
            integer_candidate = integer_predicate_rewrite(validate_select(query_sql))
            self.assertIsNotNone(await db.verify_rewrite(query_sql,*integer_candidate,integer_rows=True))
            queries.update(integer_original=query_sql, integer_rewrite=integer_candidate[0])
            measurements = {key:[] for key in queries}
            for run in range(8):
                for key in (list(queries) if run%2==0 else reversed(queries)):
                    plan = json.loads(await admin.fetchval("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+queries[key]))[0]
                    if run:
                        measurements[key].append((plan["Execution Time"],plan["Planning Time"],plan["Plan"]["Shared Hit Blocks"]))
            for key, samples in measurements.items():
                result["database"][-1][key] = {"execution_ms": distribution([s[0] for s in samples]),
                    "median_planning_ms": statistics.median(s[1] for s in samples),
                    "median_shared_hits": statistics.median(s[2] for s in samples)}

        for case in json.loads((HERE/"cases.json").read_text("utf8")):
            response = AIMessage(content=case["reply"])
            replies = [AIMessage(content="",tool_calls=[call]) for call in case.get("calls", [])]
            replies.append(response)
            if case["id"] == "incomplete":
                replies.append(response)
            if case.get("provider_failure"):
                replies = [RuntimeError("fixture provider unavailable")]
            with patch.object(nodes.llm_with_tools,"ainvoke",AsyncMock(side_effect=replies)):
                req = agent.AgentRequest(message=case["input"],mode=case["mode"],sql=case.get("sql"))
                started = time.perf_counter()
                try:
                    output = await agent.run_agent(req)
                except HTTPException as exc:
                    result["evaluation"].append({"id":case["id"],"passed":case["status"]==str(exc.status_code),
                        "status":str(exc.status_code),"ms":round(1000*(time.perf_counter()-started),3)})
                    continue
                values = (output.query_result or {}).get("rows")
                tools = [s["tool"] for s in output.steps]
                passed = (output.status == case["status"] and values == case.get("rows")
                          and tools == case["expected_tools"])
                result["evaluation"].append({"id":case["id"], "passed":passed, "status":output.status,
                    "tools":tools, "verified_sql":output.final_sql is not None,
                    "ms":round(1000*(time.perf_counter()-started),3)})

        with patch.object(chat.chat_llm, "ainvoke", AsyncMock(return_value=AIMessage(content="Column n."))) as invoke:
            reply = await chat.send_message(chat.ChatRequest(message="Which column?",history=[
                chat.ChatMessage(role="user",content="Use SELECT 1 AS n"),chat.ChatMessage(role="assistant",content="One row.")]))
            result["evaluation"].append({"id":"chat-follow-up","passed":reply["reply"]=="Column n." and
                [m.type for m in invoke.await_args.args[0]]==["system","human","ai","human"]})
        with patch("langchain_groq.ChatGroq") as provider:
            provider.return_value.ainvoke = AsyncMock(return_value=AIMessage(content="Counts rows."))
            analysis = await query.analyze_query(query.QueryRequest(sql="SELECT count(*) FROM readings"))
            result["evaluation"].append({"id":"query-analysis","passed":analysis=={"analysis":"Counts rows."}})

        # Exercise actual graph, database execution and Pydantic response construction with a fixed model.
        reply = AIMessage(content="## Final SQL\n```sql\nSELECT 1 AS n\n```")
        app = FastAPI()
        app.add_api_route("/api/agent/run",agent.run_agent,methods=["POST"])
        app.add_middleware(ExecutionCapacity)
        client = AsyncClient(transport=ASGITransport(app=app),base_url="http://fixture")
        self.addAsyncCleanup(client.aclose)
        req = {"message":"Return one","mode":"nl_to_sql"}
        with patch.object(nodes.llm_with_tools, "ainvoke", AsyncMock(return_value=reply)):
            for concurrency in (1,5,10,25,50):
                latencies, errors, rejected, busy, rss = [], 0, 0, [], []
                process = psutil.Process()
                async def one():
                    nonlocal errors, rejected
                    start = time.perf_counter()
                    try:
                        response = await client.post("/api/agent/run",json=req)
                        if response.status_code == 503:
                            rejected += 1
                        else:
                            errors += response.status_code != 200 or response.json().get("status") != "completed"
                    except Exception:
                        errors += 1
                    latencies.append(1000*(time.perf_counter()-start))
                async def sample():
                    while True:
                        busy.append(db.pool.get_size()-db.pool.get_idle_size())
                        rss.append(process.memory_info().rss)
                        await asyncio.sleep(.005)
                monitor = asyncio.create_task(sample())
                start, cpu = time.perf_counter(), time.process_time()
                try:
                    for _ in range(3):
                        await asyncio.gather(*(one() for _ in range(concurrency)))
                finally:
                    monitor.cancel()
                    await asyncio.gather(monitor,return_exceptions=True)
                seconds = time.perf_counter()-start
                result["load"].append({"concurrency":concurrency,"requests":len(latencies),"errors":errors,"busy_503":rejected,
                    "requests_per_second":round(len(latencies)/seconds,2),"latency_ms":distribution(latencies),
                    "client_cpu_seconds":round(time.process_time()-cpu,3),"peak_busy_sampled":max(busy),
                    "peak_process_rss_bytes":max(rss),"pool_idle_after":db.pool.get_idle_size(),
                    "pool_size_after":db.pool.get_size()})
        (HERE/"results.json").write_text(json.dumps(result,indent=2)+"\n","utf8")
        self.assertTrue(all(row["passed"] for row in result["evaluation"]))
        self.assertFalse(any(row["errors"] for row in result["load"]))


if __name__ == "__main__":
    unittest.main()
