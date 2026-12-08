#!/usr/bin/env python3
"""Offline tests for jarvis.py — no API key or network needed.

Run:  python -m unittest test_jarvis.py -v   (or just: python test_jarvis.py)
"""

from __future__ import annotations

import datetime as _dt
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import jarvis


# --------------------------------------------------------------------------
# Fake OpenAI-compatible client
# --------------------------------------------------------------------------

def text_stream(text: str, finish: str = "stop"):
    """A one-delta stream that yields plain content."""
    chunk = SimpleNamespace(
        choices=[SimpleNamespace(
            delta=SimpleNamespace(content=text, tool_calls=None),
            finish_reason=finish,
        )]
    )
    return iter([chunk])


def tool_call_stream(call_id: str, name: str, args_json: str):
    """A stream that yields a tool-call delta, then a finish chunk."""
    tc = SimpleNamespace(
        index=0, id=call_id,
        function=SimpleNamespace(name=name, arguments=args_json),
    )
    chunks = [
        SimpleNamespace(choices=[SimpleNamespace(
            delta=SimpleNamespace(content=None, tool_calls=[tc]),
            finish_reason=None,
        )]),
        SimpleNamespace(choices=[SimpleNamespace(
            delta=SimpleNamespace(content=None, tool_calls=None),
            finish_reason="tool_calls",
        )]),
    ]
    return iter(chunks)


class FakeCompletions:
    """Hands back scripted streams and records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


class FakeClient:
    def __init__(self, responses):
        self.completions = FakeCompletions(responses)
        self.chat = SimpleNamespace(completions=self.completions)


def make_jarvis(client, **kw) -> jarvis.Jarvis:
    return jarvis.Jarvis(client=client, colors=jarvis.Colors(False), **kw)


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

class ToolLoopTest(unittest.TestCase):
    def test_plain_reply_is_appended_to_history(self):
        client = FakeClient([text_stream("At your service.")])
        j = make_jarvis(client)
        reply = j.chat_turn("status report")
        self.assertEqual(reply, "At your service.")
        roles = [m["role"] for m in j.history]
        self.assertEqual(roles, ["user", "assistant"])
        self.assertEqual(client.completions.calls[0]["model"], j.model)
        self.assertTrue(client.completions.calls[0]["stream"])

    def test_tool_call_round_trip(self):
        client = FakeClient([
            tool_call_stream("call_1", "get_datetime", "{}"),
            text_stream("It is currently that time of day, sir."),
        ])
        j = make_jarvis(client)
        reply = j.chat_turn("what time is it?")
        self.assertIn("time of day", reply)
        roles = [m["role"] for m in j.history]
        self.assertEqual(roles, ["user", "assistant", "tool", "assistant"])
        tool_msg = j.history[2]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertIn("datetime", tool_msg["content"])

    def test_unknown_tool_returns_error_string(self):
        result = make_jarvis(FakeClient([])).run_tool("launch_missiles", {})
        self.assertIn("unknown tool", result)

    def test_tool_round_cap_is_respected(self):
        endless = [tool_call_stream(f"c{i}", "get_datetime", "{}") for i in range(20)]
        client = FakeClient(endless)
        j = make_jarvis(client)
        j.chat_turn("loop forever")
        self.assertLessEqual(len(client.completions.calls), jarvis.MAX_TOOL_ROUNDS + 2)


class ToolBehaviourTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name).resolve()
        (self.ws / "notes").mkdir()
        (self.ws / "notes" / "todo.txt").write_text("build the suit")
        self.j = make_jarvis(FakeClient([]), workspace=self.ws)

    def tearDown(self):
        self._tmp.cleanup()

    def test_read_file_in_workspace(self):
        out = self.j.run_tool("read_file", {"path": "notes/todo.txt"})
        self.assertEqual(out, "build the suit")

    def test_read_file_blocks_escape(self):
        for sneaky in ("../outside.txt", "/etc/passwd", "notes/../../.."):
            out = self.j.run_tool("read_file", {"path": sneaky})
            self.assertIn("error", out)

    def test_list_files(self):
        out = self.j.run_tool("list_files", {"directory": "notes"})
        self.assertIn("todo.txt", out)

    def test_list_files_missing_dir(self):
        self.assertIn("error", self.j.run_tool("list_files", {"directory": "nope"}))

    def test_get_datetime_shape(self):
        out = json.loads(self.j.run_tool("get_datetime", {}))
        self.assertIn("datetime", out)
        parsed = _dt.datetime.fromisoformat(out["datetime"])
        self.assertEqual(parsed.year, _dt.datetime.now().astimezone().year)

    def test_fetch_url_rejects_non_http(self):
        self.assertIn("error", self.j.run_tool("fetch_url", {"url": "file:///etc/passwd"}))
        self.assertIn("error", self.j.run_tool("fetch_url", {"url": "not a url"}))


class HistoryAndConfigTest(unittest.TestCase):
    def test_history_trimming_never_orphans_tool_messages(self):
        client = FakeClient([])
        j = make_jarvis(client, history_limit=8)
        for i in range(8):
            j.history.append({"role": "user", "content": f"q{i}"})
            j.history.append({"role": "assistant", "content": f"a{i}"})
        j.history.append({"role": "user", "content": "latest"})
        j.history.append({"role": "assistant", "content": "", "tool_calls": []})
        j.history.append({"role": "tool", "tool_call_id": "x", "content": "res"})
        msgs = j.messages_for_api()
        body = msgs[1:]
        self.assertLessEqual(len(body), 8)
        self.assertEqual(body[0]["role"], "user")  # tool result not orphaned

    def test_env_loader_does_not_override_real_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('JARVIS_TEST_A=from_file\nJARVIS_TEST_B="quoted"\n# comment\n\n')
            with mock.patch.dict("os.environ", {"JARVIS_TEST_A": "from_env"}, clear=False):
                parsed = jarvis.load_env_file(str(env_file))
            self.assertEqual(parsed["JARVIS_TEST_A"], "from_file")
            self.assertEqual(parsed["JARVIS_TEST_B"], "quoted")

    def test_system_prompt_contains_workspace(self):
        j = make_jarvis(FakeClient([]))
        self.assertIn(str(j.workspace), j.system_prompt)
        self.assertIn(j.model, j.system_prompt)

    def test_thinking_flag_sets_extra_body(self):
        j = make_jarvis(FakeClient([]), thinking=True)
        kwargs = j._request_kwargs()
        self.assertEqual(kwargs["extra_body"], {"enable_thinking": True})

    def test_switch_model_updates_prompt(self):
        j = make_jarvis(FakeClient([]))
        j.switch_model("qwen3.8-flash")
        self.assertEqual(j.model, "qwen3.8-flash")
        self.assertIn("qwen3.8-flash", j.system_prompt)

    def test_save_transcript_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = make_jarvis(FakeClient([]), workspace=Path(tmp))
            j.history.append({"role": "user", "content": "hello"})
            j.history.append({"role": "assistant", "content": "world"})
            path = Path(j.save_transcript())
            text = path.read_text()
            self.assertIn("hello", text)
            self.assertIn("world", text)


class SkillsTest(unittest.TestCase):
    """SkillBook loading + the use_skill tool."""

    def _make_skills(self, ws: Path) -> None:
        good = ws / ".claude" / "skills" / "code-review"
        good.mkdir(parents=True)
        (good / "SKILL.md").write_text(
            "---\nname: code-review\ndescription: Reviews code changes.\n---\n"
            "\n# Code Review\n\nBe rigorous.\n")
        bad = ws / ".claude" / "skills" / "mismatch"
        bad.mkdir()
        (bad / "SKILL.md").write_text(
            "---\nname: other-name\ndescription: folder/name disagree\n---\nbody\n")

    def _book(self, ws: Path) -> jarvis.SkillBook:
        return jarvis.SkillBook([ws / ".claude" / "skills"])

    def test_skillbook_loads_matching_folder_only(self):
        with tempfile.TemporaryDirectory() as t:
            ws = Path(t)
            self._make_skills(ws)
            book = self._book(ws)
            self.assertIn("code-review", book.skills)
            self.assertNotIn("mismatch", book.skills)
            self.assertIn("Reviews code changes",
                          book.skills["code-review"]["description"])
            self.assertIn("Be rigorous", book.skills["code-review"]["body"])

    def test_parse_skill_md_without_frontmatter(self):
        meta, body = jarvis.parse_skill_md("Just body text")
        self.assertEqual(meta, {})
        self.assertEqual(body, "Just body text")

    def test_use_skill_tool_returns_body(self):
        with tempfile.TemporaryDirectory() as t:
            ws = Path(t)
            self._make_skills(ws)
            j = make_jarvis(FakeClient([]), workspace=ws, skills=self._book(ws))
            self.assertIn("# Code Review", j.run_tool("use_skill", {"name": "code-review"}))
            self.assertIn("error", j.run_tool("use_skill", {"name": "nope"}))

    def test_use_skill_errors_without_skills_loaded(self):
        j = make_jarvis(FakeClient([]))
        self.assertIn("error", j.run_tool("use_skill", {"name": "code-review"}))

    def test_system_prompt_lists_skills_only_when_present(self):
        with tempfile.TemporaryDirectory() as t:
            ws = Path(t)
            self._make_skills(ws)
            j = make_jarvis(FakeClient([]), skills=self._book(ws))
            self.assertIn("code-review", j.system_prompt)
            self.assertIn("use_skill", j.system_prompt)
        self.assertNotIn("use_skill", make_jarvis(FakeClient([])).system_prompt)

    def test_use_skill_tool_offered_only_when_skills_exist(self):
        with tempfile.TemporaryDirectory() as t:
            ws = Path(t)
            self._make_skills(ws)
            j = make_jarvis(FakeClient([]), skills=self._book(ws))
            names = [t["function"]["name"] for t in j._request_kwargs()["tools"]]
            self.assertIn("use_skill", names)
        names = [t["function"]["name"] for t in make_jarvis(FakeClient([]))._request_kwargs()["tools"]]
        self.assertNotIn("use_skill", names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
