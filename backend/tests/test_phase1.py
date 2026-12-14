"""Offline regressions. Set SQLAGENT_TEST_PG_BIN to initdb's directory for DB tests."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
settings = SimpleNamespace(max_result_rows=100, query_timeout_seconds=10, agent_max_iterations=5, agent_timeout_seconds=10,
                           groq_api_key="fixture")
# Import the application with a mock provider and settings. Never load local configuration.
previous_config = sys.modules.get("config")
sys.modules["config"] = SimpleNamespace(get_settings=lambda: settings)
try:
    import asyncpg
    import history_repo
    from langchain_core.messages import AIMessage
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from services import db, schema
    from services.sql_policy import validate_select
    from services.optimization import optimization_report
    from middleware.safety import QuerySafetyMiddleware
    with patch("langchain_groq.ChatGroq", Mock()):
        from routes import agent, chat, query
finally:
    if previous_config is None:
        del sys.modules["config"]
    else:
        sys.modules["config"] = previous_config


class HistorySnapshotTests(unittest.TestCase):
    def test_plan_budget_retains_measured_times(self):
        plan = [{"Plan":{"Output":["column"]*1000},"Execution Time":1.25}]
        with patch.object(settings,"history_field_bytes",1024,create=True):
            saved = history_repo.bounded_snapshot({"executionPlan":plan})
        self.assertIsNone(saved["executionPlan"])
        self.assertEqual(saved["planMetrics"],{"Execution Time":1.25})
        self.assertTrue(saved["storageNotes"])
        self.assertIn("Plan",plan[0])

    def test_nested_sensitive_values_and_zero_row_budget(self):
        result = {"rows":[{"n":1}],"columns":["n"],"total_count":8}
        with patch.object(settings,"history_rows",0,create=True):
            saved = history_repo.bounded_snapshot({"queryResult":result,
                "agentSteps":[{"details":{"Authorization":"example"}}]})
        self.assertEqual(saved["queryResult"]["row_count"],0)
        self.assertEqual(saved["queryResult"]["total_count"],8)
        self.assertTrue(saved["queryResult"]["truncated"])
        self.assertEqual(saved["agentSteps"][0]["details"]["Authorization"],"[redacted]")


class PolicyTests(unittest.TestCase):
    def test_single_read_statement(self):
        validate_select("WITH x AS (SELECT 'update;') SELECT * FROM x;")
        for sql in ("", "SELECT 1; SELECT 2", "CREATE TABLE t(i int)", "SELECT 1 INTO t"):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                validate_select(sql)

    def test_function_policy(self):
        from pglast import ast
        from services.sql_policy import _ReadOnly
        call = ast.FuncCall(funcname=(ast.String(sval="pg_catalog"), ast.String(sval="set_config")))
        with self.assertRaisesRegex(ValueError, "restricted"):
            _ReadOnly()(call)
        validate_select("SELECT lower('ordinary text')")

    def test_http_boundary(self):
        app = FastAPI()
        app.add_middleware(QuerySafetyMiddleware)
        app.include_router(query.router, prefix="/api/query")
        app.add_api_route("/api/query/run", query.run_query, methods=["POST"])
        with TestClient(app) as client, patch.object(query, "execute_sql", AsyncMock(return_value={"rows": []})) as execute:
            self.assertEqual(client.post("/api/query/run", json={"sql": "SELECT 1"}).status_code, 200)
            self.assertEqual(client.post("/api/query/explain", json={"sql": "CREATE TABLE t(i int)"}).status_code, 403)
            self.assertEqual(client.post("/api/query/run", json=[]).status_code, 422)
            execute.assert_awaited_once()

    def test_index_advice_requires_catalog_evidence(self):
        sql = "SELECT * FROM t WHERE id=1"
        statement = validate_select(sql)
        plan = [{"Plan": {"Node Type": "Seq Scan", "Relation Name": "t", "Schema": "public"}}]
        self.assertNotIn("CREATE INDEX", optimization_report(sql, statement, plan, None))
        report = optimization_report(sql, statement, plan, [])
        advice, final = report.split("## Final SQL")
        self.assertIn("CREATE INDEX", advice)
        self.assertNotIn("CREATE INDEX", final)

    def test_report_keeps_explanation_and_removes_model_metrics(self):
        from services.reporting import explanatory_text
        text = "## Summary\nThe query groups orders by customer.\nIt will be 80% faster.\n## Performance Notes\n5 ms"
        self.assertEqual(explanatory_text(text), "## Summary\nThe query groups orders by customer.")

    def test_duplicate_labels(self):
        self.assertEqual(db.unique_labels(["id", "id", "id_2", "id"]), ["id", "id_3", "id_2", "id_4"])

    def test_unavailable_metrics(self):
        sql = "SELECT * FROM t WHERE id=1"
        report = optimization_report(sql, validate_select(sql), [], None)
        self.assertIn("timing unavailable", report)
        self.assertNotIn(" ms", report)
        self.assertNotIn("CREATE INDEX", report)


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_capacity_releases_after_timeout(self):
        import asyncio
        from middleware.safety import ExecutionCapacity
        entered, finish = asyncio.Event(), asyncio.Event()
        async def hold(*args):
            entered.set()
            await finish.wait()
        gate = ExecutionCapacity(hold,slots=1,queue_timeout=.02)
        scope = {"type":"http","method":"POST","path":"/api/agent/run"}
        send = AsyncMock()
        first = asyncio.create_task(gate(scope,None,send))
        await entered.wait()
        await gate(scope,None,send)
        self.assertEqual(send.await_args_list[0].args[0]["status"],503)
        finish.set()
        await first
        await gate(scope,None,send)
        self.assertEqual(gate.pending,0)

    async def test_malformed_provider_repair_is_bounded(self):
        from agent import nodes
        broken = AIMessage(content="",invalid_tool_calls=[{"name":"run_query","args":"invalid","id":"a","error":"invalid"}])
        with patch.object(nodes.llm_with_tools,"ainvoke",AsyncMock(return_value=broken)):
            first = await nodes.agent_node({"messages":[]})
            second = await nodes.agent_node({"messages":first["messages"],"repair_attempts":1})
        self.assertEqual(nodes.should_continue(first),"retry")
        self.assertEqual(second["status"],"validation_failed")
    async def test_parallel_tool_budget_and_provider_projection(self):
        from agent import nodes
        from langchain_core.messages import HumanMessage, ToolMessage
        message = ToolMessage(content='{"rows":[{"n":"private fixture row"}],"columns":["n"]}', tool_call_id="r")
        self.assertNotIn("private fixture row", nodes.provider_message(message).content)
        self.assertIn("private fixture row", message.content)
        calls = [{"id":str(n),"name":"get_schema","args":{}} for n in range(3)]
        with patch.object(settings, "agent_max_tool_calls", 2, create=True), patch.object(
                nodes.llm_with_tools, "ainvoke", AsyncMock(return_value=AIMessage(content="",tool_calls=calls))):
            response = await nodes.agent_node({"messages":[HumanMessage(content="Show columns")]})
        self.assertEqual(response["status"], "tool_limit_reached")
        self.assertEqual(nodes.should_continue(response), "end")

    def test_distinct_exists_boundaries(self):
        from services.optimization import distinct_exists_rewrite
        eligible = "SELECT EXISTS(SELECT DISTINCT n FROM readings)"
        self.assertIsNotNone(distinct_exists_rewrite(validate_select(eligible)))
        for sql in ("SELECT DISTINCT n FROM readings", eligible+" LIMIT 0",
                    eligible.replace("readings)", "readings OFFSET 1)"),
                    eligible.replace("DISTINCT n","DISTINCT random()"),
                    eligible.replace("DISTINCT n","DISTINCT ON(n) n")):
            self.assertIsNone(distinct_exists_rewrite(validate_select(sql)), sql)

    async def test_explain_prose_only_uses_verified_original(self):
        state = {"messages":[],"current_sql":None,"status":"validation_failed","final_report":"Returns one row."}
        request = agent.AgentRequest(mode="explain",sql="SELECT 1",message="Explain")
        with patch.object(db,"execute_sql",AsyncMock(return_value={"rows":[{"n":1}],"columns":["n"]})) as execute:
            result = await agent.finalize_response(request,state)
            execute.assert_awaited_once_with(request.sql)
            self.assertEqual(result.final_sql,request.sql)
            self.assertEqual(result.status,"completed")
        with patch.object(db,"execute_sql",AsyncMock(side_effect=ValueError("invalid column"))):
            self.assertEqual((await agent.finalize_response(request,state)).status,"validation_failed")
        request.mode="debug"
        self.assertEqual((await agent.finalize_response(request,state)).status,"validation_failed")

    async def test_debug_verifies_corrected_statement(self):
        state = {"messages": [], "current_sql": "SELECT 2", "status": "completed", "final_report": "Fixed"}
        request = agent.AgentRequest(mode="debug", message="fix", sql="SELECT")
        with patch.object(db, "execute_sql", AsyncMock(return_value={"rows": [], "columns": []})) as execute:
            result = await agent.finalize_response(request, state)
            execute.assert_awaited_once_with("SELECT 2")
            self.assertEqual(result.steps[-1]["status"], "completed")
            self.assertEqual(result.final_sql, "SELECT 2")
        with patch.object(db, "execute_sql", AsyncMock(side_effect=ValueError("unknown column"))):
            result = await agent.finalize_response(request, state)
            self.assertIsNone(result.final_sql)
            self.assertEqual(result.status, "validation_failed")
            self.assertEqual(result.steps[-1]["status"], "failed")
        state["current_sql"] = "CREATE INDEX idx ON t(id)"
        self.assertIsNone((await agent.finalize_response(request, state)).final_sql)

    async def test_graph_route_with_scripted_provider(self):
        app = FastAPI()
        app.add_api_route("/run",agent.run_agent,methods=["POST"])
        from agent import nodes
        call = AIMessage(content="", tool_calls=[{"name": "run_query", "args": {"sql": "SELECT 1"}, "id": "abc"}])
        final = AIMessage(content="## Final SQL\n```sql\nSELECT 1\n```")
        with patch.object(nodes, "llm_with_tools", SimpleNamespace(ainvoke=AsyncMock(side_effect=[call, final]))), \
             patch.object(db, "execute_sql", AsyncMock(return_value={"rows": [{"n": 1}], "columns": ["n"]})) as execute:
            response = TestClient(app).post("/run", json={"mode": "debug", "message": "fix", "sql": "SELECT"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["status"], "completed", response.text)
            self.assertEqual(response.json()["steps"][0]["tool_call_id"], "abc")
            execute.assert_awaited_once()

    async def test_optimize_keeps_original(self):
        sql = "SELECT * FROM t WHERE id=1"
        state = {"status": "completed", "current_sql": "SELECT DISTINCT id FROM t", "messages": [],
                 "final_report": "Guaranteed 90% improvement"}
        plan = [{"Execution Time": 1.25, "Plan": {"Node Type": "Seq Scan", "Relation Name": "t", "Schema": "public"}}]
        with patch.object(db, "execute_sql", AsyncMock(return_value={"rows": []})), \
             patch.object(db, "execute_explain", AsyncMock(return_value=plan)), \
             patch.object(schema, "get_table_indexes", AsyncMock(return_value=[{"leading_column": "id"}])):
            result = await agent.finalize_response(agent.AgentRequest(mode="optimize", message="", sql=sql), state)
        self.assertEqual(result.final_sql, sql)
        self.assertIn("1.25 ms", result.report)
        self.assertNotIn("90%", result.report)
        self.assertNotIn("CREATE INDEX", result.report)

    async def test_failed_tools_and_iteration_limit(self):
        from langchain_core.messages import ToolMessage
        call = AIMessage(content="", tool_calls=[
            {"id": i, "name": "run_query", "args": {"sql": "SELECT 1"}} for i in ["a", "b", "c"]])
        state = {"status": "iteration_limit_reached", "current_sql": "SELECT 1", "messages": [
            call, ToolMessage(content='{"error":"query failed"}', tool_call_id="a"),
            ToolMessage(content='{"is_safe":false}', tool_call_id="b")]}
        result = await agent.finalize_response(agent.AgentRequest(message="fix"), state)
        self.assertIsNone(result.final_sql)
        self.assertEqual([s["status"] for s in result.steps], ["failed", "blocked", "skipped"])

    async def test_agent_deadline_and_iteration_limit(self):
        import asyncio
        from agent import nodes
        from langchain_core.messages import HumanMessage
        from fastapi import HTTPException
        async def delayed(*args, **kwargs):
            await asyncio.sleep(1)
        with patch.object(agent, "agent_graph", SimpleNamespace(ainvoke=delayed)), \
             patch.object(settings, "agent_timeout_seconds", 0.01):
            with self.assertRaises(HTTPException) as timeout:
                await agent.run_agent(agent.AgentRequest(message="test"))
        self.assertEqual(timeout.exception.status_code, 504)
        call = AIMessage(content="", tool_calls=[{"id":"next","name":"get_schema","args":{}}])
        with patch.object(nodes, "llm_with_tools", SimpleNamespace(ainvoke=AsyncMock(return_value=call))):
            output = await nodes.agent_node({"messages":[HumanMessage(content="test")],
                                             "iteration_count":settings.agent_max_iterations - 1})
        self.assertEqual(output["status"], "iteration_limit_reached")
        self.assertIsNone(output["current_sql"])

    async def test_chat_history_and_context(self):
        with patch.object(chat.chat_llm, "ainvoke", AsyncMock(return_value=AIMessage(content="Answer"))) as invoke:
            req = chat.ChatRequest(message="Why?", context_sql="SELECT 1",
                                   history=[{"role": "assistant", "content": "Previous reply"}])
            self.assertEqual(await chat.send_message(req), {"reply": "Answer"})
            self.assertEqual([m.type for m in invoke.await_args.args[0]], ["system", "human", "ai", "human"])


from pg_fixture import IsolatedCluster


@unittest.skipUnless(os.environ.get("SQLAGENT_TEST_PG_BIN"), "isolated PostgreSQL binaries required")
class DatabaseTests(IsolatedCluster, unittest.IsolatedAsyncioTestCase):
    async def test_integer_filter_complete_comparison(self):
        from services.optimization import integer_predicate_rewrite
        db.pool = await asyncpg.create_pool(host="127.0.0.1", port=self.port, user="fixture", database="postgres")
        self.addAsyncCleanup(db.close_db)
        await db.pool.execute("CREATE TABLE filter_cases(i int, v int)")
        await db.pool.execute("INSERT INTO filter_cases VALUES (1,NULL),(1,NULL),(1,3),(2,8),(NULL,2)")
        for order in (""," ORDER BY v DESC NULLS LAST"):
            sql = "SELECT v AS value FROM filter_cases WHERE i+0=1" + order
            candidate = integer_predicate_rewrite(validate_select(sql))
            verified = await db.verify_rewrite(sql,*candidate,integer_rows=True)
            self.assertEqual(verified["rows"]["total_count"],3)
            self.assertCountEqual([r["value"] for r in verified["rows"]["rows"]],[None,None,3])
            with patch.object(settings,"verification_max_rows",2,create=True):
                self.assertIsNone(await db.verify_rewrite(sql,*candidate,integer_rows=True))
        sql = "SELECT v FROM filter_cases WHERE i+0=1 ORDER BY v"
        candidate = integer_predicate_rewrite(validate_select(sql))
        for bad in (candidate[0]+" DESC",candidate[0].replace("SELECT v","SELECT DISTINCT v"),
                    candidate[0].replace("SELECT v","SELECT v::numeric")):
            self.assertIsNone(await db.verify_rewrite(sql,bad,*candidate[1:],integer_rows=True))
        for suffix in (" LIMIT 2"," OFFSET 1"):
            self.assertIsNone(integer_predicate_rewrite(validate_select(sql+suffix)))

    async def test_catalog_and_join_rows(self):
        db.pool = await asyncpg.create_pool(host="127.0.0.1", port=self.port, user="fixture", database="postgres")
        self.addAsyncCleanup(db.close_db)
        async with db.pool.acquire() as conn:
            await conn.execute("CREATE TABLE sample (id integer PRIMARY KEY, name text UNIQUE, qty integer)")
            await conn.execute("CREATE INDEX expr_idx ON sample (lower(name))")
            await conn.execute("CREATE INDEX pair_idx ON sample (qty, id) INCLUDE (name)")
            await conn.execute("CREATE TABLE parent (a int, b int, PRIMARY KEY(a,b))")
            await conn.execute("CREATE TABLE child (x int, y int, FOREIGN KEY(x,y) REFERENCES parent(a,b))")
        description = await schema.get_full_schema("child")
        self.assertCountEqual(description["tables"]["child"]["foreign_keys"],
                              [{"column":"x","references":"parent.a"},{"column":"y","references":"parent.b"}])
        indexes = {i["name"]: i for i in await schema.get_table_indexes("sample")}
        self.assertEqual(indexes["expr_idx"]["columns"], ["lower(name)"])
        self.assertEqual(indexes["pair_idx"]["columns"], ["qty", "id"])
        self.assertTrue(indexes["sample_pkey"]["primary"])
        self.assertTrue(indexes["sample_name_key"]["unique"])
        rows = await db.execute_sql("SELECT a.id, b.id FROM (VALUES (1),(1)) a(id) CROSS JOIN (VALUES (2)) b(id)")
        self.assertEqual(rows["rows"], [{"id": 1, "id_2": 2}] * 2)
        self.assertEqual((await db.execute_sql("SELECT id FROM sample"))["columns"], ["id"])
        self.assertTrue((await db.execute_explain("SELECT 1"))[0]["Plan"])
        self.assertEqual((await db.execute_sql("SELECT current_setting('transaction_read_only') AS mode"))["rows"], [{"mode": "on"}])

    async def test_verified_rewrites_and_measurements(self):
        from services.optimization import existence_rewrite
        from statistics import median
        db.pool = await asyncpg.create_pool(host="127.0.0.1", port=self.port, user="fixture", database="postgres")
        self.addAsyncCleanup(db.close_db)
        async with db.pool.acquire() as conn:
            await conn.execute("CREATE TABLE bench AS SELECT i AS id, i%3 AS grp FROM generate_series(1,100000) i")
            await conn.execute("ANALYZE bench")
        sql = "SELECT count(*) > 0 AS present FROM bench WHERE id >= 2"
        state = {"status":"completed", "current_sql":sql, "messages":[]}
        result = await agent.finalize_response(agent.AgentRequest(mode="optimize", message="", sql=sql), state)
        self.assertIn("EXISTS", result.final_sql)
        self.assertEqual(result.query_result["rows"], [{"present": True}])
        self.assertIn("verified rewrite", result.report)
        self.assertEqual(result.steps[-1]["status"], "completed")
        for op in ("=", "<>", ">"):
            for cutoff in (0, 100001):
                original = f"SELECT count(*) {op} 0 FROM bench WHERE id >= {cutoff}"
                candidate = existence_rewrite(validate_select(original))
                verified = await db.verify_rewrite(original, *candidate)
                self.assertEqual(verified["rows"], await db.execute_sql(original))
        self.assertIsNone(await db.verify_rewrite(sql, "SELECT false AS present", '"bench"', ["id"]))
        for unsafe in ("SELECT count(id)>0 FROM bench", "SELECT count(*)>0 FROM bench GROUP BY grp",
                       "SELECT count(*) FILTER (WHERE id>0)>0 FROM bench", "SELECT count(*)>0 FROM bench LIMIT 0",
                       "SELECT count(*)>0 FROM bench WHERE random()>0"):
            self.assertIsNone(existence_rewrite(validate_select(unsafe)))
        for query_sql in [sql, result.final_sql]:
            await db.execute_explain(query_sql)
        times = {sql: [], result.final_sql: []}
        for i in range(7):
            for query_sql in ([sql, result.final_sql] if i % 2 == 0 else [result.final_sql, sql]):
                times[query_sql].append((await db.execute_explain(query_sql))[0]["Execution Time"])
        print(f"100000 rows, 7 measured runs, median ms: original {median(times[sql])}, "
              f"verified rewrite {median(times[result.final_sql])}")
        conjunction = "SELECT * FROM bench WHERE grp = 1 AND id >= 99990"
        def report(plan, indexes):
            return optimization_report(conjunction, validate_select(conjunction), plan, indexes)
        plan = await db.execute_explain(conjunction)
        self.assertIn('("grp", "id")', report(plan, await schema.get_table_indexes("bench")))
        async with db.pool.acquire() as conn:
            await conn.execute("CREATE INDEX ON bench(grp,id)")
        self.assertNotIn("CREATE INDEX", report(plan, await schema.get_table_indexes("bench")))
        summary = await db.execute_sql("SELECT id FROM bench ORDER BY id")
        self.assertEqual((summary["row_count"], summary["total_count"], summary["truncated"]), (100,100000,True))
