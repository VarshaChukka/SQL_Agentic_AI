from openai import OpenAI
import os

client = OpenAI(
    base_url=os.environ["API_BASE_URL"],
    api_key=os.environ["API_KEY"]
)

def plan(problem):
    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": "You are a SQL agent planner"},
            {"role": "user", "content": f"Plan steps to solve: {problem}"}
        ]
    )
    return response.choices[0].message.content