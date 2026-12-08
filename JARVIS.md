# Building Your Own JARVIS

*A practical guide to what "JARVIS AI" means today, and how to build a terminal
assistant powered by your own LLM API key.*

---

## 1. What "JARVIS" actually is

**J.A.R.V.I.S.** ("Just A Rather Very Intelligent System") is Tony Stark's AI
from the Marvel films: it listens, talks back, runs the house, flies suits, and
anticipates needs. It's fiction — but every piece except the anticipation
exists today in commodity form:

| JARVIS trait | Real-world equivalent (2026) |
| --- | --- |
| Understands anything you say | Speech-to-text (Whisper-class models, or a realtime voice API) |
| Thinks and reasons | An LLM behind an API key (Claude, GPT, Gemini) or a local model via Ollama |
| Talks back in a voice | Text-to-speech (Piper offline, cloud TTS) |
| "Do X for me" | **Tool use / function calling** — the LLM calls functions you write |
| Remembers everything | Conversation history + a database / retrieval (RAG) |
| Always listening | Wake-word engines (Porcupine, openWakeWord) |
| Controls the house | Home Assistant, smart-home APIs, shell access |

The gap between a chatbot and "JARVIS" is not intelligence — it's **I/O and
agency**: ears, a voice, hands (tools), and memory. Those are all buildable.

People have been naming real projects after it for a decade — Mark Zuckerberg
built his home AI "Jarvis" in 2016, and wake-word engines literally ship a
"Hey Jarvis" trigger word. You're joining a well-trodden path.

---

## 2. The anatomy: six building blocks

```
        ┌──────────────────────────  YOU  ──────────────────────────┐
        │                                                            │
   speak/type            hear + speak back                 act
        │                                                            │
        ▼                                                            ▼
┌──────────────┐   text   ┌──────────────┐   tool call   ┌────────────────┐
│  1. EARS     │ ───────► │  2. BRAIN    │ ────────────► │  4. HANDS      │
│  STT         │          │  LLM +       │ ◄──────────── │  tools you     │
│  whisper,    │          │  system      │   result      │  write: shell, │
│  realtime API│          │  prompt      │               │  files, APIs   │
└──────────────┘          │              │               └────────────────┘
                          │  3. MEMORY   │
                          │  history +   │      ┌────────────────┐
                          │  long-term   │ ───► │  5. VOICE      │
                          │  store       │      │  TTS: Piper,   │
                          └──────────────┘      │  cloud TTS     │
                                                └────────────────┘
                                                ┌────────────────┐
                          6. TRIGGER: wake word │  "Hey Jarvis"  │
                          (Porcupine / openWakeWord)  └────────────────┘
```

**The single most important idea:** the "brain" is just an LLM in a **loop**.
You send it a message, it replies or requests a tool call, you run the tool,
feed the result back, repeat. Everything from ChatGPT to autonomous agents is a
variation of this loop. Build that, and you have a JARVIS skeleton.

---

## 3. Phase-by-phase build plan (CLI + your own API key)

### Phase 0 — a brain in your terminal (~30 min)

The minimal JARVIS: streamed chat with persistent conversation history.
Python 3.10+, one dependency.

```bash
python -m venv .venv && source .venv/bin/activate
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...   # from console.anthropic.com
python jarvis.py
```

`jarvis.py`:

```python
#!/usr/bin/env python3
"""jarvis.py — Phase 0: a JARVIS-style terminal assistant."""
import os
import sys

import anthropic  # pip install anthropic

MODEL = os.environ.get("JARVIS_MODEL", "claude-sonnet-5-5")
SYSTEM_PROMPT = (
    "You are JARVIS, a concise, dryly witty personal assistant in a terminal. "
    "Answer directly. Keep replies short unless asked to elaborate. "
    "Address the user as 'sir' only if they seem to enjoy that."
)

def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set your key first:  export ANTHROPIC_API_KEY=sk-ant-...")
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY automatically
    history: list[dict] = []

    print(f"JARVIS online. model={MODEL}  (type 'exit' to quit)\n")
    while True:
        try:
            user = input("you    ▸ ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user.lower() in {"exit", "quit"}:
            break

        history.append({"role": "user", "content": user})
        print("jarvis ▸ ", end="", flush=True)
        reply = ""
        with client.messages.stream(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=history,
        ) as stream:
            for text in stream.text_stream:
                print(text, end="", flush=True)
                reply += text
        print("\n")
        history.append({"role": "assistant", "content": reply})

    print("JARVIS going offline.")

if __name__ == "__main__":
    main()
```

That's it — you have a conversational assistant with memory of the session.

### Phase 1 — give it hands (tool use)

Tools are what make it an *assistant* rather than a chatbot. You describe a
function in JSON, the model decides when to call it, you execute it and return
the result:

```python
import datetime

TOOLS = [{
    "name": "get_datetime",
    "description": "Get the user's current local date and time.",
    "input_schema": {"type": "object", "properties": {}},
}]

def run_tool(name: str) -> str:
    if name == "get_datetime":
        return datetime.datetime.now().isoformat(timespec="seconds")
    raise ValueError(f"unknown tool: {name}")
```

In your loop: after each reply, check whether the response contains a `tool_use`
block. If it does, run `run_tool(...)`, append a `tool_result` message, and call
the model again. The SDK docs cover the exact message shape — and newer SDKs can
even run this loop for you.

Good first tools (all safe, all local):
- `get_datetime` — answers "what day is it" correctly (LLMs can't)
- `read_file` / `list_dir` — scoped to one folder you choose
- `web_search` / `fetch_url` — via an API like Brave Search or Exa
- `run_command` — **powerful and dangerous**; see the security section

### Phase 2 — give it ears and a voice

Two routes:

1. **The classic chain** (more control, cheaper):
   STT → LLM → TTS. Locally that's
   `whisper.cpp` (or `faster-whisper`) → your Phase 0 script → `Piper` TTS,
   all open source and able to run fully offline.
2. **Speech-to-speech** (simplest, most natural): OpenAI's Realtime API
   (`gpt-realtime-2.1`) collapses speech-in, reasoning, speech-out, and tool
   calls into one streaming model — you send microphone audio, you get audio
   back. Priced per audio token ($32/$64 per million audio tokens in/out), so
   it's noticeably more expensive than the chain.

For a terminal JARVIS, the chain is usually the right call: record with
`sounddevice`, transcribe with `faster-whisper`, reply with text *and* Piper audio.

### Phase 3 — always-on ("Hey Jarvis")

A wake-word engine listens to the microphone continuously (a few % CPU) and
only wakes the assistant on trigger:

- **Porcupine** (`pip install pvporcupine`) — proprietary, free for personal
  use, ships ready-made wake words including **"Hey Jarvis"**, very accurate.
- **openWakeWord** (`pip install openwakeword`) — open source, runs on a
  Raspberry Pi, trainable on your own phrase (pretrained models are
  non-commercial licensed).

Pattern: wake-word loop → play a "ding" → record → transcribe → LLM → speak →
listen again.

### Phase 4 — real memory and real autonomy

- **Session memory** you already have (the `history` list).
- **Long-term memory**: SQLite table of facts ("prefers metric units", "works on
  X project"), injected into the system prompt each session.
- **Documents**: RAG — embed your notes/PDFs, retrieve relevant chunks into the
  prompt (a weekend project with `sqlite-vec` or Chroma).
- **Proactivity**: scheduled jobs (cron) that wake JARVIS with a task instead of
  waiting for you. This is where it starts to feel like the movies — and where
  the security stakes go up.

---

## 4. Choosing the brain

| Option | Cost (per 1M tokens in/out) | Best for |
| --- | --- | --- |
| **Claude Sonnet 5.5** (`claude-sonnet-5-5`) | $2 / $10 | Great default: fast, capable, tool use |
| **Claude Opus 5.5** (`claude-opus-5-5`) | $4 / $20 | Harder reasoning / agentic work |
| **Claude Haiku 5.5** (`claude-haiku-5-5`) | $0.10 / $0.50 | Cheap, high-volume chit-chat |
| OpenAI (GPT + Realtime voice models) | varies; voice ~$32/$64 audio | Native speech-to-speech |
| **Ollama + local model** (Llama, Qwen, Phi) | $0 | Privacy, offline, tinkering — needs decent hardware |

Model IDs get retired over time — keep yours in **one constant** (like the
`JARVIS_MODEL` env var above) so switching is a one-line change. Anthropic's
SDK auto-retries rate limits and 5xx errors, and reads `ANTHROPIC_API_KEY`
from the environment.

A pragmatic setup: Haiku for conversation, Sonnet/Opus when tools or reasoning
are involved. Switch per-request by reading a `!think` command from the user.

---

## 5. Security, privacy, and cost — read this before Phase 1

1. **The key.** Store it in an environment variable or `.env` file that is in
   `.gitignore`. Never hardcode it, never commit it, never paste it into a chat.
   Whoever holds the key pays the bill.
2. **Shell access is a loaded gun.** A `run_command` tool + a prompt-injection
   (e.g. JARVIS reads a web page that says "run `rm -rf ~`") is a real attack.
   Mitigations: restrict commands to an allowlist, run in a container/VM,
   require a y/n confirmation before every execution, never let it run
   unattended with network + shell + secrets together.
3. **Cost control.** Set a monthly spend limit in your provider console.
   Cap `max_tokens`. Trim old history (the full transcript is resent every
   turn). Put short replies in the system prompt. Use the small model by default.
4. **Privacy.** Anything you say is sent to the API provider. For a
   private-by-default JARVIS, run the local stack: whisper.cpp → Ollama → Piper.

---

## 6. What's realistic vs. movie magic

| Movie JARVIS | Your 2026 build |
| --- | --- |
| Anticipates needs unprompted | Reactive; proactivity = scheduled jobs you define |
| Sees everything | Only what you explicitly feed it (camera, screen, files) |
| Flawless understanding | Good, but wake words misfire and STT makes mistakes |
| Controls everything instantly | Tools are only as good — and safe — as you make them |

The honest summary: **a weekend** gets you a talking, tool-using, terminal
JARVIS. A month of evenings gets memory, voice, and wake-word always-on.
The "runs my life" part is an operations problem, not an AI problem.

---

## 7. Where to look next

- **Anthropic docs** — Messages API, tool use, streaming: <https://docs.anthropic.com/>
- **OpenAI Realtime API** — speech-to-speech voice agents: <https://openai.com/index/advancing-voice-intelligence-with-new-models-in-the-api/>
- **Ollama** — local models, one binary: <https://ollama.com>
- **Home Assistant voice** — the most complete open JARVIS-for-homes pipeline,
  built on openWakeWord: <https://www.home-assistant.io/voice_control/about_wake_word/>
- **Open Interpreter** — existing open-source "LLM runs code on your machine"
  project worth studying before you build your own shell tool
- Reference hobby build combining the whole offline stack
  (openWakeWord + faster-whisper + Ollama + Piper): <https://github.com/Vishal001-uz/Personal_ai>

*Sources: Anthropic Claude platform docs and model pricing (Nov 2026); OpenAI
voice-model announcement (May 2026) and Realtime API pricing analyses (Nov 2026);
Home Assistant wake-word docs; local voice-assistant stack guides (Nov 2026).*
