"""Unit tests for the Codex adapter. They check the request in the Codex call shapes captured from the real tool,
the choice of reader, the app-server errors and the writer output. Standard library only, Python 3.9."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from load import CASES, N

CODEX = N.load_adapter("codex")
PROGRAM = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"


def requests(*items):
    output, refused_ones = [], set()
    for item in items:
        CODEX.item_requests(item, output, refused_ones)
    return [code for call, code in output if call is None or call not in refused_ones]


def exec_js(code, call="c1"):
    return {"type": "custom_tool_call", "name": "exec", "call_id": call, "input": code}


class Request(unittest.TestCase):
    def test_exec_with_escaped_quotes_template_literal_and_js(self):
        """R17 and C09: the request in the JavaScript code of `exec` counts with escaped double quotes, as the real
        Codex writes it, and with a template literal; the `js` tool also counts by its code."""
        escaped_value = exec_js('text(await tools.exec_command({cmd:"python3 \\"%s\\" request"}))\n' % PROGRAM)
        template = exec_js(
            'text(await tools.exec_command({cmd:`python3 "%s" request --conversation abc12345`}))\n' % PROGRAM, "c2"
        )
        js = {
            "type": "function_call",
            "name": "js",
            "call_id": "c3",
            "arguments": json.dumps({"code": 'await tools.exec_command({cmd:"python3 \\"%s\\" request"})' % PROGRAM}),
        }
        command = {
            "type": "function_call",
            "name": "exec_command",
            "call_id": "c4",
            "arguments": json.dumps({"cmd": "python3 %s request" % PROGRAM}),
        }
        self.assertEqual(requests(escaped_value), [""])
        self.assertEqual(requests(template), ["abc12345"])
        self.assertEqual(requests(js), [""])
        self.assertEqual(requests(command), [""])

    def test_non_command_call_does_not_count(self):
        """R17: only a shell tool call counts; a patch to SKILL.md that contains the command is not a request."""
        patch = {
            "type": "custom_tool_call",
            "name": "apply_patch",
            "call_id": "c1",
            "input": '*** Update File: SKILL.md\n+python3 "%s" request\n' % PROGRAM,
        }
        plan = {
            "type": "function_call",
            "name": "update_plan",
            "call_id": "c2",
            "arguments": json.dumps({"explanation": 'python3 "%s" request' % PROGRAM}),
        }
        self.assertEqual(requests(patch, plan), [])

    def test_request_refused_in_exec_does_not_count(self):
        """C09: the result of the same call with a refusal removes the request."""
        call = exec_js('text(await tools.exec_command({cmd:"python3 \\"%s\\" request"}))' % PROGRAM)
        refusal = {"type": "custom_tool_call_output", "call_id": "c1", "output": "exec aborted by user"}
        self.assertEqual(requests(call, refusal), [])

    def test_code_outside_class_goes_to_search(self):
        """R17: the --conversation value goes whole to the search, and only the end of the JavaScript code is left out.
        The command is read the way the shell reads it: an unquoted `<code>` is a redirection without a target, which
        the shell refuses without running anything, and in quotes it is the value. The legacy `pedido --conversa`
        spelling still counts."""
        for code in ("ççç12345", "'<code>'", "$CONVERSATION", "abc123%"):
            self.assertEqual(
                N.request_code('python3 "%s" request --conversation %s' % (PROGRAM, code)), code.strip("'")
            )
        self.assertIsNone(N.request_code('python3 "%s" request --conversation <code>' % PROGRAM))
        self.assertEqual(N.request_code('{cmd:`python3 "%s" pedido --conversa abc12345`})' % PROGRAM), "abc12345")


class Reading(unittest.TestCase):
    def test_non_plain_jsonl_file_goes_to_app_server(self):
        """C13: gzip, zstd and text that is not JSONL are read through the app-server; the real rollout stays in JSONL."""
        used_ones = []
        original = CODEX.read_via_app_server
        CODEX.read_via_app_server = lambda ident, position, state: used_ones.append(ident["history"]) or {}
        self.addCleanup(setattr, CODEX, "read_via_app_server", original)
        with tempfile.TemporaryDirectory() as folder:
            cases = {
                "gzip": gzip.compress(b'{"type": "session_meta"}\n'),
                "zstd": CODEX.ZSTD + b"\x00" * 8,
                "text": b"line that is not json\nanother\n",
            }
            for name, data in cases.items():
                path = Path(folder) / name
                path.write_bytes(data)
                CODEX.read({"history": str(path)}, 0, {})
            self.assertEqual([Path(c).name for c in used_ones], ["gzip", "zstd", "text"])
            reading = CODEX.read({"history": str(CASES / "copy" / "codex-volume" / "rollout.jsonl")}, 0, {})
            self.assertEqual(len(used_ones), 3)
            self.assertGreater(reading["characters"], 0)
            self.assertEqual(reading["extra"]["codex_reading"], "jsonl")

    def test_new_part_without_json_lines_is_unrecognized(self):
        """C13: after a valid 1st record, a new part with only non-JSON lines stops with an unrecognized format, in
        Codex and in Claude Code, instead of adding a volume of 0."""
        claude = N.load_adapter("claude-code")
        with tempfile.TemporaryDirectory() as folder:
            for adapter, valid in (
                (CODEX, '{"type": "session_meta", "payload": {}}\n'),
                (claude, '{"type": "user", "uuid": "u1"}\n'),
            ):
                path = Path(folder) / "history.jsonl"
                path.write_text(valid + "new format 1\nnew format 2\n", encoding="utf-8")
                with self.assertRaises(N.UnrecognizedFormat):
                    adapter.read({"history": str(path)}, len(valid.encode("utf-8")), {})
                self.assertEqual(adapter.read({"history": str(path)}, 0, {})["lines"], 3)


class FakeAppServer:
    """App-server that answers `thread/read` and refuses the next method, like a Codex without the 0.166 methods."""

    def __init__(self, *_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def call_method(self, method, params):
        if method == "thread/read":
            return {"thread": {"id": params["threadId"], "historyMode": "paginated"}}
        raise CODEX.RpcError(-32601, "method not found", method)

    def pages(self, method, params):
        self.call_method(method, params)
        yield []


class AppServerErrors(unittest.TestCase):
    def setUp(self):
        originals = (CODEX.AppServer, CODEX.codex_executable)
        CODEX.AppServer = FakeAppServer
        CODEX.codex_executable = lambda config=None: "/bin/true"
        self.addCleanup(setattr, CODEX, "AppServer", originals[0])
        self.addCleanup(setattr, CODEX, "codex_executable", originals[1])

    def test_copy_and_marketplace_errors_fail_with_reason(self):
        """R38 and R44: an app-server error outside `thread/read` becomes a run failure with the tool's reason, not an
        unhandled error; during a check, it becomes an unrecognized format."""

        class Ctx:
            config, conversation, code = {}, "019b1c2d-3e4f-7a5b-8c6d-7e8f9a0b1c2d", "9a0b1c2d"
            doc_folder = "/path/that/does/not/exist"

        with self.assertRaises(N.Failure) as failure:
            CODEX.copy_records(Ctx())
        self.assertEqual(
            str(failure.exception),
            N.T["reason_app_server"].format(method="thread/turns/list", message="method not found"),
        )
        with self.assertRaises(N.Failure) as failure:
            CODEX.marketplace("/bin/true", "/tmp", "/tmp", [])
        self.assertTrue(str(failure.exception).startswith(N.T["reason_catalog"] + ": "), str(failure.exception))
        with self.assertRaises(N.UnrecognizedFormat):
            CODEX.read_via_app_server({"conversation": Ctx.conversation}, 0, {})


class Writer(unittest.TestCase):
    def test_tool_attempts_from_events(self):
        """Attempts are the tool items in the `--json` events, once per id; without the end of the turn in the events,
        the field is empty."""
        events = [
            {"type": "thread.started"},
            {"type": "turn.started"},
            {"type": "item.started", "item": {"id": "item_0", "type": "command_execution"}},
            {"type": "item.completed", "item": {"id": "item_0", "type": "command_execution"}},
            {"type": "item.completed", "item": {"id": "item_1", "type": "web_search", "query": "a\u2028b"}},
            {"type": "item.completed", "item": {"id": "item_2", "type": "agent_message", "text": "{}"}},
            {"type": "turn.completed", "usage": {}},
        ]
        with tempfile.TemporaryDirectory() as files:
            (Path(files) / "resposta.json").write_text(json.dumps({"nothing_relevant": True}), encoding="utf-8")
            # A raw U+2028 inside a JSON string does not split the event.
            output = "\n".join(json.dumps(e, ensure_ascii=False) for e in events)
            self.assertIn("\u2028", output)
            response, models, attempts = CODEX.parse_output(0, output, "", files, "gpt-6-luna")
            self.assertEqual(
                (response, models, attempts), ({"nothing_relevant": True}, {"gpt-6-luna": N.T["not_reported"]}, 2)
            )
            endless = "\n".join(json.dumps(e) for e in events[:-1])
            self.assertEqual(CODEX.parse_output(0, endless, "", files, "gpt-6-luna")[2], "")


if __name__ == "__main__":
    unittest.main()
