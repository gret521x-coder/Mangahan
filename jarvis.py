#!/usr/bin/env python3
"""JARVIS — a terminal AI assistant with Qwen as the brain.

Talks to any OpenAI-compatible endpoint, so it works with:

  * Alibaba Cloud Model Studio (Qwen)      — default, uses DASHSCOPE_API_KEY
  * OpenRouter / any OpenAI-compatible API — set JARVIS_BASE_URL + key
  * Local Ollama                            — set JARVIS_BASE_URL=http://localhost:11434/v1

Features: streaming replies, session memory, tool use (the model can check the
time, read files inside a jailed workspace folder, and fetch web pages),
optional Qwen "thinking" mode, optional offline text-to-speech, and commands
like /new, /model, /save.

Setup (Qwen):
    cp .env.example .env    # then paste your key into JARVIS_API_KEY
    pip install -r requirements.txt
    python jarvis.py

Get a key: https://modelstudio.console.alibabacloud.com/  (API Key page).
A key only works on the endpoint of the region it was created in.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

try:
    from openai import OpenAI  # type: ignore
    from openai import (  # type: ignore
        APIConnectionError,
        AuthenticationError,
        NotFoundError,
        OpenAIError,
        RateLimitError,
    )
except ImportError:  # pragma: no cover - exercised only without the SDK
    OpenAI = None  # type: ignore
    OpenAIError = Exception  # type: ignore
    AuthenticationError = NotFoundError = RateLimitError = APIConnectionError = None  # type: ignore

VERSION = "0.1.0"

# Defaults tuned for the international (Singapore) endpoint, which is the
# right one for users outside mainland China. Model IDs are case-sensitive.
DEFAULT_BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.7-plus"
DEFAULT_HISTORY_LIMIT = 40
MAX_TOOL_ROUNDS = 6          # safety cap: tool calls per user message
FETCH_BYTE_CAP = 200_000     # max bytes downloaded by fetch_url
FETCH_TEXT_CAP = 8_000       # max characters handed back to the model
READ_TEXT_CAP = 8_000        # max characters handed back by read_file
SKILL_BODY_CAP = 20_000      # max characters of one SKILL.md handed back
DEFAULT_SKILLS_DIR = ".claude/skills"  # Agent Skills project location

SYSTEM_PROMPT_TEMPLATE = """You are JARVIS, a concise, dryly witty personal assistant \
running in the user's terminal. Answer directly and keep replies short unless asked \
to elaborate. Use your tools whenever they would give a better answer than guessing \
(current time, files in the workspace, web pages). Never invent file contents or \
 URLs. If a task needs destructive shell commands, describe the command instead of \
running it — you have no shell access.

Environment:
- Today: {today} ({tzname})
- OS: {platform}
- Workspace (the only folder you may read): {workspace}
- Model: {model}
{skills_block}
"""


# --------------------------------------------------------------------------
# Small utilities
# --------------------------------------------------------------------------

class Colors:
    """ANSI colors; degrade to plain text when not a TTY or NO_COLOR is set."""

    def __init__(self, enabled: bool) -> None:
        self.dim = "\033[2m" if enabled else ""
        self.cyan = "\033[36m" if enabled else ""
        self.yellow = "\033[33m" if enabled else ""
        self.red = "\033[31m" if enabled else ""
        self.bold = "\033[1m" if enabled else ""
        self.reset = "\033[0m" if enabled else ""


def load_env_file(path: str = ".env") -> dict[str, str]:
    """Minimal .env loader (no external dependency).

    Keys already present in the environment win; file values are only used
    as fallbacks. Returns the values parsed from the file.
    """
    parsed: dict[str, str] = {}
    env_path = Path(path)
    if not env_path.is_file():
        return parsed
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key:
            parsed[key] = value
            os.environ.setdefault(key, value)
    return parsed


def strip_ansi(text: str) -> str:
    out, skip = [], False
    for ch in text:
        if ch == "\033":
            skip = True
        elif skip and ch == "m":
            skip = False
        elif not skip:
            out.append(ch)
    return "".join(out)


class _HTMLTextExtractor(HTMLParser):
    """Pull readable text out of an HTML page (tiny, stdlib-only)."""

    _SKIP = {"script", "style", "noscript", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data.strip():
            self._chunks.append(data.strip())

    def text(self) -> str:
        return " ".join(self._chunks)


# --------------------------------------------------------------------------
# Skills — Agent Skills (SKILL.md) support, same format Claude Code uses
# --------------------------------------------------------------------------

def parse_skill_md(text: str) -> tuple[dict, str]:
    """Split a SKILL.md into (frontmatter dict, body) — minimal YAML subset:
    ``key: value`` lines between the first two ``---`` markers."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) != 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, parts[2].lstrip("\n")


class SkillBook:
    """Loads SKILL.md files (Agent Skills format) from one or more roots."""

    def __init__(self, roots) -> None:  # noqa: ANN001 - iterable of Path
        self.skills: dict[str, dict] = {}
        self.skipped: list[str] = []
        for root in roots:
            root = Path(root)
            if not root.is_dir():
                continue
            for folder in sorted(root.iterdir()):
                skill_file = folder / "SKILL.md"
                if not folder.is_dir() or not skill_file.is_file():
                    continue
                meta, body = parse_skill_md(
                    skill_file.read_text(encoding="utf-8", errors="replace"))
                name = meta.get("name") or ""
                if not name or name != folder.name:
                    # Spec: frontmatter name must match the folder name.
                    self.skipped.append(folder.name)
                    continue
                self.skills[name] = {
                    "description": meta.get("description", ""),
                    "body": body,
                    "path": str(skill_file),
                }

    def __bool__(self) -> bool:
        return bool(self.skills)

    def get(self, name: str) -> dict | None:
        return self.skills.get(name)

    def items(self):
        return self.skills.items()


# --------------------------------------------------------------------------
# Tools — the model's "hands". Read-only and jailed to the workspace folder.
# --------------------------------------------------------------------------

TOOLS_SPEC = [
    {
        "type": "function",
        "function": {
            "name": "get_datetime",
            "description": "Get the user's current local date, time and timezone.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and folders in a directory inside the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {
                        "type": "string",
                        "description": "Relative path inside the workspace (default '.').",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file inside the workspace (first ~8 KB).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relative to the workspace."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "Download a web page and return its readable text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "http(s) URL to fetch."},
                },
                "required": ["url"],
            },
        },
    },
]

USE_SKILL_SPEC = {
    "type": "function",
    "function": {
        "name": "use_skill",
        "description": "Load the full instructions of a skill (a named playbook, "
                       "e.g. for reviewing code or debugging). Call this before "
                       "doing that kind of task, then follow the instructions.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Skill name, e.g. code-review"},
            },
            "required": ["name"],
        },
    },
}


class Jarvis:
    """One terminal session: streaming chat + tool loop + history."""

    def __init__(
        self,
        client,
        model: str = DEFAULT_MODEL,
        workspace: Path | None = None,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
        thinking: bool = False,
        speak: bool = False,
        colors: Colors | None = None,
        skills: SkillBook | None = None,
    ) -> None:
        self.client = client
        self.model = model
        self.workspace = (workspace or Path.cwd()).resolve()
        self.history_limit = max(4, history_limit)
        self.thinking = thinking
        self.speak = speak
        self.skills = skills
        self.c = colors or Colors(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
        self.history: list[dict] = []
        self.system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            today=_dt.date.today().isoformat(),
            tzname=str(_dt.datetime.now().astimezone().tzinfo),
            platform=sys.platform,
            workspace=str(self.workspace),
            model=self.model,
            skills_block=self._skills_block(),
        )

    def _skills_block(self) -> str:
        """Catalog of available skills (name + description only, per the
        three-level Agent Skills loading system: body loads on demand)."""
        if not self.skills:
            return ""
        lines = ["Skills you may load with the use_skill tool — call it before "
                 "doing that kind of task:"]
        for name, skill in self.skills.items():
            lines.append(f"- {name} — {skill['description'] or '(no description)'}")
        return "\n" + "\n".join(lines)

    # ---------------------------------------------------------------- API

    def messages_for_api(self) -> list[dict]:
        return [{"role": "system", "content": self.system_prompt}] + self._trimmed_history()

    def _trimmed_history(self) -> list[dict]:
        if len(self.history) <= self.history_limit:
            return list(self.history)
        trimmed = self.history[-self.history_limit:]
        # Providers expect the visible history to start with a plain user
        # message — never lead with a tool result or assistant/tool fragments.
        while trimmed and trimmed[0].get("role") != "user":
            trimmed.pop(0)
        return trimmed

    def _request_kwargs(self) -> dict:
        tools = list(TOOLS_SPEC)
        if self.skills:
            tools.append(USE_SKILL_SPEC)
        kwargs: dict = {
            "model": self.model,
            "messages": self.messages_for_api(),
            "tools": tools,
            "stream": True,
        }
        if self.thinking:
            # Qwen3+ models on Model Studio: stream-of-thought on.
            # Other providers typically ignore this.
            kwargs["extra_body"] = {"enable_thinking": True}
        return kwargs

    def _stream_once(self) -> tuple[str, list[dict]]:
        """One streaming round. Returns (text, tool_calls) with tool_calls
        as [{"id", "name", "arguments"}] (empty when it's a plain reply)."""
        stream = self.client.chat.completions.create(**self._request_kwargs())
        parts: list[str] = []
        calls: dict[int, dict] = {}
        first = True
        for chunk in stream:
            choices = getattr(chunk, "choices", None)
            if not choices:
                continue  # e.g. trailing usage-only chunk
            choice = choices[0]
            delta = getattr(choice, "delta", None)
            if delta is not None:
                content = getattr(delta, "content", None)
                if content:
                    if first:
                        print(f"{self.c.cyan}jarvis ▸ {self.c.reset}", end="", flush=True)
                        first = False
                    print(content, end="", flush=True)
                    parts.append(content)
                # reasoning_content (Qwen thinking mode) is intentionally ignored
                for tc in getattr(delta, "tool_calls", None) or []:
                    idx = tc.index if tc.index is not None else 0
                    slot = calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                    if tc.id:
                        slot["id"] = tc.id
                    fn = getattr(tc, "function", None)
                    if fn is not None:
                        if fn.name:
                            slot["name"] += fn.name
                        if fn.arguments:
                            slot["arguments"] += fn.arguments
        if not first:
            print()
        return "".join(parts), [calls[i] for i in sorted(calls)]

    def chat_turn(self, user_text: str) -> str:
        """Handle one user message, running any tool calls the model makes."""
        self.history.append({"role": "user", "content": user_text})
        text = ""
        for _ in range(MAX_TOOL_ROUNDS):
            text, calls = self._stream_once()
            if not calls:
                self.history.append({"role": "assistant", "content": text})
                if self.speak and text:
                    _speak(strip_ansi(text))
                return text
            self.history.append({
                "role": "assistant",
                "content": text or "",
                "tool_calls": [
                    {
                        "id": call["id"] or f"call_{i}",
                        "type": "function",
                        "function": {"name": call["name"], "arguments": call["arguments"] or "{}"},
                    }
                    for i, call in enumerate(calls)
                ],
            })
            for i, call in enumerate(calls):
                result = self.run_tool(call["name"], _safe_json(call["arguments"]))
                label = call["name"] or "?"
                print(f"{self.c.dim}· tool {label} → ok{self.c.reset}", flush=True)
                self.history.append({
                    "role": "tool",
                    "tool_call_id": call["id"] or f"call_{i}",
                    "content": result,
                })
        # Tool-round cap hit: keep whatever the model last said.
        self.history.append({"role": "assistant", "content": text or ""})
        return text

    # -------------------------------------------------------------- tools

    def _jailed_path(self, raw: str) -> Path | None:
        """Resolve raw against the workspace and refuse escapes."""
        if not raw:
            return None
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = self.workspace / p
        p = p.resolve()
        try:
            p.relative_to(self.workspace)
        except ValueError:
            return None
        return p

    def run_tool(self, name: str, args: dict) -> str:
        """Execute one tool; errors go back to the model as text, never crash."""
        try:
            if name == "use_skill":
                wanted = args.get("name") or ""
                skill = self.skills.get(wanted) if self.skills else None
                if not skill:
                    available = ", ".join(self.skills.skills) if self.skills else "none"
                    return f"error: no skill named '{wanted}'. Available: {available}"
                body = skill["body"]
                if len(body) > SKILL_BODY_CAP:
                    body = body[:SKILL_BODY_CAP] + f"\n… [truncated at {SKILL_BODY_CAP} chars]"
                return body
            if name == "get_datetime":
                now = _dt.datetime.now().astimezone()
                return json.dumps({"datetime": now.isoformat(timespec="seconds"),
                                   "timezone": str(now.tzinfo)})
            if name == "list_files":
                target = self._jailed_path(args.get("directory") or ".")
                if target is None:
                    return "error: path escapes the workspace"
                if not target.is_dir():
                    return f"error: not a directory: {args.get('directory')}"
                entries = []
                for child in sorted(target.iterdir()):
                    if child.name.startswith("."):
                        continue
                    rel = child.relative_to(self.workspace).as_posix()
                    if child.is_dir():
                        entries.append(f"{rel}/")
                    else:
                        entries.append(f"{rel} ({child.stat().st_size} bytes)")
                return "\n".join(entries) or "(empty directory)"
            if name == "read_file":
                target = self._jailed_path(args.get("path") or "")
                if target is None:
                    return "error: path escapes the workspace"
                if not target.is_file():
                    return f"error: no such file: {args.get('path')}"
                data = target.read_text(encoding="utf-8", errors="replace")
                if len(data) > READ_TEXT_CAP:
                    data = data[:READ_TEXT_CAP] + f"\n… [truncated at {READ_TEXT_CAP} chars]"
                return data or "(empty file)"
            if name == "fetch_url":
                return self._fetch_url(args.get("url") or "")
            return f"error: unknown tool '{name}'"
        except Exception as exc:  # noqa: BLE001 - feed failures back to the model
            return f"error: {type(exc).__name__}: {exc}"

    @staticmethod
    def _fetch_url(url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return "error: only http(s) URLs are supported"
        req = Request(url, headers={"User-Agent": "jarvis-cli/0.1 (+terminal assistant)"})
        with urlopen(req, timeout=15) as resp:  # noqa: S310 - scheme checked above
            raw = resp.read(FETCH_BYTE_CAP)
        ctype = (resp.headers.get("Content-Type") or "").lower()
        body = raw.decode("utf-8", errors="replace")
        if "html" in ctype or body.lstrip().lower().startswith(("<!doctype", "<html")):
            body = _extract_html(body)
        text = " ".join(body.split())
        if len(text) > FETCH_TEXT_CAP:
            text = text[:FETCH_TEXT_CAP] + f" … [truncated at {FETCH_TEXT_CAP} chars]"
        return text or "(no readable content)"

    # ----------------------------------------------------------- commands

    def new_session(self) -> None:
        self.history.clear()
        print(f"{self.c.dim}— new session —{self.c.reset}")

    def switch_model(self, model: str) -> None:
        self.model = model
        self.system_prompt = self.system_prompt.rsplit("- Model:", 1)[0] + f"- Model: {model}\n"
        print(f"{self.c.dim}— model set to {model} —{self.c.reset}")

    def save_transcript(self) -> str:
        out_dir = self.workspace / "sessions"
        out_dir.mkdir(exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = out_dir / f"session-{stamp}.md"
        lines = [f"# JARVIS session — {stamp} (model: {self.model})", ""]
        for msg in self.history:
            role = msg.get("role", "?")
            body = msg.get("content") or json.dumps(msg.get("tool_calls", ""), indent=2)
            lines += [f"## {role}", "", str(body), ""]
        path.write_text("\n".join(lines), encoding="utf-8")
        return str(path)

    def list_skills(self) -> str:
        if not self.skills:
            return "no skills found (looked in .claude/skills/ and JARVIS_SKILLS_DIR)"
        return "\n".join(f"{n} — {s['description'] or '(no description)'}"
                         for n, s in self.skills.items())


def _extract_html(body: str) -> str:
    extractor = _HTMLTextExtractor()
    try:
        extractor.feed(body)
    except Exception:  # noqa: BLE001 - bad HTML still returns partial text
        pass
    return extractor.text()


def _safe_json(raw: str) -> dict:
    try:
        data = json.loads(raw or "{}")
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


# --------------------------------------------------------------------------
# Optional extras
# --------------------------------------------------------------------------

def _speak(text: str) -> None:
    """Best-effort offline TTS; requires `pip install pyttsx3`."""
    try:
        import pyttsx3  # type: ignore
    except ImportError:
        print("(install pyttsx3 to enable speech)")
        return
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception as exc:  # noqa: BLE001 - TTS must never kill the session
        print(f"(speech unavailable: {exc})")


def build_client(api_key: str, base_url: str):
    if OpenAI is None:
        sys.exit("The openai package is missing. Run: pip install -r requirements.txt")
    return OpenAI(api_key=api_key, base_url=base_url)


def friendly_error(exc: Exception) -> str:
    if AuthenticationError is not None and isinstance(exc, AuthenticationError):
        return ("401 — your key was rejected. Keys are region-scoped: a Singapore "
                "key only works on the Singapore endpoint and vice versa. Check "
                "JARVIS_API_KEY and JARVIS_BASE_URL in .env.")
    if NotFoundError is not None and isinstance(exc, NotFoundError):
        return ("404 — model or path not found. The base URL must end in "
                "/compatible-mode/v1, and model IDs are case-sensitive "
                "(qwen3.7-plus, not Qwen3.7-Plus).")
    if RateLimitError is not None and isinstance(exc, RateLimitError):
        return "429 — rate limit or quota exceeded. Wait a moment and retry."
    if APIConnectionError is not None and isinstance(exc, APIConnectionError):
        return "Network error — check your connection and JARVIS_BASE_URL."
    return f"{type(exc).__name__}: {exc}"


HELP = """commands:
  /new            start a fresh session (clears memory)
  /model <id>     switch model, e.g. /model qwen3.8-flash
  /skills         list available skills
  /save           write the transcript to sessions/
  /help           this help
  /exit           quit (Ctrl-D also works)"""


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="JARVIS — Qwen-powered terminal assistant")
    parser.add_argument("-q", "--question", help="ask one question, print the answer, exit")
    parser.add_argument("-m", "--model", help=f"model id (default {DEFAULT_MODEL})")
    parser.add_argument("--base-url", help="OpenAI-compatible endpoint override")
    parser.add_argument("--workspace", help="folder tools may read (default: current dir)")
    parser.add_argument("--thinking", action="store_true",
                        help="enable Qwen thinking mode (model must support it)")
    parser.add_argument("--speak", action="store_true",
                        help="speak replies aloud (needs: pip install pyttsx3)")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    args = parser.parse_args(argv)

    load_env_file()
    base_url = args.base_url or os.environ.get("JARVIS_BASE_URL", DEFAULT_BASE_URL)
    model = args.model or os.environ.get("JARVIS_MODEL", DEFAULT_MODEL)
    workspace = Path(args.workspace).resolve() if args.workspace else Path.cwd()
    skill_roots = [workspace / DEFAULT_SKILLS_DIR]
    env_skills = os.environ.get("JARVIS_SKILLS_DIR")
    if env_skills:
        skill_roots.append(Path(env_skills).expanduser())
    skills = SkillBook(skill_roots)
    history_limit = int(os.environ.get("JARVIS_HISTORY_LIMIT", DEFAULT_HISTORY_LIMIT))
    local = "localhost" in base_url or "127.0.0.1" in base_url

    api_key = os.environ.get("JARVIS_API_KEY") or os.environ.get("DASHSCOPE_API_KEY")
    if not api_key:
        if local:  # Ollama and friends accept a placeholder key
            api_key = "not-needed"
        else:
            print(
                "No API key found.\n"
                "  1. Create one at https://modelstudio.console.alibabacloud.com/ (API Key page)\n"
                "  2. cp .env.example .env and paste it as JARVIS_API_KEY\n"
                "  3. pip install -r requirements.txt && python jarvis.py\n"
                "  (For local Ollama instead: JARVIS_BASE_URL=http://localhost:11434/v1)"
            )
            return 1

    colors = Colors(sys.stdout.isatty() and not args.no_color and not os.environ.get("NO_COLOR"))
    client = build_client(api_key, base_url)
    jarvis = Jarvis(client=client, model=model, workspace=workspace,
                    history_limit=history_limit, thinking=args.thinking,
                    speak=args.speak, colors=colors, skills=skills)

    banner = f"JARVIS online · model={model} · {base_url}"
    if skills:
        banner += f" · skills: {', '.join(skills.skills)}"
    if args.question:
        try:
            jarvis.chat_turn(args.question)
        except OpenAIError as exc:
            print(f"{colors.red}{friendly_error(exc)}{colors.reset}")
            return 1
        return 0

    print(f"{colors.bold}{banner}{colors.reset}  (type /help)")
    while True:
        try:
            user = input(f"{colors.bold}you    ▸ {colors.reset}").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{colors.dim}JARVIS going offline.{colors.reset}")
            return 0
        if not user:
            continue
        if user.lower() in {"/exit", "/quit", "exit", "quit"}:
            print(f"{colors.dim}JARVIS going offline.{colors.reset}")
            return 0
        if user == "/help":
            print(HELP)
            continue
        if user == "/skills":
            print(f"{colors.dim}{jarvis.list_skills()}{colors.reset}")
            continue
        if user == "/new":
            jarvis.new_session()
            continue
        if user.lower().startswith("/model "):
            jarvis.switch_model(user.split(None, 1)[1].strip())
            continue
        if user == "/save":
            print(f"{colors.dim}saved → {jarvis.save_transcript()}{colors.reset}")
            continue
        if user.startswith("/"):
            print(f"{colors.dim}unknown command — {HELP}{colors.reset}")
            continue
        try:
            jarvis.chat_turn(user)
            print()
        except KeyboardInterrupt:
            print(f"\n{colors.dim}· interrupted{colors.reset}")
        except OpenAIError as exc:
            print(f"\n{colors.red}{friendly_error(exc)}{colors.reset}")


if __name__ == "__main__":
    sys.exit(main())
