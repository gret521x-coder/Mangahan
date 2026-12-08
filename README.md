# Mangahan — JARVIS

A terminal AI assistant with **Qwen** as the brain. Streaming chat, session
memory, and *tools* (the model can check the time, read files in a jailed
workspace folder, and fetch web pages). One file, one dependency.

Works with **any OpenAI-compatible endpoint** — Alibaba Cloud Model Studio
(Qwen) by default, plus OpenRouter or local Ollama by changing one URL.

> New to JARVIS-style assistants? Read [`JARVIS.md`](JARVIS.md) — a guide to
> what they are and how the whole thing works, including voice and wake words.

## Quickstart (Qwen)

```bash
# 1. Get a key
#    https://modelstudio.console.alibabacloud.com/  → API Key page
#    (new accounts get 1M free tokens per model, 90 days, Singapore endpoint)

# 2. Configure
cp .env.example .env      # paste your key as JARVIS_API_KEY

# 3. Install & run
pip install -r requirements.txt
python jarvis.py
```

One-liner question mode for scripts:

```bash
python jarvis.py -q "Summarize the file notes/todo.txt in one sentence"
```

## Configuration (`.env` or environment variables)

| Variable | Default | Meaning |
| --- | --- | --- |
| `JARVIS_API_KEY` | — | your key (`DASHSCOPE_API_KEY` also accepted) |
| `JARVIS_BASE_URL` | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | endpoint |
| `JARVIS_MODEL` | `qwen3.7-plus` | model ID, **case-sensitive** |
| `JARVIS_WORKSPACE` | current dir | the only folder tools may read |
| `JARVIS_HISTORY_LIMIT` | `40` | messages resent each turn (cost control) |

Keys are **region-scoped**: a Singapore key only authenticates against the
Singapore endpoint. China accounts use `https://dashscope.aliyuncs.com/compatible-mode/v1`.
Alibaba recommends workspace-specific URLs
(`https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`)
for new integrations — set that as `JARVIS_BASE_URL` if you have one.

## Picking a Qwen model

| Model ID | Use it for | Price (per 1M tokens, approx.) |
| --- | --- | --- |
| `qwen3.7-plus` | default — balanced, tool calling, thinking mode | ~$0.32 in / $1.28 out |
| `qwen3.8-flash` | fast and cheap everyday chat | low |
| `qwen4-max` | strongest reasoning (flagship since Nov 2026) | ~$1.50 in / $4.50 out |
| `qwen3.8-max` | previous flagship | ~$2.50 in / $7.50 out |

Switch mid-session with `/model qwen3.8-flash`. Catalogs differ per region —
if a model isn't found, check the Model Studio console for your region's IDs.

**Local & free (no key):** with [Ollama](https://ollama.com) running
(`ollama pull qwen3:4b`), set `JARVIS_BASE_URL=http://localhost:11434/v1` —
no API key needed.

## Usage

```
you    ▸ what time is it?
jarvis ▸ <streams the answer, calling get_datetime first>
· tool get_datetime → ok
```

| Command | Effect |
| --- | --- |
| `/new` | fresh session (clears memory) |
| `/model <id>` | switch model on the fly |
| `/save` | transcript → `sessions/session-*.md` |
| `/help` | command list |
| `/exit` | quit |

**Flags:** `--thinking` (Qwen stream-of-thought, where supported), `--speak`
(offline TTS, needs `pip install pyttsx3`), `--workspace <dir>`, `--no-color`,
`-q "question"` (one-shot mode).

## Tools (what JARVIS can actually do)

| Tool | What it does | Safety |
| --- | --- | --- |
| `get_datetime` | real current date/time/timezone | read-only |
| `list_files` | list a folder | jailed to `JARVIS_WORKSPACE` |
| `read_file` | read a text file (~8 KB cap) | jailed to `JARVIS_WORKSPACE` |
| `fetch_url` | fetch a web page's readable text | http(s) only, size-capped |

No shell access by design — see the security notes in [`JARVIS.md`](JARVIS.md)
before ever adding a `run_command` tool.

## Skills (better coding, out of the box)

This repo ships six Agent Skills in `.claude/skills/` — builders
(`build-app`, `build-game`) and quality control (`code-review`,
`debug-methodically`, `clean-refactor`, `write-tests`) — in the official
SKILL.md format. **Claude Code** auto-loads them in this repo (or copy them to
`~/.claude/skills/` for every project); **JARVIS** loads them too — ask
"review my diff" and the model calls `use_skill(code-review)`, or run `/skills`
to list them. Full guide, including the FreeLLMAPI-on-a-tablet setup:
[`SKILLS.md`](SKILLS.md).

## Tests

Offline unit tests (fake client, no key, no network):

```bash
python -m unittest test_jarvis.py -v
```

## Roadmap

Phase 2–4 of the [`JARVIS.md`](JARVIS.md) plan: voice (faster-whisper + Piper),
"Hey Jarvis" wake word (Porcupine/openWakeWord), long-term memory (SQLite/RAG),
scheduled proactive tasks.

## Security notes

- The API key lives in `.env` (git-ignored). Never commit or share it.
- File tools are **path-jailed** to the workspace; tests enforce it.
- You pay per token — history is trimmed, and `/new` starts a clean session.
