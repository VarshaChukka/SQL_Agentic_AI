from services.privacy import safe_text
from preferences import presentation
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from config import get_settings

router = APIRouter()
settings = get_settings()

from langchain_groq import ChatGroq
chat_llm = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=settings.groq_api_key,
    temperature=0.3,
    max_tokens=2048,
    max_retries=1,
    timeout=settings.agent_timeout_seconds,
)

SYSTEM_PROMPT = """You are a helpful SQL and database expert assistant embedded in a SQL IDE.
Help developers with SQL queries, execution plans, indexes, performance, and database concepts.
Be conversational, concise, and helpful. Use markdown for code.
Always use ```sql blocks for SQL. Remember conversation history and refer back naturally."""


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=16000)

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = Field(default_factory=list, max_length=400)
    context_sql: Optional[str] = None


async def send_message(request: ChatRequest):
    messages = [SystemMessage(content=SYSTEM_PROMPT+"\n"+presentation.get())]
    if request.context_sql and request.context_sql.strip():
        messages.append(HumanMessage(
            content=f"Current SQL in editor:\n```sql\n{safe_text(request.context_sql)[0]}\n```"
        ))
    for msg in request.history[-12:]:
        messages.append(HumanMessage(content=safe_text(msg.content)[0]) if msg.role == 'user'
                        else AIMessage(content=safe_text(msg.content)[0]))
    messages.append(HumanMessage(content=safe_text(request.message)[0]))

    try:
        response = await chat_llm.ainvoke(messages)
        return {"reply": response.content}
    except Exception as e:
        raw = str(e)
        if "429" in raw or "rate_limit" in raw.lower():
            m = re.search(r'try again in ([0-9]+m[0-9.]+s|[0-9]+\.[0-9]+s)', raw, re.I)
            raise HTTPException(429, detail=f"Rate limit. Try again in {m.group(1) if m else 'a few minutes'}.")
        raise HTTPException(500, detail="Chat provider unavailable.")
