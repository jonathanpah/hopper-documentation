"""Unit tests for the Claude Code adapter. They use the Claude Code copy case and the writer output templates in
`dev/acceptance/cases/`. Standard library only, Python 3.9."""

import json
import re
import unittest

from load import CASES, CLAUDE, LANGUAGE, N

CLAUDE_CASE = CASES / "copy" / "claude-code"
CONVERSATION = "3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05"


class Context:
    author = "Claude"
    history = str(CLAUDE_CASE / "history.jsonl")


def records(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


class Volume(unittest.TestCase):
    def test_volume_example_computed_by_hand(self):
        """Volume rule: the Claude Code copy case has 600 characters and 1 image, 5,273 tokens with the 2.2 divisor."""
        reading = CLAUDE.read({"history": str(CLAUDE_CASE / "history.jsonl")}, 0, {})
        self.assertEqual((reading["characters"], reading["images"]), (600, 1))
        c = N.Tally()
        c.characters, c.images = reading["characters"], reading["images"]
        self.assertEqual(c.tokens(2.2), 5273)
        self.assertEqual(reading["requests"], [])

    def test_captured_volume_case(self):
        """Volume rule and R17: the Claude Code volume case has the volume in its `case.json` and the request in message
        5."""
        case = json.loads((CASES / "copy" / "claude-code-volume" / "case.json").read_text(encoding="utf-8"))
        reading = CLAUDE.read({"history": str(CASES / "copy" / "claude-code-volume" / "history.jsonl")}, 0, {})
        self.assertEqual(
            (reading["characters"], reading["images"]), (case["volume"]["characters"], case["volume"]["images"])
        )
        self.assertEqual(reading["requests"], [""])

    def test_changed_format(self):
        """R27: a record without `type` at the start of the read is an unrecognized format."""
        path = N.data() / "alterado.jsonl"
        path.write_text(json.dumps({"x_type": "user"}) + "\n", encoding="utf-8")
        with self.assertRaises(N.UnrecognizedFormat):
            CLAUDE.read({"history": str(path)}, 0, {})
        with self.assertRaises(N.HistoryNotFound):
            CLAUDE.read({"history": str(path) + ".missing"}, 0, {})


class Copy(unittest.TestCase):
    def test_document_2_body_of_b1_case(self):
        """R21 to R25: the messages of the Claude Code copy case make up the expected body of document 2, with the time
        in UTC."""
        messages = CLAUDE.copy_messages_list(CLAUDE.copy_records(Context()), Context())
        text = ""
        for n, m in enumerate(messages, 1):
            text = N.append_block(text, N.message_block(n, "3f9c2a71", m))
        expected = (CLAUDE_CASE / ("expected-%s.md" % LANGUAGE)).read_text(encoding="utf-8")
        if N.local_time("2026-03-14T15:00:00Z").utcoffset().total_seconds() == 0:
            self.assertEqual(text.strip(), expected.strip())
        else:
            normal = re.compile(r"^(## M\d+-\w+) · [^·]+ · ", re.M)
            self.assertEqual(normal.sub(r"\1 · ", text.strip()), normal.sub(r"\1 · ", expected.strip()))

    def test_repeated_record_enters_once(self):
        """R26: the same uuid written twice is included once."""
        path = N.data() / "repetido.jsonl"
        line = {
            "type": "user",
            "uuid": "u1",
            "timestamp": "2026-03-14T15:00:00Z",
            "message": {"role": "user", "content": "Decisão anterior."},
        }
        path.write_text("\n".join(json.dumps(r) for r in (line, line)) + "\n", encoding="utf-8")

        class Ctx(Context):
            history = str(path)

        messages = CLAUDE.copy_messages_list(CLAUDE.copy_records(Ctx()), Ctx())
        self.assertEqual(len(messages), 1)

    def test_search_tool_target(self):
        """R22: Glob and Grep carry the target in `path`, and some tools in `Path`."""
        self.assertEqual(N.tool_target({"path": "/p/src"}), "/p/src")
        self.assertEqual(N.tool_target({"Path": "/p/doc"}), "/p/doc")
        self.assertEqual(N.tool_target({"file_path": "/p/a.py", "path": "/p"}), "/p/a.py")

    def test_refused_request_does_not_count(self):
        """R17: a call the user refused does not count as a request."""
        path = N.data() / "recusado.jsonl"
        command = 'python3 "/x/scripts/hopper_documentation.py" request'
        lines = [
            {
                "type": "assistant",
                "uuid": "a",
                "message": {
                    "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": command}}]
                },
            },
            {
                "type": "user",
                "uuid": "r",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "t1",
                            "is_error": True,
                            "content": "The user doesn't want to proceed with this tool use.",
                        }
                    ]
                },
            },
        ]
        path.write_text("\n".join(json.dumps(r) for r in lines) + "\n", encoding="utf-8")
        self.assertEqual(CLAUDE.read({"history": str(path)}, 0, {})["requests"], [])


class Writer(unittest.TestCase):
    def envelope(self, name, **fields):
        text = (CASES / "writer" / "envelopes" / name).read_text(encoding="utf-8")
        value = json.loads(text)
        output = json.dumps(value["stdout_text"], ensure_ascii=False)
        for key, new_one in fields.items():
            output = output.replace(json.dumps(key), json.dumps(new_one))
        return value.get("exit_code", 0), output

    def test_valid_output(self):
        """R32: the object comes from `structured_output` and the tokens per model from `modelUsage`."""
        obj = {"nothing_relevant": True}
        code, output = self.envelope("anthropic.json", **{"{{OBJECT}}": obj, "{{TOKENS}}": 100})
        output = output.replace("{{MODEL}}", N.WRITERS["claude"]["model"])
        response, models, attempts = CLAUDE.parse_output(code, output, "", "", N.WRITERS["claude"]["model"])
        self.assertEqual(response, obj)
        self.assertEqual(models, {N.WRITERS["claude"]["model"]: 100})
        # Model reported in `modelUsage` without `outputTokens`: tokens are `None`, not the "model not reported" text.
        envelope = json.loads(output)
        envelope["modelUsage"] = {N.WRITERS["claude"]["model"]: {"inputTokens": 3}}
        self.assertEqual(
            CLAUDE.parse_output(code, json.dumps(envelope), "", "", N.WRITERS["claude"]["model"])[1],
            {N.WRITERS["claude"]["model"]: None},
        )

    def test_u2028_in_text_does_not_split_output(self):
        """R30: a raw U+2028 inside a JSON string does not split the output, even with another line before it, and the
        valid answer counts."""
        obj = {"nothing_relevant": True, "t": "x\u2028y"}
        code, output = self.envelope("anthropic.json", **{"{{OBJECT}}": obj, "{{TOKENS}}": 100})
        output = "warning\n" + output.replace("{{MODEL}}", N.WRITERS["claude"]["model"]).replace("\\u2028", "\u2028")
        self.assertIn("\u2028", output)
        self.assertEqual(CLAUDE.parse_output(code, output, "", "", N.WRITERS["claude"]["model"])[0], obj)

    def test_login_error(self):
        """R44: without a login, the failure carries the tool's error text."""
        code, output = self.envelope("anthropic-login-error.json")
        with self.assertRaises(N.Failure) as error:
            CLAUDE.parse_output(code, output, "", "", N.WRITERS["claude"]["model"])
        self.assertIn("Not logged in · Please run /login", str(error.exception))

    def test_environment_and_command(self):
        """Writer environment: only the CLAUDE login and configuration folder variables reach the writer."""
        inherited = {name: "x" for name in CLAUDE.KEPT_VARIABLES}
        inherited.update({"CLAUDECODE": "1", "CLAUDE_PROJECT_DIR": "c", "ANTHROPIC_MODEL": "m", "HOME": "/c"})
        environment = CLAUDE.writer_environment(inherited)
        self.assertEqual(sorted(CLAUDE.KEPT_VARIABLES), ["CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR"])
        self.assertEqual(
            sorted(environment), sorted(list(CLAUDE.KEPT_VARIABLES) + ["HOME"] + list(CLAUDE.ENABLED_VARIABLES))
        )
        argv = CLAUDE.writer_command("/bin/claude", "m", "high", "instruction", {"type": "object"}, "/tmp/x", "/tmp/y")
        self.assertEqual(argv[1], "-p")
        self.assertEqual(argv[argv.index("--tools") + 1], "")


if __name__ == "__main__":
    unittest.main()
