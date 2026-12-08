# Claude Code on your tablet (Termux) → wired to FreeLLMAPI

Two different things are called "Claude":

- **Claude app** (chat) — install from the Play Store like any app. Needs an
  Anthropic account/subscription. Not what this guide is about.
- **Claude Code** (the terminal coding agent) — the thing that reads/writes
  files and runs commands for you. This guide installs it **on your tablet in
  Termux** and points it at your local FreeLLMAPI server, so the brain is your
  free-model pool and the whole setup fits in your pocket.

Prerequisite: FreeLLMAPI already running (see [TERMUX.md](TERMUX.md)) —
dashboard at `localhost:5173`, unified key (`freellmapi-…`) copied from the
Keys page.

## Step 1 — Install Claude Code in Termux

**Why the plain route doesn't work:** since v2.1.113 Claude Code ships as a
native binary per platform, and there is **no Android build** — a bare
`npm install -g @anthropic-ai/claude-code` on Termux leaves a dead stub. The
maintained community fix runs Anthropic's official Linux build under Termux's
`glibc-runner` compatibility layer ([claude-code-android], MIT, verified on
Pixels/Galaxy/Moto in 2026).

```bash
curl -fsSL https://raw.githubusercontent.com/ferrumclaudepilgrim/claude-code-android/main/install.sh -o install.sh
bash install.sh
```

Two yes/no prompts, ~5–10 min. Then **close and reopen Termux** (fresh
session) and check:

```bash
claude --version
```

- **Android 8/9/10?** Same commands but with `install-pinned.sh` instead of
  `install.sh` (installs the last JS-based version, 2.1.112).
- **Path A failing on your device?** Fallback is Path B: Ubuntu inside Termux
  via `pkg install proot-distro`, then Anthropic's own installer inside it
  (~2 GB, heavier but boring-reliable). Guide: that repo's `docs/install.md`.
- Sanity check your device is 64-bit: `uname -m` should print `aarch64`.

## Step 2 — Point Claude Code at FreeLLMAPI

> **Shortcut:** if you installed FreeLLMAPI with `install-freellmapi.sh`, the
> `llm` command does this whole step for you (starts the server, remembers the
> key, exports these vars, launches `claude`). Just run `llm`. The manual
> version below explains what it actually does.

Claude Code speaks the Anthropic Messages API, and FreeLLMAPI serves that API
at the bare origin `http://localhost:3001` (no `/v1` — Claude Code appends
`/v1/messages` itself).

```bash
cat >> ~/.bashrc <<'EOF'
export ANTHROPIC_BASE_URL=http://localhost:3001
export ANTHROPIC_AUTH_TOKEN=freellmapi-your-unified-key
export CLAUDE_CODE_AUTO_MODE_SERVER=0
EOF
source ~/.bashrc
```

Replace `freellmapi-your-unified-key` with the real key first.

**The classic trap:** it must be `ANTHROPIC_AUTH_TOKEN`, **not**
`ANTHROPIC_API_KEY` — with `API_KEY` set, Claude Code treats it as a
first-party Anthropic credential and refuses to start.
`CLAUDE_CODE_AUTO_MODE_SERVER=0` keeps auto-mode working behind a gateway.

**Automated alternative** (writes the settings for you, backs up first):

```bash
npx freellmapi setup-claude --url http://localhost:3001 --api-key freellmapi-your-unified-key
```

## Step 3 — Run it

```bash
llm      # if you have the shortcut (recommended)
# or manually:
claude   # with FreeLLMAPI running in another Termux session:
         #   cd ~/freellmapi && npm run dev
```

First-run: pick a theme, skip/ignore any login prompt (the env vars do the
auth). Test with something like "summarize what's in this folder". Check
`/model` — you'll see `claude-sonnet-4-5`-style names; remember these are
**labels** routed to your free pool (Gemini/Qwen/GLM/…) unless you pinned a
real Claude provider under **Keys → Anthropic** in the dashboard. Image
requests need a model with the **Vision** badge enabled, else you get
`422 no_vision_model`.

## Step 4 — Bring your skills

The four coding skills in this repo work on the tablet too — skills live in
the **client**, not the backend:

```bash
pkg install -y git
git clone https://github.com/gret521x-coder/Mangahan.git
mkdir -p ~/.claude/skills
cp -r Mangahan/.claude/skills/* ~/.claude/skills/
```

Now in any Claude Code session: `/build-app`, `/build-game` (make things),
`/code-review`, `/debug-methodically`, `/clean-refactor`, `/write-tests`
(keep things honest) — or just describe the task and Claude Code
auto-triggers them from the descriptions. Already cloned before? `cd
Mangahan && git pull` to get the new skills, then re-copy.

Can't find the skills? They live in the dot-folder `.claude/skills/` — hidden
from a casual `ls` and easy to miss on the GitHub page. Check with
`ls .claude/skills/` (6 folders expected) and re-copy if your clone was old:

```bash
cd Mangahan && git pull && ls .claude/skills/
mkdir -p ~/.claude/skills && cp -r .claude/skills/* ~/.claude/skills/
```

## Updating Claude Code

- **Installed via the installer (Path A):** the launcher checks daily by
  itself; force it with `claude --update-now`, confirm with `claude --version`.
  It keeps a backup of the last working version and rolls back on startup
  crashes.
- **Always-works option:** re-download and re-run the installer (it updates
  in place): `curl -fsSL https://raw.githubusercontent.com/ferrumclaudepilgrim/claude-code-android/main/install.sh -o install.sh && bash install.sh`
- **Pinned install (Android 8/9/10):** re-run `install-pinned.sh`; if
  Grep/Glob break afterwards, re-run that repo's `scripts/fix-ripgrep.sh`.
- **Note:** don't `npm update -g @anthropic-ai/claude-code` on Android — the
  npm package has no Android binary (that's why the installer exists); it
  just restores the dead stub.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `claude` prints "native binary not installed" / does nothing | you installed via plain npm — do Step 1's installer instead |
| `spawn …/vendor/ripgrep/arm64-android/rg … ENOENT`, Grep/Glob broken | re-run that repo's `scripts/fix-ripgrep.sh` (needed on the pinned 2.1.112 path; after each update) |
| Requests hang on startup / DNS failures | Path A pins Google DNS (8.8.8.8) for Claude Code by design; if you use a VPN/Pi-hole see their `docs/security-model.md` |
| `401` on every request | wrong/missing `ANTHROPIC_AUTH_TOKEN`, or key pasted with spaces — check `echo $ANTHROPIC_AUTH_TOKEN` |
| Claude Code refuses to start, mentions conflicting credentials | you set `ANTHROPIC_API_KEY` — unset it (`unset ANTHROPIC_API_KEY`), keep only `AUTH_TOKEN` |
| Dashboard unreachable while Claude Code says connection refused | the FreeLLMAPI server isn't running — start it first |

## Security (30-second version)

Claude Code is an **agent**: it reads files, runs commands, and goes online —
on the device that holds your photos and accounts. Don't give Termux broad
storage permission unless you mean it, don't paste secrets into prompts, keep
FreeLLMAPI off the public internet, and read the safety section of the
claude-code-android repo before granting more access. The full write-up is in
their [security docs][claude-code-android].

[claude-code-android]: https://github.com/ferrumclaudepilgrim/claude-code-android
