#!/data/data/com.termux/files/usr/bin/bash
# llm — one command: start FreeLLMAPI (if not already up) + launch Claude Code.
#
#   llm           start the server if needed, then run claude
#   llm stop      stop the FreeLLMAPI server
#   llm log       tail the server log
#   llm status    is the server running?
#
# The first `llm` run asks for your unified key once and remembers it in
# ~/.llm-key (0600). Grab it from the dashboard Keys page (freellmapi-...).
# Needs: curl (in the warm-up), claude (see CLAUDE-TERMUX.md).
set -euo pipefail

DIR="$HOME/freellmapi"
LOG="$DIR/server.log"
PING="http://127.0.0.1:3001/api/ping"   # FreeLLMAPI's own health endpoint

server_up() { curl -fsS "$PING" >/dev/null 2>&1; }

key_for_claude() {
  # Reuse a real env var if the user has one; otherwise ~/.llm-key.
  if [ -n "${ANTHROPIC_AUTH_TOKEN:-}" ]; then return 0; fi
  if [ -f "$HOME/.llm-key" ]; then
    export ANTHROPIC_AUTH_TOKEN="$(cat "$HOME/.llm-key")"
    return 0
  fi
  printf "Paste your FreeLLMAPI unified key (freellmapi-...), saved once to ~/.llm-key: "
  read -r KEY
  [ -n "$KEY" ] || { echo "No key given. Get it from the dashboard Keys page (http://localhost:5173)."; exit 1; }
  printf '%s' "$KEY" > "$HOME/.llm-key"
  chmod 600 "$HOME/.llm-key"
  export ANTHROPIC_AUTH_TOKEN="$KEY"
}

start_server() {
  if server_up; then echo "FreeLLMAPI already running ✔"; return 0; fi
  [ -d "$DIR" ] || { echo "No ~/freellmapi — run install-freellmapi.sh first (see TERMUX.md)."; exit 1; }
  echo "Starting FreeLLMAPI (log: $LOG)..."
  termux-wake-lock 2>/dev/null || true
  ( cd "$DIR" && nohup npm run dev >"$LOG" 2>&1 & )
  for i in {1..90}; do
    if server_up; then
      echo "Server up ✔  (dashboard: http://localhost:5173)"
      return 0
    fi
    sleep 1
  done
  echo "Server not responding after 90s. Last 20 log lines:"
  tail -20 "$LOG"
  exit 1
}

case "${1:-run}" in
  run)
    start_server
    key_for_claude
    export ANTHROPIC_BASE_URL=http://localhost:3001
    export CLAUDE_CODE_AUTO_MODE_SERVER=0
    command -v claude >/dev/null 2>&1 || {
      echo "claude is not installed — see CLAUDE-TERMUX.md in the Mangahan repo."
      exit 1
    }
    echo "Launching Claude Code... (server stays up afterwards; 'llm stop' stops it)"
    exec claude
    ;;
  stop)
    [ -f "$DIR/.server-pid" ] && kill "$(cat "$DIR/.server-pid")" 2>/dev/null || true
    pkill -f "$DIR" 2>/dev/null && echo "Stopped." || echo "Wasn't running."
    termux-wake-unlock 2>/dev/null || true
    ;;
  log)
    [ -f "$LOG" ] || { echo "No log yet — run 'llm' first."; exit 1; }
    tail -f "$LOG"
    ;;
  status)
    if server_up; then echo "running ✔ (dashboard: http://localhost:5173)"; else echo "not running"; fi
    ;;
  *)
    echo "usage: llm [run|stop|log|status]"
    exit 1
    ;;
esac
