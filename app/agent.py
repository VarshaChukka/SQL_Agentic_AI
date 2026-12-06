import os
import time
from openai import OpenAI
from app.memory import store, retrieve

client = OpenAI(
    base_url=os.environ["API_BASE_URL"],
    api_key=os.environ["API_KEY"]
)

MODEL = "gpt-4.1-mini"


# -------------------------------
# 🧠 LLM CALL
# -------------------------------
def llm(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "You are an expert SQL AI agent."},
            {"role": "user", "content": prompt}
        ]
    )
    return response.choices[0].message.content.strip()


# -------------------------------
# 🛠️ SQL EXECUTION TOOL
# -------------------------------
def run_sql(conn, query):
    try:
        start = time.time()
        cur = conn.cursor()
        cur.execute(query)
        result = cur.fetchall()
        exec_time = time.time() - start
        return result, None, exec_time
    except Exception as e:
        return None, str(e), 0


# -------------------------------
# 📊 EXECUTION PLAN TOOL
# -------------------------------
def get_execution_plan(conn, query):
    try:
        cur = conn.cursor()
        cur.execute(f"EXPLAIN QUERY PLAN {query}")
        return cur.fetchall()
    except Exception:
        return []


# -------------------------------
# 🔍 PLAN ANALYSIS (INTELLIGENT)
# -------------------------------
def analyze_plan(plan):
    text = str(plan).lower()

    issues = []
    if "scan" in text:
        issues.append("Full table scan detected (slow)")
    if "no index" in text:
        issues.append("Missing index")
    if not issues:
        issues.append("Query seems efficient")

    return issues


# -------------------------------
# 🧠 AGENT LOOP (CORE)
# -------------------------------
def agent_loop(problem, schema, conn):
    logs = []
    memory_hit = retrieve(problem)

    if memory_hit:
        return {
            "from_memory": True,
            "query": memory_hit["query"]
        }

    # -------------------------------
    # 🧠 STEP 1: PLAN
    # -------------------------------
    plan_prompt = f"""
    You are a SQL agent planner.

    Problem:
    {problem}

    Schema:
    {schema}

    Give a step-by-step plan.
    """

    reasoning = llm(plan_prompt)
    logs.append({"stage": "plan", "output": reasoning})

    # -------------------------------
    # 🧠 STEP 2: GENERATE SQL
    # -------------------------------
    query = llm(f"Generate SQL query for:\n{problem}\nSchema:{schema}")
    logs.append({"stage": "generate", "query": query})

    # -------------------------------
    # 🔁 STEP 3: THINK-ACT LOOP
    # -------------------------------
    for step in range(3):
        result, error, exec_time = run_sql(conn, query)

        if error:
            fix_prompt = f"""
            Fix this SQL query.

            Query:
            {query}

            Error:
            {error}
            """
            query = llm(fix_prompt)

            logs.append({
                "stage": "fix",
                "step": step,
                "error": error,
                "new_query": query
            })

        else:
            logs.append({
                "stage": "execute",
                "result": result,
                "time": exec_time
            })
            break

    # -------------------------------
    # 📊 STEP 4: ANALYZE PLAN
    # -------------------------------
    plan_before = get_execution_plan(conn, query)
    issues = analyze_plan(plan_before)

    logs.append({
        "stage": "analysis",
        "issues": issues
    })

    # -------------------------------
    # ⚡ STEP 5: OPTIMIZE
    # -------------------------------
    optimize_prompt = f"""
    Optimize this SQL query.

    Query:
    {query}

    Issues:
    {issues}
    """

    optimized_query = llm(optimize_prompt)

    # -------------------------------
    # 📊 STEP 6: BENCHMARK
    # -------------------------------
    result_before, _, time_before = run_sql(conn, query)
    result_after, _, time_after = run_sql(conn, optimized_query)

    plan_after = get_execution_plan(conn, optimized_query)

    cost_comparison = {
        "before_time": time_before,
        "after_time": time_after,
        "improvement": time_before - time_after
    }

    logs.append({
        "stage": "benchmark",
        "before": time_before,
        "after": time_after
    })

    # -------------------------------
    # 🧠 STEP 7: EXPLAIN
    # -------------------------------
    explain_prompt = f"""
    Explain this SQL query and its optimization.

    Query:
    {optimized_query}

    Execution Plan:
    {plan_after}
    """

    explanation = llm(explain_prompt)

    # -------------------------------
    # 💾 STEP 8: MEMORY STORE
    # -------------------------------
    store(problem, optimized_query, True)

    # -------------------------------
    # 🎯 FINAL OUTPUT
    # -------------------------------
    return {
        "reasoning": reasoning,
        "final_query": optimized_query,
        "result": result_after,
        "execution_plan_before": plan_before,
        "execution_plan_after": plan_after,
        "issues_detected": issues,
        "cost_comparison": cost_comparison,
        "explanation": explanation,
        "logs": logs
    }