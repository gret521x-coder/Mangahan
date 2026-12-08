#!/data/data/com.termux/files/usr/bin/bash
# install-freellmapi.sh — one-paste FreeLLMAPI installer for Termux (Android).
# Repo: https://github.com/gret521x-coder/Mangahan (see TERMUX.md for the manual path)
# Re-run safe: skips finished steps, pulls updates if the folder already exists.

set -euo pipefail
trap 'echo ""; echo "❌ Failed at line $LINENO. Scroll up, screenshot the first red error, and ask for help." ' ERR

DIR="$HOME/freellmapi"
REQUIRED_NODE="22.13"

say() { printf "\n\033[1;36m== %s ==\033[0m\n" "$1"; }

# --- 1. Packages ------------------------------------------------------------
if ! command -v node >/dev/null 2>&1 || ! command -v git >/dev/null 2>&1; then
  say "Installing Node.js LTS + git (first time only, few minutes)"
  pkg update -y
  pkg install -y nodejs-lts git
fi

NODE_OK="$(printf '%s\n' "$REQUIRED_NODE" "$(node -v | sed 's/^v//' | cut -d. -f1,2)" | sort -V | head -1)"
if [ "$NODE_OK" != "$REQUIRED_NODE" ]; then
  say "Node.js too old"
  echo "You have $(node -v), need >= v$REQUIRED_NODE (for Node's built-in SQLite)."
  echo "Run:  pkg upgrade -y && pkg install -y nodejs-lts   then re-run this script."
  exit 1
fi
echo "Node $(node -v) ✔"

# Keep Android from suspending the server (needs Termux:API add-on, optional).
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null \
  && echo "Wake lock held ✔ (Android won't kill Termux as easily)" \
  || echo "(tip: install the Termux:API add-on and run 'pkg install -y termux-api' for a wake lock)"

# --- 2. Get the code --------------------------------------------------------
if [ -d "$DIR/.git" ]; then
  say "FreeLLMAPI folder exists — pulling updates"
  git -C "$DIR" pull --ff-only
else
  say "Cloning FreeLLMAPI (~15 min mostly npm, go make coffee)"
  git clone --depth 1 https://github.com/tashfeenahmed/freellmapi.git "$DIR"
fi

# --- 3. Encryption key for stored provider keys -----------------------------
if [ -f "$DIR/.env" ]; then
  echo ".env already exists — keeping your existing ENCRYPTION_KEY ✔"
else
  say "Generating ENCRYPTION_KEY (encrypts the provider keys you store)"
  KEY="$(node -e 'console.log(require("crypto").randomBytes(32).toString("hex"))')"
  printf 'ENCRYPTION_KEY=%s\nPORT=3001\n' "$KEY" > "$DIR/.env"
  echo ".env written ✔ (keep it private — never commit or share it)"
fi

# --- 4. Dependencies --------------------------------------------------------
say "npm install (the long step; approve the 'esbuild' script if npm asks)"
( cd "$DIR" && npm install --no-audit --no-fund )
# A warning about better-sqlite3 on Android is harmless — Node's built-in
# SQLite is used instead. If esbuild ever fails:
#   pkg install -y esbuild && export ESBUILD_BINARY_PATH="$(command -v esbuild)"

# --- 5. The 'llm' shortcut (server + claude in one command) -----------------
if [ -n "${PREFIX:-}" ] && curl -fsSL \
  "https://raw.githubusercontent.com/gret521x-coder/Mangahan/arena/d8192baf-mangahan/llm.sh" \
  -o "$DIR/llm.sh" 2>/dev/null; then
  cp "$DIR/llm.sh" "$PREFIX/bin/llm" && chmod +x "$PREFIX/bin/llm" \
    && say "Installed the 'llm' shortcut ✔"
  echo "    From now on, one command starts everything:   llm"
  echo "    ('llm stop' stops the server, 'llm log' tails it.)"
else
  say "Skipped the 'llm' shortcut (offline?)"
  echo "    Grab llm.sh from the Mangahan repo later — it's optional."
fi

cat <<DONE

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Install complete.

Start the server:

    cd ~/freellmapi && npm run dev

Then open in your tablet browser:
    Dashboard : http://localhost:5173
    API (OpenAI-style)  : http://localhost:3001/v1
    API (Anthropic-style): http://localhost:3001

First dashboard visit: create your local account → Keys page →
add free provider keys → copy your unified key (freellmapi-…).
Full guide: TERMUX.md in github.com/gret521x-coder/Mangahan
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DONE
