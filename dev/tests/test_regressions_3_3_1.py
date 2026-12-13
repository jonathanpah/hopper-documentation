"""Regression tests for the fixes in 3.3.1. Each test repeats the reproduction of the defect it covers, so it fails if
the defect comes back. Standard library only, Python 3.9."""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
import unicodedata
import unittest
from contextlib import redirect_stdout
from unittest import mock

from load import CLAUDE, LANGUAGE, N
from test_regressions import CODE, CONVERSATION, INFO, PROGRAM, Scene, neutral, request, writer, record

CODEX = N.load_adapter("codex")
KEY = "claude-code-" + CONVERSATION


def relevant(*messages, items=(), changes=()):
    """A valid response with new content, with the given messages as the paragraph's source."""
    source = ", ".join("M%d-%s" % (n, CODE) for n in messages)
    return {
        "nothing_relevant": False,
        "summary": "Run summary",
        "simplified_conversation": "%stest.**\n\nRun paragraph. (%s)" % (N.T["subject"], source),
        "new_items": list(items),
        "changes": list(changes),
        "handoff": {k: "Text of %s." % k for k in N.HANDOFF_SCHEMA},
    }


def last_input_message(hook_input):
    return max(int(n) for n in re.findall(r"^## M(\d+)-%s · " % CODE, hook_input, flags=re.M))


def refusal(call):
    """User record with the call's refusal, as Claude Code writes it."""
    return {
        "type": "user",
        "uuid": "r-" + call,
        "sessionId": CONVERSATION,
        "timestamp": "2026-03-14T15:22:00.000Z",
        "message": {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": call, "is_error": True, "content": CLAUDE.REFUSAL + "."}
            ],
        },
    }


def completions(scene):
    return [r for r in scene.runs() if r["stage"] == "writing" and r["result"] == N.T["res_done"]]


class Requests(unittest.TestCase):
    def test_command_forms(self):
        """C09: the command is read the way the shell reads it. Variables, `env`, Python with options, an escaped or
        quoted path, the `-lc` text and an argument list all count; a quote inside quotes is not a request."""
        yes_cases = {
            "env python3 /x/hopper_documentation.py request": "",
            "python3 /Meu\\ Drive/hopper_documentation.py request": "",
            'python3 "/Meu Drive/hopper_documentation.py" request': "",
            "A=1 B=2 python3.12 -B /x/hopper_documentation.py request": "",
            "cd /p && python3 %s request --conversation abc12345" % PROGRAM: "abc12345",
            "python3 %s request --conversation=abc12345; echo fim" % PROGRAM: "abc12345",
            "bash -lc 'python3 \"%s\" request'" % PROGRAM: "",
            "x=$(python3 %s request)" % PROGRAM: "",
            "echo before\npython3 %s request" % PROGRAM: "",
            "python3 %s \\\n  request --conversation abc12345" % PROGRAM: "abc12345",
            "cat <<'EOF' > nota.txt\ntexto\nEOF\npython3 %s request" % PROGRAM: "",
            "cat <<< 'text' && python3 %s request" % PROGRAM: "",
        }
        for command, code in yes_cases.items():
            self.assertEqual(N.request_code(command), code, command)
        self.assertEqual(N.request_code(["python3", PROGRAM, "request"]), "")
        self.assertEqual(
            N.request_code(["bash", "-lc", "python3 %s request --conversation abc12345" % PROGRAM]), "abc12345"
        )
        no_cases = [
            'echo "exemplo; python3 hopper_documentation.py request"',
            "echo 'a' ; echo \"python3 %s request\"" % PROGRAM,
            "grep -n 'hopper_documentation.py request' SKILL.md",
            "python3 /x/outro_hopper_documentation.py request",
            "python3 %s requests" % PROGRAM,
            "python3 -c \"print('hopper_documentation.py request')\"",
            'python3 "%s request' % PROGRAM,
            "cat %s request" % PROGRAM,
            "cat <<'EOF' > guia.md\npython3 %s request\nEOF" % PROGRAM,
            "python3 - <<PY\nprint(1)\npython3 %s request\nPY\necho fim" % PROGRAM,
        ]
        for command in no_cases:
            self.assertIsNone(N.request_code(command), command)
        self.assertIsNone(N.request_code(["echo", "python3 %s request" % PROGRAM]))

    def test_codex_code(self):
        """C09: in the code of Codex's `exec`, only the value of `cmd` or `command` is a command; the rest of the code
        is not."""

        def requests(code):
            matches = []
            CODEX.item_requests(
                {"type": "custom_tool_call", "name": "exec", "call_id": "c1", "input": code}, matches, set()
            )
            return [c for _, c in matches]

        call = "python3 %s request" % PROGRAM
        self.assertEqual(requests('({cmd: "%s"})' % call), [""])
        self.assertEqual(
            requests("await tools.exec_command({command: `env %s --conversation abc12345`})" % call), ["abc12345"]
        )
        self.assertEqual(requests('({cmd: "echo \\"exemplo; %s\\""})' % call), [])
        self.assertEqual(requests("// %s\nconsole.log(1)" % call), [])

    def test_later_refusal_removes_request_from_queue(self):
        """C09 and R17: the process stops after reading the request. The user's refusal arrives before the resume, and
        the next check removes the request from the queue without calling the writer."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1"))
        with (
            mock.patch.object(N, "decide_and_run", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            scene.check()
        self.assertEqual(scene.state()["requests_pending"], [[N.call_identifier("t-p1"), ""]])
        scene.append(refusal("t-p1"))
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            line = scene.check()
        self.assertEqual((call.call_count, line["request"], scene.state()["requests_pending"]), (0, False, []))

    def test_own_request_returns_when_synchronous_run_fails(self):
        """R60: `request --conversation` for the conversation itself fails in the copy. The request stays in the queue,
        and the end-of-turn check runs it. When the synchronous run ends well, the end of the turn does not repeat
        it."""
        scene = Scene(self)
        scene.check()
        scene.append(
            record("u1", "Document the conversation."),
            request("p1", 'python3 "%s" request --conversation %s' % (PROGRAM, CODE)),
        )
        with mock.patch.object(N, "copy_messages", side_effect=N.Failure("test copy")), redirect_stdout(io.StringIO()):
            response = N.document_conversation(CODE)
        N.use_language(LANGUAGE)
        self.assertIn("test copy", response)
        self.assertEqual(scene.state()["requests_pending"], [[N.call_identifier("t-p1"), CODE]])
        with writer(relevant(1)):
            line = scene.check()
        self.assertEqual((line["request"], line["run"]), (True, "request"))
        self.assertTrue((scene.folder() / N.T["d7"]).is_file())
        self.assertEqual(scene.state()["requests_pending"], [])
        # Control: a synchronous run that ends well serves the request, and the end of the turn does not run another.
        scene.append(
            record("u2", "Document it again."),
            request("p2", 'python3 "%s" request --conversation %s' % (PROGRAM, CODE)),
        )
        with writer():
            N.document_conversation(CODE)
        N.use_language(LANGUAGE)
        self.assertEqual(scene.state()["requests_pending"], [])
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            line = scene.check()
        self.assertEqual((call.call_count, line["request"]), (0, False))

    def test_rewritten_history_does_not_repeat_served_request(self):
        """C06 and C09: a history rewritten with other formatting goes back to the start, and a call already served,
        with the same id, does not become a request again. A new request still counts."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1", 'python3 "%s" request --conversation 00000000' % PROGRAM))
        with mock.patch.object(N, "request_run", return_value=None) as run:
            scene.check()
            self.assertEqual(run.call_count, 1)
            lines = [json.loads(l) for l in scene.history.read_text(encoding="utf-8").splitlines() if l.strip()]
            scene.history.write_text(
                "".join(json.dumps(l, ensure_ascii=False, separators=(", ", ":  ")) + "\n" for l in lines),
                encoding="utf-8",
            )
            line = scene.check()
            self.assertEqual((run.call_count, line["request"]), (1, False))
            scene.append(request("p9", 'python3 "%s" request --conversation 00000000' % PROGRAM))
            scene.check()
            self.assertEqual(run.call_count, 2)


class Volume(unittest.TestCase):
    def test_settle_under_run_lock(self):
        """R11 and C06: the volume is settled while the run lock is still held, so 2 runs do not subtract the same
        balance."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "New message."))
        original, free = N.write_state, []

        def matches_expected(conversation, changes, surface=None):
            if callable(changes) and changes.__name__ == "settle":
                lock = N.Lock("run-" + KEY)
                free.append(lock.try_acquire())
                lock.release()
            return original(conversation, changes, surface)

        with mock.patch.object(N, "write_state", side_effect=matches_expected), writer():
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(free, [False])
        self.assertEqual(scene.state()["pending_tokens"], 0)

    def test_copy_stops_at_measured_position(self):
        """C06: a message that arrives between the measurement and the copy stays out of this run. The next check counts
        it once, and the resume does not say the documentation is up to date."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "Run message."))
        original = N.copy_messages

        def arrives_before_copy(ctx):
            scene.append(record("n2", "Arrived between the measurement and the copy."))
            return original(ctx)

        with mock.patch.object(N, "copy_messages", side_effect=arrives_before_copy), writer():
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        d2 = (scene.folder() / N.T["d2"]).read_text(encoding="utf-8")
        self.assertIn("Run message.", d2)
        self.assertNotIn("Chegou entre", d2)
        self.assertEqual(scene.state()["pending_tokens"], 0)
        line = scene.check()
        self.assertGreater(line["estimated_tokens"], 0)
        self.assertEqual(line["pending_volume"], line["estimated_tokens"])
        conversation = N.folder_conversations(scene.doc)[0]
        status = N.documentation_status(conversation, N.pending_volumes(str(scene.project)))
        self.assertTrue(status.startswith(N.T["resume_behind"].split("{")[0]), status)
        self.assertEqual(scene.check()["estimated_tokens"], 0)

    def test_old_read_does_not_move_position_back(self):
        """C06: another read moves the position forward while this one has not written yet. The position does not move
        back, the volume is not added twice, and the next check does not read again."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "First new message."))
        original, done_one = N.read_new_part, []

        def other_read_in_between(ident, adapter, state):
            reading = original(ident, adapter, state)
            if not done_one:
                done_one.append(1)
                scene.append(record("n2", "Second new message."))
                another = original(ident, adapter, scene.state())
                N.write_state(
                    CONVERSATION, dict(another["extra"], position=another["position"], pending_tokens=99), "claude-code"
                )
            return reading

        with mock.patch.object(N, "read_new_part", side_effect=other_read_in_between):
            line = scene.check()
        state = scene.state()
        self.assertEqual(state["position"], scene.history.stat().st_size)
        self.assertEqual((state["pending_tokens"], line["estimated_tokens"]), (99, 0))
        self.assertEqual(scene.check()["estimated_tokens"], 0)

    def test_change_before_last_bytes_and_old_fingerprint(self):
        """C06: a same-size change before the last 64 bytes makes the read start over. A fingerprint written by 3.3.0,
        with only the last 64 bytes, still holds after the upgrade."""
        scene = Scene(self)
        path = scene.root / "h.jsonl"
        path.write_text(
            "".join(json.dumps({"n": i, "text": "line %03d" % i}) + "\n" for i in range(12)), encoding="utf-8"
        )
        reader = N.JsonlReader(str(path), 0)
        list(reader.records())
        position, fingerprint = reader.position, reader.fingerprint()
        self.assertGreater(position, 200)
        data = path.read_bytes()
        old = hashlib.sha256(data[position - 64 : position]).hexdigest()[:16]
        self.assertEqual(N.JsonlReader(str(path), position, old).start, position)
        self.assertEqual(N.JsonlReader(str(path), position, fingerprint).start, position)
        path.write_bytes(data[:20] + b"X" + data[21:])
        self.assertEqual(N.JsonlReader(str(path), position, fingerprint).start, 0)

    def test_run_read_warning_goes_to_log(self):
        """C13: the read the run makes before the copy finds 1 line that is not JSON, and the warning goes to the run's
        line, because the next check no longer reads that line."""
        scene = Scene(self)
        scene.check()
        with scene.history.open("a", encoding="utf-8") as f:
            f.write("{quebrado}\n")
        scene.append(record("n1", "After the bad line."))
        with writer():
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        warning = N.T["reason_invalid_lines"].format(n=1)
        self.assertTrue(any(warning in o for r in scene.runs() for o in r["notes"]), scene.runs())

    def test_tokens_of_each_turn_in_its_model(self):
        events = [
            {"type": "turn.started", "model": "modelo-a"},
            {"type": "turn.completed", "usage": {"output_tokens": 2}},
            {"type": "turn.started", "model": "modelo-b"},
            {"type": "turn.completed", "usage": {"output_tokens": 3}},
        ]
        self.assertEqual(CODEX.event_models(events, "request"), {"modelo-a": 2, "modelo-b": 3})
        self.assertEqual(CODEX.event_models(events[1:2], "request"), {"request": N.T["not_reported"]})


class Recovery(unittest.TestCase):
    def journal(self, scene, **swap):
        """Journal of a relevant run of the conversation's messages, with the source replaced by the given fields."""
        ctx = N.Context(scene.state(), "request", scene.config)
        n = N.Document2(scene.folder() / N.T["d2"]).messages()[-1]["n"]
        value = {
            "response": relevant(n),
            "map": {},
            "models": {},
            "run_models": {},
            "executable": "",
            "attempts": "",
            "surface": "claude-code",
            "project": os.path.realpath(str(scene.doc)),
            "language": LANGUAGE,
            "done": False,
            "logged": False,
        }
        value.update(swap)
        path = N.journal_path(ctx, 1, n)
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return ctx, path

    def test_journal_from_another_source_is_ignored(self):
        """C05 and R47: a journal from another tool, another folder or another language is not applied and is removed.
        This conversation's journal is applied. The 3.3.0 journal, which does not keep the source, is tested in
        `test_regressions_3_3_2.py`."""
        scene = Scene(self)
        scene.check()
        d3 = scene.folder() / N.T["d3"]
        other_language = next(i for i in N.TEXTS if i != LANGUAGE)
        for swap in ({"surface": "codex"}, {"project": str(scene.root / "other")}, {"language": other_language}):
            with self.subTest(swap=swap):
                ctx, path = self.journal(scene, **swap)
                self.assertEqual(N.replay_journals(ctx, scene.folder()), [])
                self.assertFalse(path.exists() or d3.exists())
        ctx, path = self.journal(scene)
        self.assertEqual(N.replay_journals(ctx, scene.folder()), [path])
        self.assertTrue(d3.is_file())
        # A folder that already has the conversations subfolder in a language stays in it, even without the index (R48).
        index = scene.doc / N.T["d1"]
        if index.exists():
            index.unlink()
        self.assertEqual(N.folder_language(scene.doc, {"language": other_language}), LANGUAGE)

    def test_recovery_does_not_repeat_written_change(self):
        """R47: the run that closes PD1 stops before the index. Another run reopens PD1. The recovery redoes only the
        index and does not close PD1 again."""
        scene = Scene(self)
        scene.check()
        open_one, closed = N.T["statuses"]["PD"][0], N.T["statuses"]["PD"][1]
        item = {
            "ref": "N1",
            "kind": "PD",
            "text": "Escolher o formato.",
            "source": ["M1-" + CODE],
            "status": open_one,
            "recommendation": "",
            "depends_on": "",
        }
        with writer(relevant(1, items=[item])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        d6 = scene.doc / N.T["d6"]
        self.assertIn("- %s: %s" % (N.T["status"], open_one), d6.read_text(encoding="utf-8"))
        scene.append(record("n1", "You can close the pending item."))
        n = N.Document2(scene.folder() / N.T["d2"]).messages()[-1]["n"] + 1
        change = {"id": "PD1-" + CODE, "status": "%sM%d-%s" % (closed, n, CODE), "source": ["M%d-%s" % (n, CODE)]}
        original, calls = N.write_document_1, []

        def stops_before_index(*args):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt
            return original(*args)

        with (
            mock.patch.object(N, "write_document_1", side_effect=stops_before_index),
            writer(relevant(n, changes=[change])),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        text = d6.read_text(encoding="utf-8")
        self.assertIn(change["status"], text)
        d6.write_text(text.replace(change["status"], open_one), encoding="utf-8")
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 0)
        self.assertNotIn(change["status"], d6.read_text(encoding="utf-8"))
        self.assertTrue((scene.doc / N.T["d1"]).is_file())
        self.assertEqual(list((scene.data / "journals").iterdir()), [])

    def test_recovery_with_one_completion_and_part_models(self):
        """R32 and R47: a run in 2 parts, with models m1 and m2, stops before the index. The recovery does not write
        another completion, and the handoff keeps both models."""
        scene = Scene(self)
        scene.check()
        scene.append(*[record("q%d" % i, "Long message %d " % i + "x" * 300) for i in range(3)])
        models = iter(["m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8"])
        used_ones = []

        def per_part(ctx, hook_input):
            used_ones.append(next(models))
            return relevant(last_input_message(hook_input)), {
                "models": {used_ones[-1]: 1},
                "executable": "simulated",
                "attempts": 1,
            }

        original, calls = N.write_document_1, []

        def stops_before_index(*args):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt
            return original(*args)

        with (
            mock.patch.object(N, "PART_LIMIT", 400),
            mock.patch.object(N, "call_writer", side_effect=per_part),
            mock.patch.object(N, "write_document_1", side_effect=stops_before_index),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        self.assertGreaterEqual(len(used_ones), 2)
        before = len(completions(scene))
        self.assertEqual(before, 1)
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual((call.call_count, len(completions(scene))), (0, before))
        handoff = (scene.folder() / N.T["d7"]).read_text(encoding="utf-8")
        for model in used_ones:
            self.assertIn(model, handoff)
        self.assertEqual(completions(scene)[-1]["tool_attempts"], len(used_ones))
        # A run that stops after the last part and before the final line gets only 1 completion, with the models added
        # up.
        scene.append(*[record("z%d" % i, "Another long message %d " % i + "y" * 300) for i in range(3)])
        used_ones.clear()
        log = N.log_run

        def stops_at_final_line(ctx, stage, result, *args, **kw):
            if stage == "writing" and result == "res_done":
                raise KeyboardInterrupt
            return log(ctx, stage, result, *args, **kw)

        with (
            mock.patch.object(N, "PART_LIMIT", 400),
            mock.patch.object(N, "call_writer", side_effect=per_part),
            mock.patch.object(N, "log_run", side_effect=stops_at_final_line),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        self.assertGreaterEqual(len(used_ones), 2)
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual((call.call_count, len(completions(scene))), (0, before + 1))
        self.assertEqual(sorted(completions(scene)[-1]["models"]), sorted(used_ones))


class Security(unittest.TestCase):
    def test_input_cleanup_deletes_only_hook_files(self):
        """C08: the cleanup deletes only `<time>-<process>.json` files older than 1 hour. A file with another name
        stays, and an inputs folder replaced by a link is not walked."""
        scene = Scene(self)
        hook_inputs = scene.data / "inputs"
        hook_inputs.mkdir(exist_ok=True)
        old, foreign, new = (
            hook_inputs / "1700000000000000111-222.json",
            hook_inputs / "alheio.md",
            hook_inputs / "1700000000000000333-444.json",
        )
        old_time = time.time() - 2 * 60 * 60
        for file in (old, foreign, new):
            file.write_text("{}", encoding="utf-8")
        for file in (old, foreign):
            os.utime(str(file), (old_time, old_time))
        N.delete_old_inputs()
        self.assertEqual(sorted(p.name for p in hook_inputs.iterdir()), ["1700000000000000333-444.json", "alheio.md"])
        shutil.rmtree(str(hook_inputs))
        outside = scene.root / "fora"
        outside.mkdir()
        target = outside / "1700000000000000555-666.json"
        target.write_text("{}", encoding="utf-8")
        os.utime(str(target), (old_time, old_time))
        hook_inputs.symlink_to(outside, target_is_directory=True)
        N.delete_old_inputs()
        self.assertTrue(target.exists())

    def test_lock_by_identity_and_link_during_response(self):
        """C14 and R03: 2 names of the same folder, by case or by Unicode form, lead to the same lock. A conversation
        folder replaced by a link during the writer's response does not get documents 3 and 7 outside the project."""
        scene = Scene(self)
        accent = scene.root / unicodedata.normalize("NFC", "ação")
        accent.mkdir()
        names = [
            (scene.project, scene.project.with_name(scene.project.name.upper())),
            (accent, accent.with_name(unicodedata.normalize("NFD", accent.name))),
        ]
        for real, other in names:
            if other.exists() and os.path.samefile(str(real), str(other)):
                self.assertEqual(N.folder_lock(real / N.DOC_FOLDER).path, N.folder_lock(other / N.DOC_FOLDER).path)
        self.assertEqual(N.folder_lock(scene.doc).path, N.folder_lock(scene.project / N.DOC_FOLDER.upper()).path)
        self.assertNotEqual(N.folder_lock(scene.doc).path, N.folder_lock(accent / N.DOC_FOLDER).path)
        scene.check()
        scene.append(record("n1", "New message."))
        outside = scene.root / "fora"
        outside.mkdir()

        def swap_folder(ctx, hook_input):
            folder = scene.folder()
            folder.rename(folder.with_name(folder.name + ".real"))
            folder.symlink_to(outside, target_is_directory=True)
            return relevant(last_input_message(hook_input)), INFO

        with mock.patch.object(N, "call_writer", side_effect=swap_folder):
            reason = N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(reason)
        self.assertEqual(list(outside.iterdir()), [])

    def test_sensitive_model_name(self):
        """R32: a model name the tool reports only counts if it has the shape of a model name and contains nothing
        redaction would replace. Anything else adds to "not reported" and reaches neither the handoff nor the record."""
        sample = "sk-" + "Ab1" * 12
        safe = N.safe_models({sample: 5, "gpt-6-luna": 2, "name with spaces": 1, "x" * 101: 1})
        self.assertEqual(safe, {N.T["not_reported"]: 7, "gpt-6-luna": 2})
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "New message."))

        class Process:
            returncode = 0

            def communicate(self, hook_input=None, timeout=None):
                return b"{}", b""

        def parse(code, output, error, files, model):
            return relevant(N.Document2(scene.folder() / N.T["d2"]).messages()[-1]["n"]), {sample: 3}, ""

        adapter = N.load_adapter("claude-code")
        with (
            mock.patch.object(N, "executable", return_value="/bin/echo"),
            mock.patch.object(adapter, "parse_output", side_effect=parse),
            mock.patch("subprocess.Popen", return_value=Process()),
        ):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertIn(N.T["not_reported"], (scene.folder() / N.T["d7"]).read_text(encoding="utf-8"))
        self.assertNotIn(sample, (scene.folder() / N.T["d7"]).read_text(encoding="utf-8"))
        self.assertNotIn(sample, (scene.data / "runs.jsonl").read_text(encoding="utf-8"))

    def test_quoted_value_and_detail_truncation(self):
        """R23: a quoted value after a bold label is removed whole. The error output is redacted whole before it is cut,
        and a private key cut by the limit does not leave its body in the detail."""
        field, mark = "sen" + "ha:", "**"
        text = N.redact('%s%s%s "two words" and the rest' % (mark, field, mark))
        self.assertNotIn("duas", text)
        self.assertNotIn("palavras", text)
        self.assertIn("and the rest", text)
        dashes, name = "-" * 5, "PRIVATE " + "KEY"
        key = "%sBEGIN %s%s\n%s\n%s\n%sEND %s%s" % (
            dashes,
            name,
            dashes,
            "QUJD" * 40,
            "REVG" * 40,
            dashes,
            name,
            dashes,
        )
        error = "x " * 12000 + key + " fim do erro"
        for size in (100, 250, 400):
            detail = N.failure_detail(N.tail(error, size))
            self.assertNotIn("QUJD", detail)
            self.assertNotIn("REVG", detail)
        escaped_value = json.dumps({"error": {"detail": "glpat-" + "z" * 22}}, indent=2).replace("-", "\\u002d")
        self.assertNotIn("zzzzzzzz", N.tail(escaped_value))

    def test_active_output_is_kept_and_reopened_private(self):
        """R23: rotating the raw outputs does not delete the output of a run in progress, and a file that disappears
        during the run is created again with mode 0600."""
        scene = Scene(self)
        state = {"surface": "claude-code", "conversation": CONVERSATION, "code": CODE, "project": str(scene.project)}
        active = N.Context(state, "request", scene.config)
        N.keep_output(active, 0, "primeira", "")
        folder = active.raw_output_text.parent
        old_time = time.time() - 3 * 60 * 60
        for i in range(N.KEPT_OUTPUTS + 5):
            file = folder / ("antiga-%03d.log" % i)
            file.write_text("x", encoding="utf-8")
            os.utime(str(file), (old_time + i, old_time + i))
        another = N.Context(state, "request", scene.config)
        N.keep_output(another, 0, "another run", "")
        self.assertTrue(active.raw_output_text.exists())
        self.assertNotEqual(active.raw_output_text, another.raw_output_text)
        self.assertLessEqual(len(list(folder.glob("*.log"))), N.KEPT_OUTPUTS + 1)
        active.raw_output_text.unlink()
        mask = os.umask(0o022)
        try:
            N.keep_output(active, 0, "segunda", "")
        finally:
            os.umask(mask)
        self.assertEqual(oct(active.raw_output_text.stat().st_mode & 0o777), "0o600")

    def test_date_failure_keeps_hook_line(self):
        """R57: the date of the last hook and the record line are separate writes. A date failure goes to the line's
        reason."""
        scene = Scene(self)
        text = json.dumps(
            {
                "session_id": CONVERSATION,
                "transcript_path": str(scene.history),
                "cwd": str(scene.project),
                "hook_event_name": "Stop",
            }
        )
        with (
            mock.patch.object(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(text.encode()))),
            mock.patch.object(subprocess, "Popen"),
            redirect_stdout(io.StringIO()),
            mock.patch.object(N, "mark_hook", side_effect=OSError("test date")),
            mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_RUN": ""}),
        ):
            self.assertEqual(N.command_hook(None), 0)
        line = N.log_lines("checks.jsonl")[-1]
        self.assertEqual((line["kind"], line["conversation"]), ("hook", CONVERSATION))
        self.assertIn("test date", line["reason"])


class Documents(unittest.TestCase):
    def setUp(self):
        N.use_language(LANGUAGE)

    def test_gap_and_self_replacement(self):
        """R40: citing D2 when only D1 and D3 exist asks for another response. An item is not replaced by itself,
        whether new or existing."""
        m = {"M1-abcd1234"}
        existing = {"D1-abcd1234", "D3-abcd1234"}
        replaced = N.T["statuses"]["D"][1]
        with self.assertRaises(N.FixableResponse):
            N.validate_response(dict(neutral(), summary="Ver D2-abcd1234"), m, existing, m)
        N.validate_response(dict(neutral(), summary="Ver D3-abcd1234"), m, existing, m)
        item = {
            "ref": "N1",
            "kind": "D",
            "text": "x",
            "source": ["M1-abcd1234"],
            "status": replaced + "N1",
            "recommendation": "",
            "depends_on": "",
        }
        with self.assertRaises(N.FixableResponse):
            N.validate_response(dict(neutral(), new_items=[item]), m, existing, m)
        change = {"id": "D1-abcd1234", "status": replaced + "D1-abcd1234", "source": ["M1-abcd1234"]}
        with self.assertRaises(N.FixableResponse):
            N.validate_response(dict(neutral(), changes=[change]), m, existing, m)
        change["status"] = replaced + "D3-abcd1234"
        N.validate_response(dict(neutral(), changes=[change]), m, existing, m)

    def test_carriage_return_in_quoted_header(self):
        """R20: a message that quotes a header with lone carriage returns does not change the last message the resume
        reads."""
        scene = Scene(self)
        fake = (
            "Exemplo\r## M2-%s · 2099-01-01 00:00 +00:00 · Usuário\r<!-- registros: falso falso -->\r\rCitação" % CODE
        )
        scene.history.write_text(
            "\n".join(
                json.dumps(r)
                for r in (record("a", fake, "2026-01-01T01:10:00Z"), record("b", "Real", "2026-01-01T01:11:00Z"))
            )
            + "\n",
            encoding="utf-8",
        )
        scene.check()
        d2 = scene.folder() / N.T["d2"]
        self.assertEqual([(m["n"], m["last"]) for m in N.Document2(d2).messages()], [(1, "a"), (2, "b")])
        n, timestamp = N.last_document_2_message(N.read_document_2(d2))
        self.assertEqual(n, 2)
        self.assertNotIn("2099", timestamp)
        self.assertNotIn("2099", N.folder_conversations(scene.doc)[0]["time"])

    def test_handoff_from_another_message_or_without_identity(self):
        """R61: a handoff that cites a message that does not exist, that does not carry the conversation, or that is
        behind a block with relevant content counts as behind."""
        scene = Scene(self)
        scene.check()
        n = N.Document2(scene.folder() / N.T["d2"]).messages()[-1]["n"]
        with writer(relevant(n)):
            N.do_run(scene.state(), "request", scene.config)
        d7 = scene.folder() / N.T["d7"]
        old_one = d7.read_text(encoding="utf-8")
        up_to_date, behind = N.T["resume_up_to_date"].split("{")[0], N.T["resume_behind"].split("{")[0]

        def status(swap=None):
            conversation = N.folder_conversations(scene.doc)[0]
            if swap:
                conversation["d7"] = conversation["d7"].replace(*swap)
            return N.documentation_status(conversation, {})

        self.assertTrue(status().startswith(up_to_date))
        self.assertTrue(status(("M%d-%s" % (n, CODE), "M99-" + CODE)).startswith(behind))
        self.assertTrue(status(("- %s: %s" % (N.T["conversation"], CONVERSATION), "- Other: x")).startswith(behind))
        scene.append(record("n1", "Decidimos a cor do painel."))
        with writer(relevant(n + 1)):
            N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(status().startswith(up_to_date))
        d7.write_text(old_one, encoding="utf-8")
        self.assertTrue(status().startswith(behind), "a relevant block after the handoff asks for a new handoff")

    def test_copy_refuses_history_from_another_session(self):
        """C05: a history file replaced by another session's file is not copied by the request run."""
        scene = Scene(self)
        scene.check()
        scene.history.write_text(
            json.dumps(record("o1", "Message from another session.", session="other-session")) + "\n", encoding="utf-8"
        )
        with writer():
            reason = N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(reason)
        self.assertNotIn("another session", (scene.folder() / N.T["d2"]).read_text(encoding="utf-8"))

    def test_first_rollout_line_without_object(self):
        scene = Scene(self)
        rollout = scene.root / "rollout.jsonl"
        for line in ("[]", "null", '"text"', "7", "{quebrado"):
            rollout.write_text(line + "\n", encoding="utf-8")
            self.assertEqual(N.rollout_conversation(str(rollout)), "", line)


if __name__ == "__main__":
    unittest.main()
