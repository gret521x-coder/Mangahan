# Mangahan — Munder Difflin Agent Office

A desktop-style AI agent office inspired by Munder Difflin: a **Local office** (your machine, "You" at your desk) and a **Cloud office** (servers with agents at desks), each agent in its own sandbox, routed by an orchestrator, powered by your free LLM APIs.

## The system

| Element | What it is |
|---------|-----------|
| **Local Munder Difflin** | Your desk ("You"). The local office where you work. |
| **Cloud Munder Difflin** | A server building with agent desks on multiple floors — Agent Alpha (Research), Beta (Writing), Gamma (Code), Delta (Data). |
| **Orchestrator** | Routes every message to the right agent desk and logs each route. |
| **Sandboxed agents** | Each agent keeps its own isolated conversation history at its own desk — it cannot leave its desk. |
| **Never sleeps** | Cloud agents stay online on the server. |

## Stack

- **Backend:** Python + FastAPI (office state, per-agent sandboxed chat, orchestrator routing, LLM API proxy)
- **Frontend:** pixel-art office scene, clickable desks, sliding chat panel, orchestrator route log
- **Providers:** FreeLLM API, OpenRouter, Together AI, Groq (OpenAI-compatible)

## Setup

```bash
cd /home/user/Mangahan
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# edit .env and add at least one free API key
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

Open http://127.0.0.1:8000

### On your tablet (PWA)

The app is a Progressive Web Installable App:
1. Run the server on a computer on the same Wi-Fi as your tablet.
2. On the tablet, open Chrome → `http://<YOUR-COMPUTER-IP>:8000`.
3. Chrome menu (⋮) → **"Add to Home screen"**.
4. Mangahan installs like a native app, opens full-screen, and works offline once loaded.

## How it works

1. Click any agent desk in the Cloud office (or your Local desk) to open that agent's chat panel.
2. Assign a provider + model to the agent from the free APIs configured in `.env`.
3. Type a message — the **orchestrator** routes it to that agent's sandbox, the agent replies, and the conversation is saved at that desk only.
4. Watch the **Orchestrator** panel (desktop) to see every route logged.

## Get free API keys

Set one or more in `.env`:

```
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODELS=meta-llama/llama-3.1-8b-instruct:free

GROQ_API_KEY=gsk_...
GROQ_MODELS=llama-3.1-8b-instant

TOGETHER_API_KEY=...
TOGETHER_MODELS=meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo

FREELLM_API_KEY=...
FREELLM_API_BASE=https://api.freellmapi.com/v1
```

Restart the server after changing `.env`, then assign a provider/model at any desk and start chatting.

## Project structure

```
main.py            # FastAPI: office, agents, orchestrator, /api/chat proxy
requirements.txt
.env.example       # copy to .env, add your free API keys
static/
  index.html       # pixel-art office scene + chat panels
  style.css        # Munder Difflin pixel-art styles
  app.js           # desk clicks, agent chat, orchestrator
  manifest.json    # PWA install
  sw.js            # service worker (offline)
  icon-192.png / icon-512.png
```

Note: I could not run or extract the Linux AppImage binary in this sandbox, so I rebuilt the Munder Difflin office system from scratch as a web/PWA app with the same local + cloud office, orchestrator, and sandboxed-agent design.
