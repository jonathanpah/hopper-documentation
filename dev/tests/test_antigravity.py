"""Unit tests for the Antigravity adapter. They check the reader beyond the Antigravity copy case (volume from
several starting points, format, a refused request or one outside a shell call, a repeated step, an image read by a
tool) and the `agy` writer (command, rules, stream-json input and output). Standard library only, Python 3.9."""

import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from load import CASES, N, ROOT

AGY = N.load_adapter("antigravity")
CASE = CASES / "copy" / "antigravity"
REQUEST = 'python3 "/x/skills/hopper-documentation/scripts/hopper_documentation.py" request'


def phrase_with_synthetic_value():
    """The user's sentence with the synthetic value of the Antigravity copy case (step 18), read from the case: R55 only
    accepts that value in `dev/acceptance/cases/**` and `dev/acceptance/scenario.json`."""
    for line in (CASE / "history.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("step_index") == 18:
            return re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", record["content"], re.S).group(1)
    raise AssertionError("step 18 missing from the Antigravity copy case")


def reference_volume():
    specification = importlib.util.spec_from_file_location(
        "acceptance_volume", str(ROOT / "dev" / "acceptance" / "volume.py")
    )
    value = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(value)
    return value


def user(step, text, **extra):
    return dict(
        {
            "step_index": step,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "status": "DONE",
            "created_at": "2026-12-08T23:5%dZ" % (step % 10),
            "content": "<USER_REQUEST>\n%s\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nhora\n</ADDITIONAL_METADATA>"
            % text,
        },
        **extra,
    )


def response(step, content=None, calls=None, **extra):
    line = {
        "step_index": step,
        "source": "MODEL",
        "type": "PLANNER_RESPONSE",
        "status": "DONE",
        "created_at": "2026-12-08T23:5%dZ" % (step % 10),
        "thinking": "pensando",
    }
    if content is not None:
        line["content"] = content
    if calls is not None:
        line["tool_calls"] = calls
    return dict(line, **extra)


def result(step, content, **extra):
    return dict(
        {
            "step_index": step,
            "source": "MODEL",
            "type": "GENERIC",
            "status": "DONE",
            "created_at": "2026-12-08T23:5%dZ" % (step % 10),
            "content": content,
        },
        **extra,
    )


def command(text):
    return {"name": "run_command", "args": {"CommandLine": text, "WaitMsBeforeAsync": 5000}}


class Ctx:
    def __init__(self, history):
        self.surface, self.history, self.state, self.author = "antigravity", str(history), {}, "Gemini"
        self.observations = []


class Reader(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="agy-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)
        self.path = self.folder / "transcript_full.jsonl"

    def write(self, *lines, mode="w"):
        with open(self.path, mode, encoding="utf-8") as file:
            for line in lines:
                file.write((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n")

    def read(self, position=0):
        return AGY.read({"history": str(self.path)}, position, {})

    def test_case_volume_at_several_points(self):
        """Volume rule: the volume matches dev/acceptance/volume.py on the Antigravity copy case, from the start and
        from each line."""
        case = json.loads((CASE / "case.json").read_text(encoding="utf-8"))
        history = CASE / case["history"]
        reading = AGY.read({"history": str(history)}, 0, {})
        self.assertEqual(
            (reading["characters"], reading["images"]), (case["volume"]["characters"], case["volume"]["images"])
        )
        reference = reference_volume()
        data = history.read_bytes()
        position = 0
        while position < len(data):
            expected = reference.count_volume(str(history), "antigravity", position)
            reading = AGY.read({"history": str(history)}, position, {})
            self.assertEqual(
                (reading["characters"], reading["images"]), (expected["characters"], expected["images"]), position
            )
            position = data.index(b"\n", position) + 1

    def test_format_and_missing_history(self):
        """C13 and R14: a missing history, a 1st record without `type`, a new part without any JSON line, and a new part
        with only unknown types stop without moving the position. A record without `step_index` at the start of the
        new part is read, and the position moves."""
        with self.assertRaises(N.HistoryNotFound):
            self.read()
        for lines in (
            [{"step_index": 0, "content": "x"}],
            [{"step_index": 0, "type": 3, "content": "x"}],
            [{"step_index": 0, "content": "x"}, user(1, "oi")],
            ["text"],
            [
                {"step_index": 0, "type": "USER_MESSAGE_V2", "content": "x"},
                {"step_index": 1, "type": "MODEL_TURN", "text": "y"},
            ],
        ):
            with self.subTest(lines=lines):
                self.write(*lines)
                with self.assertRaises(N.UnrecognizedFormat):
                    self.read()
        self.write(user(0, "oi"), response(1, "olá"))
        end = self.read()["position"]
        self.write({"step_index": 2, "type": "CHECKPOINT", "content": "x"}, user(3, "mais"), mode="a")
        self.assertEqual(self.read(end)["lines"], 2)
        end = self.read(end)["position"]
        self.write(
            {"type": "CHECKPOINT"},
            {"type": "USER_INPUT", "content": "<USER_REQUEST>\nsem passo\n</USER_REQUEST>"},
            mode="a",
        )
        reading = self.read(end)
        self.assertEqual(
            (reading["lines"], reading["characters"]), (2, len("<USER_REQUEST>\nsem passo\n</USER_REQUEST>"))
        )
        self.assertEqual(reading["position"], self.path.stat().st_size)

    def test_field_in_unknown_shape_counts_as_text(self):
        """R09 edge case: a `content` that is not text counts by its texts, never as an image."""
        self.write(response(1, [{"type": "file", "data": "a" * 30}], [{"name": "x", "args": {}}]))
        reading = self.read()
        self.assertEqual((reading["characters"], reading["images"]), (30 + len("pensando") + 1 + 2, 0))

    def test_request_quoted_unquoted_refused_and_outside_command(self):
        """C09 and R17: the request counts in a shell call, with or without quotes and with --conversation; it does not
        count when the result carries the user's refusal, or in a call that is not a shell call."""
        self.write(
            user(0, "run"),
            response(1, None, [command(REQUEST)]),
            result(2, "request recorded"),
            response(3, None, [command(REQUEST.replace('"', "") + " --conversation 1a2b3c4d")]),
            result(4, "ok"),
            response(5, None, [command(REQUEST)]),
            result(6, "Command was rejected by the user."),
            response(7, None, [{"name": "write_to_file", "args": {"Content": REQUEST, "TargetFile": "/x/a"}}]),
            result(8, "ok"),
            response(9, "pronto"),
        )
        self.assertEqual(self.read()["requests"], ["", "1a2b3c4d"])

    def test_refusal_applies_only_to_its_call(self):
        """C09 and R17 edge case: with several calls on the same line, the k-th result belongs to the k-th call; a
        refusal in another call's result does not cancel the request."""
        read_one = {"name": "read_file", "args": {"Path": "/x/notas.md"}}
        self.write(
            user(0, "run"),
            response(1, None, [read_one, command(REQUEST)]),
            result(2, "As notas dizem: the job was cancelled by the user ontem."),
            result(3, "ok"),
            response(4, None, [read_one, command(REQUEST + " --conversation 1a2b3c4d")]),
            result(5, "ok"),
            result(6, "Command was rejected by the user."),
            response(7, "pronto"),
        )
        self.assertEqual(self.read()["requests"], [""])

    def test_copy_markers_images_repeated_step_and_results(self):
        """Antigravity copy rules and R26: the markers are removed; each user `media` item becomes the fixed image text;
        an image read by a tool (`media` in GENERIC) and the reasoning are left out; results do not interrupt the
        model's message; the text comes before the tool lines; a USER_INPUT that is empty without the markers does
        not split the model's message; a repeated step counts once; the time is `created_at`."""
        phrase = phrase_with_synthetic_value()
        self.write(
            user(0, "veja", media=[{"mime_type": "image/png", "uri": "/x/a.png"}] * 2),
            response(1, "Vou ler.", [{"name": "read_file", "args": {"Path": "/x/a.png"}}]),
            result(2, "lido", media=[{"mime_type": "image/png", "uri": "/x/a.png"}]),
            response(3, None, [command("ls")]),
            result(4, "a.png"),
            {
                "step_index": 8,
                "type": "USER_INPUT",
                "created_at": "2026-12-08T23:58Z",
                "content": "<ADDITIONAL_METADATA>\nhora\n</ADDITIONAL_METADATA>",
            },
            response(5, "Pronto."),
            response(5, "Done again."),
            {"step_index": 6, "type": "CHECKPOINT", "created_at": "2026-12-08T23:56Z"},
            user(7, phrase),
        )
        records = AGY.copy_records(Ctx(self.path))
        messages = AGY.copy_messages_list(records, Ctx(self.path))
        summary = [(m["author"], m["text"], m["first"], m["last"], m["time"]) for m in messages]
        image, tool = N.T["image"], N.T["tool"]
        self.assertEqual(
            summary,
            [
                (N.T["authors"]["user"], "veja\n\n%s\n\n%s" % (image, image), "0", "0", "2026-12-08T23:50Z"),
                (
                    "Gemini",
                    "Vou ler.\n\n%sread_file · /x/a.png\n\n%srun_command\n\nPronto." % (tool, tool),
                    "1",
                    "5",
                    "2026-12-08T23:51Z",
                ),
                (N.T["authors"]["user"], N.redact(phrase), "7", "7", "2026-12-08T23:57Z"),
            ],
        )
        value = phrase.split()[-2]
        self.assertNotEqual(N.redact(phrase), phrase)
        self.assertNotIn(value, messages[-1]["text"])


class Writer(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="agy-writer-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def test_command_rules_and_input(self):
        """Writer command: `-p ""`, stream-json in both directions, the schema through --json-schema, the rules file in
        the call's file folder, outside the temporary folder, and the input as 1 `user` event with the instruction at
        the start."""
        files, temporary = self.folder / "writer-1-files", self.folder / "writer-1"
        files.mkdir()
        temporary.mkdir()
        argv = AGY.writer_command(
            "/bin/agy", "gemini-4-hydrogen-high", None, "instruction", {"type": "object"}, str(files), str(temporary)
        )
        self.assertEqual(
            argv[:8],
            ["/bin/agy", "-p", "", "--input-format", "stream-json", "--output-format", "stream-json", "--model"],
        )
        self.assertEqual(argv[argv.index("--json-schema") + 1], '{"type": "object"}')
        rules = Path(argv[argv.index("--settings") + 1])
        self.assertEqual(rules.parent, files)
        self.assertEqual(json.loads(rules.read_text(encoding="utf-8")), AGY.WRITER_RULES)
        self.assertEqual(argv[-1], "--sandbox")
        self.assertEqual(list(temporary.iterdir()), [])
        hook_input = AGY.full_input('<new_segment>x\n"y"</new_segment>', "instruction", {"type": "object"})
        self.assertTrue(hook_input.endswith("\n") and hook_input.count("\n") == 1)
        self.assertEqual(
            json.loads(hook_input),
            {
                "event": "user",
                "message": {
                    "role": "user",
                    "content": '<instruction>instruction</instruction>\n\n<new_segment>x\n"y"</new_segment>',
                },
            },
        )

    def test_agy_output(self):
        """R30 and R32: the answer comes from `structured_output` (an object or the JSON text of an object); the model
        comes from `init` and the tokens from `usage`; without `init`, the requested model counts as not reported; an
        error status, a nonzero exit code or an answer that is not an object fail with the reason; attempts are the
        tool steps, counted once per `step_index`, and are empty without steps in the output."""

        def output(obj, model="gemini-4-hydrogen-high", status="SUCCESS", **extra):
            events = [{"event": "init", "init": {"model": model}}] if model else []
            events += [
                {"event": "step_update", "step_update": {"step_index": 0, "step_type": "user_input"}},
                {
                    "event": "result",
                    "result": dict(
                        {"status": status, "structured_output": obj, "usage": {"output_tokens": 9}}, **extra
                    ),
                },
            ]
            return "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n"

        request = "gemini-4-hydrogen-high"
        self.assertEqual(AGY.parse_output(0, output({"a": 1}), "", "", request), ({"a": 1}, {request: 9}, 0))
        steps = [
            {"event": "step_update", "step_update": {"step_index": i, "step_type": t, "state": e}}
            for i, t, e in (
                (1, "tool", "ACTIVE"),
                (1, "tool", "DONE"),
                (2, "tool", "DONE"),
                (3, "agent_response", "DONE"),
            )
        ]
        with_steps = "\n".join(json.dumps(p) for p in steps) + "\n" + output({"a": 1})
        self.assertEqual(AGY.parse_output(0, with_steps, "", "", request)[2], 2)
        without_steps = "\n".join(l for l in output({"a": 1}).split("\n") if "step_update" not in l)
        self.assertEqual(AGY.parse_output(0, without_steps, "", "", request)[2], "")
        self.assertEqual(
            AGY.parse_output(0, output('{"a": 1}', "other"), "", "", request)[:2], ({"a": 1}, {"other": 9})
        )
        self.assertEqual(
            AGY.parse_output(0, output({"a": 1}, None), "", "", request)[1], {request: N.T["not_reported"]}
        )
        # Model reported without output tokens: the reported model counts (R32).
        self.assertEqual(AGY.parse_output(0, output({"a": 1}, "other", usage={}), "", "", request)[1], {"other": None})
        self.assertEqual(AGY.parse_output(0, output({"a": 1}, usage={}), "", "", request)[1], {request: None})
        # A raw U+2028 inside a JSON string does not split the event (R30).
        self.assertEqual(
            AGY.parse_output(0, output({"a": "x\u2028y\u0085z"}), "", "", request)[0], {"a": "x\u2028y\u0085z"}
        )
        for obj in ("text", [1], None, '{"a": '):
            with self.subTest(obj=obj), self.assertRaises(N.Failure) as error:
                AGY.parse_output(0, output(obj), "", "", request)
            self.assertEqual(str(error.exception), N.T["reason_schema"])
        with self.assertRaises(N.Failure) as error:
            AGY.parse_output(
                1,
                output(None, None, "ERROR", error="authentication failed or timed out"),
                "Error: authentication required.\n",
                "",
                request,
            )
        self.assertIn("authentication failed or timed out", str(error.exception))
        self.assertIn("authentication required", str(error.exception))
        with self.assertRaises(N.Failure):
            AGY.parse_output(0, output({"a": 1}, status="ERROR"), "", "", request)


class Budget(unittest.TestCase):
    """R43 with Google's input budget: the whole stream-json event, in UTF-8 bytes, stays within the budget, even with
    line breaks, quotes, backslashes and accented letters, which grow inside JSON."""

    LINE = 'config["ação"] = "não é \\"válido\\" em C:\\\\pasta"\n'

    def test_event_measures(self):
        text = 'a\n"b"\\ç'
        self.assertEqual(AGY.size_in_text(text), len('a\\n\\"b\\"\\\\ç'.encode("utf-8")))
        event = AGY.full_input(text, "instruction", {})
        self.assertEqual(AGY.input_size(event), len(event.encode("utf-8")))

    def test_event_within_budget_with_parts_and_truncation(self):
        sys.path.insert(0, str(ROOT / "dev" / "acceptance" / "tests"))
        try:
            import support
            from test_writer import append_user_messages
        finally:
            sys.path.remove(str(ROOT / "dev" / "acceptance" / "tests"))
        budget = N.BUDGETS["google"]
        for size, how_many, truncated in ((60000, 4, False), (250000, 1, True)):
            with self.subTest(size=size):
                sandbox = support.Sandbox()
                self.addCleanup(sandbox.clean)
                c = sandbox.install("antigravity")
                texts = [(("Message %d. " % n) + self.LINE * 12000)[:size].rstrip() for n in range(1, how_many + 1)]
                append_user_messages(c, texts)
                sandbox.run(c)
                calls = sandbox.calls()
                self.assertTrue(calls)
                for call in calls:
                    self.assertLessEqual(len(call["raw_stdin"].encode("utf-8")), budget)
                warning = N.T["truncated"].split("{n}")[0]
                if truncated:
                    self.assertTrue(any(warning in call_info["stdin"] for call_info in calls))
                    self.assertGreater(
                        max(len(call_info["raw_stdin"].encode("utf-8")) for call_info in calls), budget - 5000
                    )
                else:
                    self.assertGreaterEqual(len(calls), 2)
                    together = "".join(call_info["stdin"] for call_info in calls)
                    self.assertFalse(any(warning in call_info["stdin"] for call_info in calls))
                    for t in texts:
                        self.assertIn(t, together)

    def test_retry_within_budget(self):
        """R43: the retry, with the previous answer's problems at the end of the input, also stays within the byte
        budget, even when the 1st input reaches the limit and the problems carry emoji or control characters."""
        sys.path.insert(0, str(ROOT / "dev" / "acceptance" / "tests"))
        try:
            import support
            from test_writer import append_user_messages
        finally:
            sys.path.remove(str(ROOT / "dev" / "acceptance" / "tests"))
        budget = N.BUDGETS["google"]
        key_names = (
            "goal",
            "topics_and_state",
            "next_step",
            "decisions_and_authorizations",
            "constraints",
            "findings",
            "pending_items",
            "gaps",
            "how_to_resume",
        )
        for status in ("\U0001f600" * 600, "\x01" * 1500, '"ção" ' * 300):
            with self.subTest(status=status[:2]):
                sandbox = support.Sandbox()
                self.addCleanup(sandbox.clean)
                c = sandbox.install("antigravity")
                append_user_messages(c, ["Mensagem grande. " + "plain prose text " * 15000])
                item = {
                    "ref": "N1",
                    "kind": "D",
                    "text": "x",
                    "source": ["N1"],
                    "status": status,
                    "recommendation": "",
                    "depends_on": "",
                }
                fixable = sandbox.object_response(
                    {
                        "nothing_relevant": True,
                        "summary": "r",
                        "simplified_conversation": "**Assunto: r.**\n\nr",
                        "new_items": [item],
                        "changes": [],
                        "handoff": {k: "x" for k in key_names},
                    }
                )
                sandbox.run(c, responses=[sandbox.neutral(), fixable, sandbox.neutral()])
                calls = sandbox.calls()
                self.assertGreaterEqual(len(calls), 3)
                problems = N.T["retry"].split("{problems}")[0]
                self.assertTrue(any(problems in call_info["stdin"] for call_info in calls))
                for call in calls:
                    self.assertLessEqual(len(call["raw_stdin"].encode("utf-8")), budget)


if __name__ == "__main__":
    unittest.main()
