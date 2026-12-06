from fastapi import FastAPI, HTTPException
from app.env import SQLEnv
from app.models import Action
from app.agent import agent_loop

app = FastAPI()
env = SQLEnv()


# ✅ Home
@app.get("/")
def home():
    return {"message": "SQL OpenEnv Running"}


# ✅ Reset (REQUIRED by OpenEnv)
@app.get("/reset")
def reset(task_id: int = 0):
    try:
        return env.reset(task_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ✅ Step (REQUIRED by OpenEnv)
@app.post("/step")
def step(action: Action):
    try:
        return env.step(action)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ✅ Tasks list (REQUIRED)
@app.get("/tasks")
def tasks():
    return {
        "tasks": [
            {"id": 0, "level": "easy"},
            {"id": 1, "level": "medium"},
            {"id": 2, "level": "hard"}
        ]
    }


# ✅ State (REQUIRED)
@app.get("/state")
def state():
    return env.state()


# ✅ Grader endpoint (REQUIRED)
@app.get("/grader")
def grader():
    return {"message": "Grading happens during step execution"}


# ✅ Baseline endpoint (REQUIRED)
@app.get("/baseline")
def baseline():
    return {"message": "Run inference.py for baseline evaluation"}


# 🚀 AGENT ENDPOINT (Your advanced feature)
@app.post("/agent")
def run_agent(task_id: int = 0):
    try:
        obs = env.reset(task_id)

        result = agent_loop(
            obs["problem"],
            obs["db_schema"],
            env.conn
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
