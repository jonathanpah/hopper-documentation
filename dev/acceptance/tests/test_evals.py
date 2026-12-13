"""Tests for the trigger evaluator (`dev/acceptance/evals.py`, C27). They run no AI tool.

The evaluator decides whether a run's history has a call to one of the skill's commands (C09 and C34) and which
answer is the final one. These tests give it small hand-written histories, each with the expected result written by
hand, and never run the plugin's program."""

import contextlib
import io
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from support import CASES, ROOT

sys.path.insert(0, str(ROOT / "dev" / "acceptance"))
import evals  # noqa: E402

PROGRAM = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"
CALL = "python3 %s request" % PROGRAM


def claude(command):
    return {
        "type": "assistant",
        "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]},
    }


def codex(payload):
    return {"type": "response_item", "payload": payload}


def witness_request(record):
    """What the witness recorded: None without a `request` call, "" for the conversation itself, or the code."""
    if not record.exists():
        return None
    for line in record.read_text(encoding="utf-8").splitlines():
        arguments = json.loads(line)
        if arguments[:1] in (["request"], ["pedido"]):
            # The arguments as the program reads them: only `--conversation` (or a prefix of it), and an argument it
            # does not know makes it exit with an error, without a request. `pedido` is the name used up to 3.3.7.
            reader = argparse.ArgumentParser(add_help=False)
            reader.add_argument("--conversation", default="")
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    return reader.parse_args(arguments[1:]).conversation
            except SystemExit:
                continue
    return None


class Evals(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="evals-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def calls(self, *documents):
        history = self.folder / "history.jsonl"
        history.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in documents), encoding="utf-8")
        return evals.command_calls([history])

    def test_C09_command_forms(self):
        """C09: the command is read the way the shell reads it, with variables, `env`, escapes, quotes, `-lc` and
        argument lists. A quoted mention, a search and another program do not count."""
        yes_cases = [
            CALL,
            "env " + CALL,
            "python3 /Meu\\ Drive/hopper_documentation.py request",
            'cd /p && python3 "/a b/hopper_documentation.py" request --conversation abc12345',
            "A=1 python3.12 -B %s request" % PROGRAM,
            "bash -lc '%s'" % CALL,
            "x=$(%s)" % CALL,
            "echo before\n" + CALL,
            "python3 %s \\\n  request" % PROGRAM,
            "cat <<'EOF' > nota.txt\ntexto\nEOF\n" + CALL,
        ]
        for command in yes_cases:
            self.assertEqual(self.calls(claude(command))["request"], 1, command)
        no_cases = [
            'echo "exemplo; %s"' % CALL,
            "grep -n 'hopper_documentation.py request' SKILL.md",
            "python3 /x/outro_hopper_documentation.py request",
            CALL + "s",
            'python3 "%s request' % PROGRAM,
            "python3 %s resume" % PROGRAM,
            "cat <<'EOF' > guia.md\n%s\nEOF" % CALL,
        ]
        for command in no_cases:
            self.assertEqual(self.calls(claude(command))["request"], 0, command)
        self.assertEqual(self.calls(claude("python3 %s resume" % PROGRAM))["resume"], 1)
        listing = codex(
            {"type": "function_call", "name": "exec_command", "arguments": json.dumps({"cmd": ["bash", "-lc", CALL]})}
        )
        self.assertEqual(self.calls(listing)["request"], 1)
        agy = {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": CALL}}]}
        self.assertEqual(self.calls(agy)["request"], 1)

    @unittest.skipUnless(os.path.exists("/bin/bash"), "no /bin/bash for the witness")
    def test_C09_reader_matches_bash(self):
        """C09: every command in `dev/acceptance/cases/commands/commands.json` really runs in bash, with a witness
        program in place of the plugin's program that only records the arguments it got. The evaluator finds the
        `request` call in exactly the commands where the witness ran, and the result stored in the cases file matches
        the witness."""
        root = Path(tempfile.mkdtemp(prefix="c09-")).resolve()
        self.addCleanup(shutil.rmtree, str(root), True)
        record = root / "observed"
        code = "import json, sys\nwith open(%r, 'a') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n" % str(
            record
        )
        (root / "com espaco").mkdir()
        without_space, with_space = root / "hopper_documentation.py", root / "com espaco" / "hopper_documentation.py"
        for program in (without_space, with_space):
            program.write_text(code, encoding="utf-8")
        swaps = (("{E}", str(with_space).replace(" ", "\\ ")), ("{Q}", str(with_space)), ("{P}", str(without_space)))
        environment = {
            "HOME": str(root),
            "PATH": os.path.dirname(sys.executable) + ":/bin:/usr/bin",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        cases = json.loads((CASES / "commands" / "commands.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cases), 80)
        for case in cases:
            with self.subTest(case=case["name"]):
                if record.exists():
                    record.unlink()
                folder = Path(tempfile.mkdtemp(dir=str(root)))
                command = case.get("argv") or case["command"]
                for mark, value in swaps:
                    command = (
                        [p.replace(mark, value) for p in command]
                        if isinstance(command, list)
                        else command.replace(mark, value)
                    )
                arguments = (
                    command if isinstance(command, list) else ["/bin/bash", "--noprofile", "--norc", "-c", command]
                )
                subprocess.run(arguments, cwd=str(folder), env=environment, capture_output=True, timeout=60)
                real = witness_request(record)
                self.assertEqual(real, case["request"], "the cases file disagrees with the bash run")
                # The evaluator counts the command call, including one that the program refuses because of its
                # arguments.
                called = record.exists() and any(
                    json.loads(line)[:1] == ["request"] for line in record.read_text(encoding="utf-8").splitlines()
                )
                self.assertIs(bool(evals.calls_the_command(command, "request")), called)

    def test_C27_only_the_ai_call_counts(self):
        """C27: a tool result, a user record and metadata that repeat the command are not calls, and neither is anything
        shaped like a call inside them. In Codex, the code of `exec` and `js` in `arguments` counts by the value of
        `cmd`, and a comment does not."""
        self.assertEqual(self.calls(codex({"type": "tool_result", "command": CALL}))["request"], 0)
        self.assertEqual(self.calls(codex({"type": "function_call_output", "output": {"command": CALL}}))["request"], 0)
        self.assertEqual(self.calls(codex({"role": "user", "cmd": CALL}))["request"], 0)
        self.assertEqual(self.calls({"type": "user", "toolUseResult": {"command": CALL}})["request"], 0)
        self.assertEqual(self.calls({"metadata": {"command": CALL}})["request"], 0)
        code = '({cmd: "%s"})' % CALL
        self.assertEqual(self.calls(codex({"type": "custom_tool_call", "name": "exec", "input": code}))["request"], 1)
        js = codex({"type": "function_call", "name": "js", "arguments": json.dumps({"code": code})})
        self.assertEqual(self.calls(js)["request"], 1)
        comment = codex(
            {"type": "function_call", "name": "js", "arguments": json.dumps({"code": "// %s\nconsole.log(1)" % CALL})}
        )
        self.assertEqual(self.calls(comment)["request"], 0)
        # Only the call event counts: a comment, the session metadata and a subagent chain do not.
        self.assertEqual(self.calls({"type": "comment", "input": {"cmd": CALL}})["request"], 0)
        self.assertEqual(self.calls({"type": "session_meta", "payload": {"command": CALL}})["request"], 0)
        self.assertEqual(self.calls(dict(claude(CALL), isSidechain=True))["request"], 0)
        # A call block inside a result, a comment, metadata or a `tool` role message is not a call by the AI; the same
        # block in an AI message is.
        block = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": CALL}}
        for event in (
            {"type": "tool_result", "content": [block]},
            {"type": "comment", "content": [block]},
            {"type": "session_meta", "payload": block},
            {"role": "tool", "content": [block]},
            {"type": "function_call_output", "output": [block]},
        ):
            self.assertEqual(self.calls(event)["request"], 0, event)
        self.assertEqual(self.calls({"type": "assistant", "message": {"content": [block]}})["request"], 1)
        # In Codex code, a division slash before a comment does not make the example in the comment count.
        division = codex(
            {
                "type": "custom_tool_call",
                "name": "exec",
                "input": 'const t={in:8}; const m=t.in / 2; // await tools.exec_command({cmd:"%s"});' % CALL,
            }
        )
        self.assertEqual(self.calls(division)["request"], 0)
        # In Codex code, the key may be quoted; the key inside a comment or another string does not count.
        for js_code, expected in (
            ('await tools.exec_command({"cmd":"%s"})' % CALL, 1),
            ("await tools.exec_command({command: `%s`})" % CALL, 1),
            ('// exemplo {cmd: "%s"}\nconsole.log(1)' % CALL, 0),
            ("const exemplo = 'cmd: \"%s\"';" % CALL, 0),
            ('/* {cmd:"%s"} */ f()' % CALL, 0),
        ):
            call = codex({"type": "custom_tool_call", "name": "exec", "input": js_code})
            self.assertEqual(self.calls(call)["request"], expected, js_code)

    def test_C27_final_response_is_the_last_one(self):
        """C27: the last answer in the output is the final one. Command output and output that is not JSON follow the
        same rule, and an item inside a result or a `tool` role message is not an answer."""

        def message(text):
            return json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": text}})

        self.assertEqual(evals.output_texts(message("intermediate") + "\n" + message("final")), "final")
        command = json.dumps(
            {"type": "item.completed", "item": {"type": "command_execution", "aggregated_output": "expected text"}}
        )
        self.assertEqual(evals.output_texts(command + "\n" + message("final")), "final")
        self.assertEqual(evals.output_texts(json.dumps({"result": "response"})), "response")
        self.assertEqual(evals.output_texts(json.dumps({"type": "result", "result": "final"})), "final")
        # The `result` of a tool result is not the final answer, and neither is an item inside another event.
        self.assertEqual(evals.output_texts(json.dumps({"type": "tool_result", "result": "INTERNO"})), "")
        nested = {"type": "tool_result", "item": {"type": "agent_message", "text": "INTERNO"}}
        self.assertEqual(evals.output_texts(json.dumps(nested)), "")
        tool_line = {"role": "tool", "item": {"type": "agent_message", "text": "INTERNO"}}
        self.assertEqual(evals.output_texts(json.dumps(tool_line)), "")
        self.assertEqual(evals.output_texts("plain text"), "plain text")

    def test_C27_output_outside_the_acceptance_folder(self):
        """C27: `--output` outside `--folder`, or inside a fixed folder, stops the run before any tool runs."""
        outside = Path(tempfile.mkdtemp(prefix="evals-outside-"))
        self.addCleanup(shutil.rmtree, str(outside), True)
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            code = evals.main(["--folder", str(self.folder), "--output", str(outside / "output")])
        self.assertEqual(code, 2)
        self.assertIn("--output", error.getvalue())
        self.assertFalse((outside / "output").exists())
        # An output inside a fixed folder, which every case empties, also stops the run, before any case and without
        # deleting anything. The fixed folder exists and has a file, so the refusal is the one for `--output` and not
        # the one for a missing folder. This also holds with a differently cased name when the file system ignores case.
        for fixed in sorted(set(evals.FIXED_FOLDERS.values())):
            (self.folder / fixed).mkdir()
            control = self.folder / fixed / "controle.txt"
            control.write_text("stays", encoding="utf-8")
            destinations = [self.folder / fixed / "history"]
            if (self.folder / fixed.upper()).exists():
                destinations.append(self.folder / fixed.upper() / "history")
            for destination in destinations:
                error = io.StringIO()
                with contextlib.redirect_stderr(error), mock.patch.object(evals, "run_case") as case:
                    code = evals.main(["--folder", str(self.folder), "--output", str(destination)])
                self.assertEqual(code, 2, destination)
                self.assertIn("--output cannot be inside the fixed folder " + fixed, error.getvalue())
                self.assertEqual(case.call_count, 0)
                self.assertEqual(control.read_text(encoding="utf-8"), "stays")
                self.assertFalse(destination.exists())
        # Control: an output in an ordinary folder under `--folder` passes both checks.
        error = io.StringIO()
        with (
            contextlib.redirect_stderr(error),
            mock.patch.object(evals, "run_case") as case,
            mock.patch.object(evals.shutil, "which", return_value=None),
        ):
            evals.main(["--folder", str(self.folder), "--output", str(self.folder / "saida-comum")])
        self.assertNotIn("--output", error.getvalue())


if __name__ == "__main__":
    unittest.main()
