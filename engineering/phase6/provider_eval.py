"""Deterministic scoring at the signed-in application boundary, with a disposable workspace."""
import json
import sys
import time
import unittest
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"frontend"/"tests"))
from test_stack_browser import StackBrowserTests


class ProviderEvaluation(StackBrowserTests):
    def test_dataset(self):
        from services.sql_policy import validate_select
        client = self.client()
        self.register_member(client,"evaluate@example.org")
        results = []
        cases = json.loads((HERE/"provider-cases.json").read_text("utf-8-sig"))
        for case in cases:
            started = time.perf_counter()
            record = {"id":case["id"],"mode":case["mode"],"passed":False}
            try:
                body = {k:case[k] for k in ("mode","sql","message") if k in case}
                response = client.post(self.url+"/api/agent/run",json=body,
                                       headers={"Idempotency-Key":str(uuid4())},timeout=110)
                record["http_status"] = response.status_code
                if response.ok:
                    data = response.json()
                    steps = data["steps"]
                    sql = data.get("final_sql")
                    record.update(status=data["status"],executed=bool(data.get("query_result")),
                                  model_tools=[s["tool"] for s in steps if s.get("tool_call_id")],
                                  schema_error=any(s.get("sqlstate") in {"42703","42P01"} for s in steps),
                                  verified_rewrite=any(s["tool"]=="verify_equivalence" and s["status"]=="completed" for s in steps))
                    record["valid_final_select"] = bool(sql and validate_select(sql))
                    if case.get("clarify"):
                        record["passed"] = data["status"]=="clarification_required" and not sql and bool(data["report"])
                    else:
                        record["passed"] = (record["valid_final_select"] and data["status"]=="completed"
                              and (data.get("query_result") or {}).get("rows")==case["rows"]
                              and (not case.get("rewrite") or record["verified_rewrite"])
                              and (case["mode"]!="explain" or sql==case["sql"]))
            except Exception as exc:
                record["error_type"] = type(exc).__name__
            record["elapsed_ms"] = round(1000*(time.perf_counter()-started),2)
            results.append(record)
        suite = "live" if self.live else "fixture"
        (HERE/f"provider-{suite}.json").write_text(json.dumps(results,indent=2)+"\n","utf8")
        print(suite, sum(r["passed"] for r in results), "/", len(results), "expected outcomes")


if __name__ == "__main__":
    unittest.main(defaultTest="ProviderEvaluation.test_dataset")
