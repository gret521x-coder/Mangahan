# FreeLLMAPI on your tablet (Termux)

Verified against the official FreeLLMAPI docs and repo (Dec 2026): Android/Termux
is a supported, community-supported path — the server detects Android and uses
Node's built-in `node:sqlite`, so **no compiler toolchain, no Docker, no NDK**.
Source: `docs/en/install/02-android-termux.md` in the FreeLLMAPI repo.

What you end up with: your tablet runs the whole free-model router locally —
dashboard + API at `localhost:3001/v1`, no PC needed.

## 0. Before you start

- **Android 7+**, ~1 GB free storage.
- Install **Termux from F-Droid** (<https://f-droid.org/packages/com.termux/>)
  or GitHub — **NOT the Play Store build** (outdated, broken).
  Never mix Termux packages from different stores.
- Wi-Fi or data on (providers are reached over the internet).

### What about Docker? (do I need it?)

**No — but let's be precise.** Docker is a PC program that runs apps inside
pre-packed "containers". Native Docker needs kernel features Android hides
from normal apps, which is why there's no Play Store Docker.

**Correction (thanks to a sharp-eyed find):** projects like
[Pockr](https://github.com/AI2TH/Pockr) get around this — a single APK that
boots a QEMU-emulated Alpine Linux VM and runs a real Docker daemon inside,
no root needed. It genuinely works (their tests pulled and ran `nginx` and
`busybox` on real hardware), FreeLLMAPI even publishes ARM64 images, and a
foreground service keeps the VM alive.

**For FreeLLMAPI on this tablet, we still recommend the direct Termux route:**

| | Termux (direct) | Pockr (Docker-in-VM) |
| --- | --- | --- |
| Speed | native CPU | full CPU **emulation** (several× slower) |
| Storage | native fs | Docker `vfs` driver ("less efficient" per Pockr's own docs) |
| Networking | direct | SLIRP user-mode network, `--network host` only |
| Maturity | officially documented by FreeLLMAPI | v1.0.0, no stop/logs UI yet, recent restart-loop bugs |
| Setup | ~15 min | 163 MB APK + ~5 min first boot |

Pockr is a great project and worth watching — ideal if you want to run *other*
containers on-device. But running an LLM router inside an emulated VM, on a
tablet, when the same software runs natively one layer up, buys you nothing
but overhead. Docker only becomes relevant if you later install FreeLLMAPI on
a Windows/Mac/Linux computer instead
(`curl -fsSL https://freellmapi.co/install.sh | bash` uses Docker for you).

## 1. Prepare Termux (~5 min)

```bash
pkg update -y && pkg upgrade -y
pkg install -y nodejs-lts git termux-api
node --version        # must print v22.13 or newer (v24 LTS ideal)
```

If `node --version` is too old: `pkg install nodejs` (current channel) or
upgrade again. Too old means `node:sqlite` won't exist and the server
can't start.

## 2. Get FreeLLMAPI (~15 min, most of it npm downloading)

### Fast path: one paste (recommended)

This repo is public, so you can fetch a ready-made installer and run it:

```bash
curl -fsSL https://raw.githubusercontent.com/gret521x-coder/Mangahan/arena/d8192baf-mangahan/install-freellmapi.sh -o install-freellmapi.sh
bash install-freellmapi.sh
```

It does everything in §1–§4 below: checks/installs Node, holds a wake lock,
clones FreeLLMAPI, generates `ENCRYPTION_KEY`, runs `npm install`, and prints
the exact command to start the server. Re-running it is safe — it picks up
where it left off. When it finishes:

```bash
cd ~/freellmapi && npm run dev
```

(Once this branch merges to `main`, `…/arena/d8192baf-mangahan/…` in the URL
becomes `…/main/…`.)

### Manual path (same result, step by step)

```bash
git clone https://github.com/tashfeenahmed/freellmapi.git
cd freellmapi
npm install --no-audit --no-fund
```

Notes:

- If npm asks you to **approve dependency install scripts**, approve the
  `esbuild` one, then run `npm install` again.
- A warning about the optional `better-sqlite3` package is **harmless on
  Android** — it's replaced by the built-in driver.
- On Android 12+: if processes die randomly later, see §6.

## 3. Configure and start

```bash
ENCRYPTION_KEY="$(node -e 'console.log(require("crypto").randomBytes(32).toString("hex"))')"
printf "ENCRYPTION_KEY=%s\nPORT=3001\n" "$ENCRYPTION_KEY" > .env
npm run dev
```

`ENCRYPTION_KEY` encrypts the provider keys you'll store; set it once, keep it
in `.env` (already git-ignored by them), never commit/share it. A dev fallback
key exists, but don't rely on it once real keys are in.

When it's up:

- **Dashboard:** <http://localhost:5173> (open in your tablet browser)
- **OpenAI-style API:** `http://localhost:3001/v1`
- **Anthropic-style API:** `http://localhost:3001` (bare origin)

## 4. First run in the dashboard

1. Create your local account (from the tablet's own browser this is frictionless).
2. **Keys page** → the no-key providers already work; add free keys you have
   (Google AI Studio, Groq, Cerebras, NVIDIA NIM, Mistral, OpenRouter…) for
   more models and speed. Each provider = your own free account.
3. Copy the **unified key** (starts with `freellmapi-`) from the Keys page —
   every client uses this one key.
4. Try the **Playground** tab to confirm a model answers.

## 5. Use it from the tablet

**Browser:** the dashboard Playground — done.

### One command: `llm` (recommended)

`install-freellmapi.sh` installs a shortcut that does the whole dance for you:
starts the server if it isn't running, holds a wake lock, remembers your
unified key on first use, and drops you into Claude Code:

```bash
llm            # server up? → launch claude (first run asks for the key once)
llm stop       # stop the server (releases the wake lock)
llm log        # watch the server log
llm status     # is it up?
```

Optional Android integration: with the **Termux:Widget** add-on (same F-Droid
store as Termux), copy the script to `~/.shortcuts/llm` and it becomes a
home-screen app icon — tap to start everything. With **Termux:Boot**, drop a
command into `~/.termux/boot/` to start the server at device boot.

### JARVIS (this repo) in Termux:

```bash
pkg install -y python python-pip
pip install openai
JARVIS_BASE_URL=http://localhost:3001/v1 \
JARVIS_API_KEY=freellmapi-your-unified-key \
JARVIS_MODEL=auto python jarvis.py
```

**Claude Code in Termux** — full walkthrough in [CLAUDE-TERMUX.md](CLAUDE-TERMUX.md)
(install via the maintained `claude-code-android` installer, then wire it here).
Short version once installed:

```bash
export ANTHROPIC_BASE_URL=http://localhost:3001
export ANTHROPIC_AUTH_TOKEN=freellmapi-your-unified-key   # NOT ANTHROPIC_API_KEY
export CLAUDE_CODE_AUTO_MODE_SERVER=0
claude
```

Remember: `claude-sonnet-4-5` and friends are **labels** that route to your
free pool (Gemini/Qwen/GLM/DeepSeek…) unless you pin a real Claude provider
under Keys → Anthropic. Skills in `.claude/skills/` still work — they live in
the client, not the backend (see [SKILLS.md](SKILLS.md)).

## 6. Keep it alive (Android fights you here)

- `termux-wake-lock` — hold a wake lock while the server runs
  (`termux-wake-unlock` to release when done).
- Android Settings → Apps → Termux → **Battery → Unrestricted/No optimization**.
- Android 12+ kills background processes aggressively (phantom process
  killer). If the server dies when unplugged: disable battery optimization,
  keep the wake lock, and consider `adb shell settings put global
  settings_enable_monitor_phantom_procs false` (Android 12L+; requires adb).
- FreeLLMAPI is **single-user by design**: keep it off the public internet.
  For access from another device on your LAN: `HOST=0.0.0.0 npm run dev:lan`,
  then `http://<tablet-ip>:5173` (find it with `ip addr show wlan0`). Prefer
  Tailscale over any port-forwarding.

## 7. Updating & data

```bash
git pull --ff-only
npm install --no-audit --no-fund
npm run dev
```

Your config, provider keys, and usage history live in the SQLite DB under
`server/data/` — back up that folder (and your `.env`) by copying it.

## Troubleshooting (official + field notes)

| Symptom | Fix |
| --- | --- |
| `node:sqlite is unavailable` | Node too old → `pkg upgrade -y && pkg install -y nodejs-lts`, re-check version ≥ 22.13 |
| `concurrently: not found` | install didn't finish → rerun `npm install --no-audit --no-fund`, fix the first real error |
| esbuild binary fails / `npm run dev` dies on esbuild | community workaround: `pkg install -y esbuild` then `export ESBUILD_BINARY_PATH=$(which esbuild)` before `npm run dev` |
| Port already in use | stop the other process or set `PORT=3002` in `.env` |
| Dies when screen turns off | wake lock + battery optimization (§6) |
| 401 from a provider | that key/region mismatch — re-check the provider's own key |
