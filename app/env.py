import sqlite3
from app.tasks import get_task
from app.grader import grade


class SQLEnv:
    def __init__(self):
        self.conn = None
        self.current_task = None

    # 🔁 RESET ENVIRONMENT
    def reset(self, task_id=0):
        # Close old connection if exists
        if self.conn:
            self.conn.close()

        # Create fresh in-memory DB
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row  # ✅ Better structured results

        # Load task
        self.current_task = get_task(task_id)

        # Setup DB (tables + data)
        for stmt in self.current_task["setup"]:
            self.conn.execute(stmt)

        self.conn.commit()  # ✅ Ensure DB is saved

        # Initial observation
        observation = {
            "problem": self.current_task["problem"],
            "db_schema": self.current_task["schema"],
            "last_error": None,
            "query_result": None
        }

        return observation

    # ⚙️ STEP (execute SQL)

def step(self, action):
    query = action.sql_query

    try:
        # Execute query
        cursor = self.conn.cursor()
        cursor.execute(query)
        result = cursor.fetchall()

        # 🔥 EXECUTION PLAN
        plan_cursor = self.conn.cursor()
        plan_cursor.execute(f"EXPLAIN QUERY PLAN {query}")
        plan_rows = plan_cursor.fetchall()

        # Format plan
        execution_plan = [row[3] for row in plan_rows]

        # Grading
        score, feedback = self.grader.evaluate(query, result)

        done = score == 1.0

        return {
            "result": result,
            "execution_plan": execution_plan,
            "score": score,
            "feedback": feedback,
            "done": done
        }

    except Exception as e:
        return {
            "result": [],
            "execution_plan": [],
            "score": 0.0,
            "feedback": str(e),
            "done": False
        }

    # 📊 STATE (for inspection)
    def state(self):
        return {
            "problem": self.current_task["problem"],
            "db_schema": self.current_task["schema"]
        }