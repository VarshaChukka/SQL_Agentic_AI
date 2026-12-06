import os
from openai import OpenAI
import requests

# ✅ LLM PROXY (MANDATORY - provided by hackathon)
API_BASE_URL = os.getenv("API_BASE_URL")
API_KEY = os.getenv("API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4.1-mini")

if API_BASE_URL is None or API_KEY is None:
    raise ValueError("API_BASE_URL and API_KEY are required")

# ✅ OpenAI client via LiteLLM proxy
client = OpenAI(
    base_url=os.environ["API_BASE_URL"],
    api_key=os.environ["API_KEY"]
)

# ✅ Your FastAPI environment (DO NOT CHANGE)
ENV_URL = "https://varshachukka-sql-debugging-repl-environment.hf.space"


def generate_sql(problem):
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "You are an expert SQL generator. Only return SQL query."},
            {"role": "user", "content": problem}
        ]
    )

    sql = response.choices[0].message.content.strip()
    sql = sql.replace("```sql", "").replace("```", "").strip()
    return sql


def run_task(task_id):
    step_count = 0
    rewards = []
    success = False

    print(f"[START] task={task_id} env=sql-debug model={MODEL_NAME}")

    try:
        # ✅ RESET (POST required)
        res = requests.post(f"{ENV_URL}/reset?task_id={task_id}")
        res_json = res.json()

        problem = res_json["problem"]


        # GENERATE SQL
        action = generate_sql(problem)
        step_count += 1

        # STEP
        step_res = requests.post(
            f"{ENV_URL}/step",
            json={"sql_query": action}
        )
        step_json = step_res.json()

        reward = float(step_json[1]["score"])
        done = step_json[2]

        rewards.append(f"{reward:.2f}")

        print(
            f"[STEP] step={step_count} action={action} reward={reward:.2f} "
            f"done={'true' if done else 'false'} error=null"
        )

        success = done

    except Exception as e:
        error_msg = str(e).replace("\n", " ")

        print(
            f"[STEP] step={step_count} action=null reward=0.00 done=false error=\"{error_msg}\""
        )

    print(
        f"[END] success={'true' if success else 'false'} "
        f"steps={step_count} rewards={','.join(rewards) if rewards else '0.00'}"
    )


if __name__ == "__main__":
    for task_id in range(3):
        run_task(task_id)