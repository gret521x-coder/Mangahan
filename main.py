"""Mangahan — Munder Difflin style AI agent office.

Local office (this machine) + Cloud office (servers), each agent at its own
desk in its own sandbox, routed by an orchestrator, powered by your free
LLM APIs (FreeLLM, OpenRouter, Together, Groq).
"""
import os
import json
import uuid
import asyncio
import httpx
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Mangahan - Agent Office")
app.mount("/static", StaticFiles(directory="static"), name="static")

# ---------------------------------------------------------------------------
# Provider definitions (OpenAI-compatible chat completions)
# ---------------------------------------------------------------------------
PROVIDER_DEFS = {
    "freellm": {
        "name": "FreeLLM API",
        "key_env": "FREELLM_API_KEY",
        "base_env": "FREELLM_API_BASE",
        "models_env": "FREELLM_MODELS",
        "default_base": "https://api.freellmapi.com/v1",
        "default_models": [],
    },
    "openrouter": {
        "name": "OpenRouter",
        "key_env": "OPENROUTER_API_KEY",
        "base_env": "OPENROUTER_API_BASE",
        "models_env": "OPENROUTER_MODELS",
        "default_base": "https://openrouter.ai/api/v1",
        "default_models": [
            "meta-llama/llama-3.1-8b-instruct:free",
            "google/gemma-2-9b-it:free",
        ],
    },
    "together": {
        "name": "Together AI",
        "key_env": "TOGETHER_API_KEY",
        "base_env": "TOGETHER_API_BASE",
        "models_env": "TOGETHER_MODELS",
        "default_base": "https://api.together.xyz/v1",
        "default_models": ["meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"],
    },
    "groq": {
        "name": "Groq",
        "key_env": "GROQ_API_KEY",
        "base_env": "GROQ_API_BASE",
        "models_env": "GROQ_MODELS",
        "default_base": "https://api.groq.com/openai/v1",
        "default_models": ["llama-3.1-8b-instant", "gemma2-9b-it"],
    },
}


def provider_config(pid: str) -> Optional[dict]:
    cfg = PROVIDER_DEFS.get(pid)
    if not cfg:
        return None
    return {
        "id": pid,
        "name": cfg["name"],
        "api_key": os.getenv(cfg["key_env"]),
        "base_url": os.getenv(cfg["base_env"]) or cfg["default_base"],
        "models": [
            m.strip() for m in (os.getenv(cfg["models_env"]) or "").split(",") if m.strip()
        ] or cfg["default_models"],
    }


def list_providers() -> List[dict]:
    out = []
    for pid in PROVIDER_DEFS:
        c = provider_config(pid)
        if c:
            out.append({
                "id": c["id"],
                "name": c["name"],
                "has_key": bool(c["api_key"]),
                "models": c["models"],
            })
    return out


# ---------------------------------------------------------------------------
# Agent / sandbox model
# ---------------------------------------------------------------------------
class AgentState(str):
    IDLE = "idle"
    WORKING = "working"
    SLEEPING = "sleeping"
    OFFLINE = "offline"


class Agent(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str
    role: str = "Agent"
    location: str = "local"  # local | cloud
    desk: int = 0
    state: str = AgentState.IDLE
    provider: Optional[str] = None
    model: Optional[str] = None
    system_prompt: str = ""
    last_active: float = 0.0
    # sandboxed conversation history (isolated per agent)
    history: List[dict] = Field(default_factory=list)


# In-memory agent office
OFFICE: Dict[str, Agent] = {}
ORCHESTRATOR_ROUTE_LOG: List[dict] = []


def seed_office():
    """Create the default office: local desk (You) + cloud agent desks."""
    if OFFICE:
        return
    import time
    now = time.time()

    # Local office — "You" at your desk (not an LLM agent, the user)
    OFFICE["you"] = Agent(
        id="you", name="You", role="You",
        location="local", desk=0, state=AgentState.IDLE,
        last_active=now,
    )

    # Cloud office agents, each in their own sandbox at a desk
    cloud_agents = [
        ("Agent Alpha", "Research", 1),
        ("Agent Beta", "Writing", 2),
        ("Agent Gamma", "Code", 3),
        ("Agent Delta", "Data", 4),
    ]
    for name, role, desk in cloud_agents:
        OFFICE[name.lower().replace(" ", "-")] = Agent(
            name=name, role=role, location="cloud", desk=desk,
            state=AgentState.IDLE, last_active=now,
        )


seed_office()


# ---------------------------------------------------------------------------
# Chat to a specific agent (sandboxed)
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    agent_id: str
    message: str
    provider: Optional[str] = None
    model: Optional[str] = None


class ChatResponse(BaseModel):
    agent_id: str
    reply: str
    provider: Optional[str]
    model: Optional[str]


async def call_llm(provider: str, model: str, messages: List[dict]) -> str:
    cfg = provider_config(provider)
    if not cfg or not cfg["api_key"]:
        raise HTTPException(status_code=400, detail=f"No API key for {provider}")
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg['api_key']}",
        "Content-Type": "application/json",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://mangahan.local"
        headers["X-Title"] = "Mangahan"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "stream": False,
    }
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        data = resp.json()
    return data["choices"][0]["message"]["content"]


@app.post("/api/chat", response_model=ChatResponse)
async def chat_to_agent(req: ChatRequest):
    if req.agent_id not in OFFICE:
        raise HTTPException(status_code=404, detail="Agent not found at that desk")
    agent = OFFICE[req.agent_id]

    provider = req.provider or agent.provider
    model = req.model or agent.model
    if not provider or not model:
        raise HTTPException(
            status_code=400,
            detail=f"{agent.name} has no provider/model assigned. Open the desk and pick one.",
        )

    # Orchestrator log
    ORCHESTRATOR_ROUTE_LOG.append({
        "ts": __import__("time").time(),
        "agent": agent.name,
        "provider": provider,
        "model": model,
    })

    # Sandboxed history for this agent
    agent.state = AgentState.WORKING
    agent.last_active = __import__("time").time()
    history = list(agent.history)
    if agent.system_prompt:
        history = [{"role": "system", "content": agent.system_prompt}] + history
    history.append({"role": "user", "content": req.message})

    try:
        reply = await call_llm(provider, model, history)
    except HTTPException:
        agent.state = AgentState.IDLE
        raise
    except Exception as e:
        agent.state = AgentState.IDLE
        raise HTTPException(status_code=500, detail=str(e))

    history.append({"role": "assistant", "content": reply})
    agent.history = history[-50:]  # keep sandbox bounded
    agent.state = AgentState.IDLE

    return ChatResponse(
        agent_id=agent.id, reply=reply, provider=provider, model=model
    )


# ---------------------------------------------------------------------------
# Office endpoints
# ---------------------------------------------------------------------------
@app.get("/api/office")
async def get_office():
    return {
        "agents": [
            {
                "id": a.id, "name": a.name, "role": a.role,
                "location": a.location, "desk": a.desk, "state": a.state,
                "provider": a.provider, "model": a.model,
                "last_active": a.last_active,
                "has_history": len(a.history) > 0,
            }
            for a in OFFICE.values()
        ]
    }


@app.get("/api/agents/{agent_id}")
async def get_agent(agent_id: str):
    if agent_id not in OFFICE:
        raise HTTPException(status_code=404, detail="Desk empty")
    a = OFFICE[agent_id]
    return {
        "id": a.id, "name": a.name, "role": a.role, "location": a.location,
        "desk": a.desk, "state": a.state, "provider": a.provider, "model": a.model,
        "system_prompt": a.system_prompt,
        "history": a.history,
    }


class AgentConfig(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    system_prompt: Optional[str] = None
    state: Optional[str] = None


@app.patch("/api/agents/{agent_id}")
async def configure_agent(agent_id: str, cfg: AgentConfig):
    if agent_id not in OFFICE:
        raise HTTPException(status_code=404, detail="Desk empty")
    a = OFFICE[agent_id]
    if cfg.provider is not None:
        a.provider = cfg.provider
    if cfg.model is not None:
        a.model = cfg.model
    if cfg.system_prompt is not None:
        a.system_prompt = cfg.system_prompt
    if cfg.state is not None:
        a.state = cfg.state
    return {"ok": True}


@app.get("/api/providers")
async def providers():
    return {"providers": list_providers()}


@app.get("/api/orchestrator")
async def orchestrator():
    return {
        "routes": ORCHESTRATOR_ROUTE_LOG[-50:],
        "agents": {aid: a.state for aid, a in OFFICE.items()},
    }


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.websocket("/ws/office")
async def office_ws(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            await websocket.send_json({"type": "office", "agents": {
                aid: {"state": a.state, "last_active": a.last_active}
                for aid, a in OFFICE.items()
            }})
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        pass
