# Mangahan — Animated Pixel Office (tablet-ready)

Animated pixel-art AI agent office inspired by Munder Difflin. Agents **walk between desks**, **idle-bob**, **talk with chat bubbles**, **drink coffee**, and **chat with each other**. Powered by your free LLM APIs (FreeLLM, OpenRouter, Together, Groq).

Built as a web/PWA app so it runs on your tablet — no APK needed. Install it to your home screen via Chrome "Add to Home screen."

## Features
- Pixel art agents (You, Alpha=Research, Beta=Writing, Gamma=Code, Delta=Data)
- Agents walk between desks with leg-bob animation
- Idle bobbing, talking head-nod, coffee-drinking sip animation
- Chat bubbles appear above heads when agents talk
- Agent-to-agent chat (one agent messages another, gets a reply)
- Orchestrator logs every route
- Tap any desk to open that agent's chat panel and message them directly

## Run on your tablet (Termux)

1. Install **Termux from F-Droid** (https://f-droid.org/packages/com.termux/ — not the Play Store version)
2. Open Termux:
   ```bash
   pkg update && pkg upgrade
   pkg install python git
   git clone https://github.com/gret521x-coder/Mangahan.git
   cd Mangahan
   pip install fastapi uvicorn httpx python-dotenv
   cp .env.example .env
   nano .env   # add a free API key (e.g. OPENROUTER_API_KEY=sk-or-...)
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```
3. On your tablet, open Chrome → `http://localhost:8000`
4. Chrome menu (⋮) → **"Add to Home screen"** — Mangahan installs like a real app

## Run on a computer
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# edit .env and add a free API key
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
# open http://127.0.0.1:8000
```

## Get free API keys

Set one in `.env`:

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

## Project structure

```
main.py            # FastAPI: office, agents, orchestrator, /api/chat proxy
requirements.txt
.env.example       # copy to .env, add your free API keys
static/
  index.html       # animated pixel office
  style.css        # animation keyframes (idle, walk, talk, drink)
  app.js           # animation engine + agent-to-agent chat
  manifest.json    # PWA install
  sw.js            # service worker (offline)
  pixel-you.png / pixel-alpha.png / pixel-beta.png / pixel-gamma.png / pixel-delta.png   # agent sprites
  pixel-coffee.png # coffee cup
  pixel-chatbubble.png # speech bubble template
  icon-192.png / icon-512.png
```

## APK note

This sandbox cannot compile a native Android `.apk` (no Android SDK/Java/Gradle). The PWA approach gives you a home-screen app on your tablet that works offline once loaded. If you need a true APK, you'd build it with Termux + WebView or a tool like Capacitor/Cordova on your own machine.
