# Skills — teach your assistant to code better

**Agent Skills** are the open format Anthropic introduced for extending
Claude: a folder with one `SKILL.md` file — YAML frontmatter (`name` +
`description`) and a markdown body of instructions. The clever part is the
**three-level loading system**: the agent keeps only the ~100-word description
in context, loads the body when a task matches, and reads bundled files only
if needed. Cheap, modular, and portable between tools.

Spec in one breath: `name` ≤ 64 chars, lowercase/hyphens, **must match the
folder name**; `description` ≤ 1024 chars, third person, says *what and when*;
body ideally under 500 lines; optional `scripts/`, `references/`, `assets/`
subfolders.

## What ships in this repo

**Builders** — teach Claude to *make* things:

| Skill | Trigger it when | It enforces |
| --- | --- | --- |
| `build-app` | "make/build an app, tool, or website" | platform picked for the device (web-first on tablets), walking skeleton before features, run-after-every-slice, definition of done |
| `build-game` | "make/build a game or prototype" | core-loop sentence first, playable-early, delta-time game loop, feel/juice checklist, playtest loop, assets last |

**Quality control** — keep Claude honest *while* it builds:

| Skill | Trigger it when | It enforces |
| --- | --- | --- |
| `code-review` | "review this diff / PR / patch" | verdict first, severity-ordered findings with `file:line`, top-3 tests to add |
| `debug-methodically` | a bug, crash, or failing test | reproduce → isolate → one hypothesis → verify → fix root cause → regression test |
| `clean-refactor` | "clean this up" (no behavior change) | baseline tests, one small step + test each, prefer deleting, stop when it reads like prose |
| `write-tests` | "add tests / improve coverage" | boundaries & error paths first, one behavior per test, deterministic, fakes only at boundaries |

Making an app or game on your tablet? Say "make me a game" → `build-game`
kicks in → then "review what you just wrote" → `code-review`. The two halves
chain naturally.

They live in `.claude/skills/<name>/SKILL.md` — commit them, and everyone who
clones this repo inherits them.

## Where skills work

| Client | What to do |
| --- | --- |
| **Claude Code** (this repo) | nothing — project skills in `.claude/skills/` load automatically; invoke with `/code-review` or just describe the task |
| **Claude Code** (any project) | copy the folders to `~/.claude/skills/` (personal skills, all projects on that machine) |
| **claude.ai on your tablet** | zip a skill folder, upload at **claude.ai → Skills** (paid plans; manage at claude.ai/customize/skills) |
| **Our JARVIS** | automatic — see below |
| Anthropic's official examples | in Claude Code: `/plugin marketplace add anthropics/skills` then `/plugin install example-skills@anthropic-agent-skills` |

A skill is a plain folder — the same files work in all of these. (Claude Code
reads `.claude/skills/`; other agents like Codex use `.agents/skills/` — copy
there if you use both.)

## Using the skills with JARVIS

`jarvis.py` auto-loads skills from `.claude/skills/` in the workspace (plus
`JARVIS_SKILLS_DIR` if set). The model sees a name+description catalog in its
system prompt and **calls a `use_skill` tool** to load the body when a task
matches — the same on-demand pattern Claude Code uses.

```
JARVIS online · model=qwen3.7-plus · … · skills: clean-refactor, code-review, …
you    ▸ /skills                        ← list what's loaded
you    ▸ review my uncommitted changes  ← model calls use_skill(code-review)
· tool use_skill → ok
```

No key needed to try the tool plumbing — but of course you need a backend
(Qwen, FreeLLMAPI, Ollama…) for the model to think.

## FreeLLMAPI on a tablet — the honest setup

[FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) is a self-hosted
router that merges ~87 free provider tiers (Google AI Studio, Groq, Cerebras,
NVIDIA NIM, Mistral, OpenRouter…) into **one local endpoint** with automatic
failover. It runs on a computer (Docker or desktop app) — **and on Android
directly via Termux, no PC needed: see [`TERMUX.md`](TERMUX.md)**. It serves:

- OpenAI-compatible: `http://localhost:3001/v1` (unified key, starts `freellmapi-`)
- Anthropic Messages API: the bare origin `http://localhost:3001`

From a tablet on the same Wi-Fi (allow port 3001 through the PC's firewall):

```bash
JARVIS_BASE_URL=http://<pc-ip>:3001/v1 \
JARVIS_API_KEY=freellmapi-your-unified-key \
JARVIS_MODEL=auto python jarvis.py
```

**Two caveats worth knowing before you start:**

1. **`claude-sonnet-4-5` is a label, not a promise.** FreeLLMAPI routes those
   names to whatever free model is healthy in your pool — Gemini, Qwen, GLM,
   DeepSeek — unless you add a provider that actually serves Claude and pin
   the family under **Keys → Anthropic**. The thinking comes from the routed
   model either way.
2. **Skills live in the client, not the model.** Nothing is uploaded into
   Claude through FreeLLMAPI. Claude Code reads skills from disk; JARVIS
   injects them via the `use_skill` tool. That's why the same skill files
   work with any backend.

Keep FreeLLMAPI LAN-only (it's single-user by design — don't expose it to the
internet). Tablet options: the dashboard's Playground in your tablet browser,
or run `jarvis.py` on the tablet (e.g. Termux on Android) pointed at the PC.

## Writing your own

Start from any folder here, or the official template:

```bash
mkdir -p ~/.claude/skills/my-skill
```

```markdown
---
name: my-skill
description: Does X for Y. Use when the user asks for Z.
---

# My Skill

Step-by-step instructions Claude follows when this skill is active…
```

Rules that matter most: description decides **when** it triggers (use the
words you'd actually type), name matches folder, keep the body tight and push
long reference material into `references/` files.
