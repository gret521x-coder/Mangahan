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

## Claude in a browser (three ways)

### Option A — the built-in Playground (zero install)

FreeLLMAPI's dashboard **is already a browser chat UI**: open
`http://localhost:5173` → Playground tab → pick any model from your pool.
Good for chatting; no file editing, no Claude Code features.

### Option B — Claude Code UI / CloudCLI (browser UI for the real claude CLI)

[siteboon/claudecodeui](https://github.com/siteboon/claudecodeui) is a
mobile-first web UI that drives your actual `claude` CLI (via the Agent SDK):
project file tree with editing, git commit/push in the UI, session history
auto-discovered from `~/.claude/`, touch-friendly, installable as a PWA from
the browser menu ("Add to home screen"). Because it spawns your `claude`, it
uses the **same env vars** — so it talks to FreeLLMAPI automatically.

⚠️ **Port collision:** FreeLLMAPI already owns `3001` (API) and `5173`
(dashboard), and this UI's defaults are exactly those. Fix it in `.env`:

```bash
pkg install -y git   # if not already
git clone https://github.com/siteboon/claudecodeui.git ~/claude-code-ui
cd ~/claude-code-ui
npm install --no-audit --no-fund    # may need: pkg install -y build-essential python
cp .env.example .env
sed -i 's/PORT=3001/PORT=3008/; s/3001/3008/; s/5173/5178/' .env
npm run dev
```

Open `http://localhost:5178` (backend on `3008`) → set the username/password
it asks for → your projects and sessions appear → chat. Two things to know:
all file-writing tools are **disabled by default** (enable selectively in the
gear icon → Tools Settings), and keep it LAN-only like everything else here.

Quick-try alternative without cloning: `npx @cloudcli-ai/cloudcli` — but on
this device the default port collides with FreeLLMAPI, so prefer the clone
route above.

### Option C — claude.ai itself (official, unrelated to FreeLLMAPI)

Open `claude.ai` in any browser: the real Claude chat, Anthropic account
required (paid plans for sensible usage). This is where **skills can be
uploaded** for Cowork/cloud sessions — but it never touches your FreeLLMAPI
pool and has no access to your tablet's files.

**Which one?** Chatting with free models → **A**. Doing coding work with
files and git from the couch → **B**. Needing the actual Anthropic Claude
(with your subscription) → **C**.

## "Which model is actually answering?"

Two layers to this in a FreeLLMAPI setup:

**The label you picked** — inside Claude Code, `/model` shows and changes
your selection (`opus`, `sonnet`, `fable`, `haiku` are *family labels*).
`/status` shows it too.

**The model that actually answers** — those names are routing aliases, not
guarantees. With default settings a free model from your pool (Gemini, Qwen,
GLM, DeepSeek…) writes the answer, and the actual model can differ per
request. Where to see the truth:

- **Dashboard → Analytics → "Recent calls"** — every request logged with the
  real provider and model. This is the definitive answer.
- Programmatically: the Anthropic response's `model` field and the
  `X-Routed-Via: <provider>/<model-id>` header (or `message_start.message.model`
  on streams) report the actual upstream model.
- **Keys → Anthropic tab** — the family→model mapping itself; `auto` means the
  router picks whatever healthy free model is available.

Want a *real* Claude (actual Opus/Sonnet/Fable from Anthropic)? Add a provider
that serves one (your own Anthropic API key) and pin the family to it on
**Keys → Anthropic**. Until then, enjoy the free pool — but don't believe the
name on the box.

## Installing skills — every route

Skills are just folders with a `SKILL.md`; where you put them decides who
gets them. From this repo you already have six.

**1. Personal (all projects on the tablet):**
```bash
git clone https://github.com/gret521x-coder/Mangahan.git
mkdir -p ~/.claude/skills
cp -r Mangahan/.claude/skills/* ~/.claude/skills/
```

**2. Project (only inside one repo, shared via git):** copy the skill folders
into `<repo>/.claude/skills/` and commit them — everyone who clones the repo
gets them automatically.

**3. Official packs via plugin marketplace (inside Claude Code):**
```
/plugin marketplace add anthropics/skills
/plugin install example-skills@anthropic-agent-skills
/plugin install document-skills@anthropic-agent-skills
```
Plugin skills are namespaced: `/example-skills:skill-name`.

**4. claude.ai (browser/Cowork):** zip a skill folder and upload it at
**claude.ai → Settings → Skills** (paid plans; manage at
claude.ai/customize/skills). Same SKILL.md format, so the files here upload
as-is. This is separate from Termux entirely.

**5. Verify what's loaded:** in Claude Code type `/` to browse commands, run
`/skills` to list installed skills, or just ask *"what skills are available?"*.
A skill whose description doesn't trigger? Rephrase your request using the
words from its description, or invoke it directly by name.

## Jupyter notebook on the tablet

Claude Code edits `.ipynb` files fine — pair it with a real notebook server
and you have a pocket data-science bench. All local Python; FreeLLMAPI only
powers the chat, the kernel runs on-device.

**Simple path (try this first, ~10 min):**
```bash
pkg install -y python python-pip python-pandas   # prebuilt pandas from Termux repos
pip install notebook                              # classic Jupyter Notebook
jupyter notebook
```
Copy the `http://127.0.0.1:8888/?token=…` URL it prints into Chrome. On a
tablet screen the classic **Notebook** interface beats JupyterLab (Lab's file
browser squeezes the notebook into a strip). Prefer Lab? `pip install
jupyterlab`, then `jupyter lab` — but expect the heavier build (see below).

**If pip fails compiling `pyzmq`** (common — ipykernel needs it):
```bash
pkg install -y build-essential libzmq rust
LDFLAGS="-lpython3.12" pip install --no-cache-dir pyzmq
pip install notebook
```

**Rules of the road (learned the hard way, per the 2026 roundups):**
- Never `pip install --upgrade pip` — Termux's patched pip forbids it.
- No usable GPU — heavy PyTorch/TensorFlow belongs on Colab/Kaggle in the
  browser, not on-device.
- Android 12+ phantom-process limits can kill background servers: wake lock +
  battery optimization off (same as for FreeLLMAPI).
- Want it as an app icon? JupyterLite installs as a PWA from the browser, or
  serve `jupyter notebook` and "Add to home screen".

**No-terminal alternatives:** **Pydroid 3** (Play Store, bundles Jupyter) is
the zero-setup option; **Colab/Kaggle** when you need GPUs.

**Workflow with Claude Code:** keep notebooks in a project folder, run
`jupyter notebook` in one Termux session, `llm` in another, and ask Claude to
"add a cell that plots the CSV in this folder" — it edits the .ipynb, you
rerun the kernel.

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
