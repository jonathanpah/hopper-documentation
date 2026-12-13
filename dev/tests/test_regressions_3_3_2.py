"""Regression tests for the fixes in 3.3.2. Each test repeats the reproduction of the defect it covers. Standard library
only, Python 3.9."""

import fcntl
import hashlib
import io
import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from load import CASES, CLAUDE, LANGUAGE, N
from test_regressions import CODE, CONVERSATION, INFO, PROGRAM, Scene, neutral, request, writer, record
from test_regressions_3_3_1 import completions, refusal, relevant

CODEX = N.load_adapter("codex")


def ident(scene):
    return {
        "surface": "claude-code",
        "conversation": CONVERSATION,
        "history": str(scene.history),
        "project": str(scene.project),
    }


def last(scene):
    return N.Document2(scene.folder() / N.T["d2"]).messages()[-1]["n"]


def pending_item(n=1):
    return {
        "ref": "N1",
        "kind": "PD",
        "text": "Choose the format.",
        "source": ["M%d-%s" % (n, CODE)],
        "status": N.T["statuses"]["PD"][0],
        "recommendation": "",
        "depends_on": "",
    }


def stops_at_first_call(original):
    calls = []

    def handler(*args, **kw):
        calls.append(1)
        if len(calls) == 1:
            raise KeyboardInterrupt
        return original(*args, **kw)

    return handler


def witness_request(log_file):
    if not log_file.exists():
        return None
    for line in log_file.read_text(encoding="utf-8").splitlines():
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


class Requests(unittest.TestCase):
    @unittest.skipUnless(os.path.exists("/bin/bash"), "no /bin/bash for the witness")
    def test_shell_reader_matches_bash(self):
        """C09: each command in `dev/acceptance/cases/commands/commands.json` really runs in bash, with a witness
        program in place of the plugin's program, which only records the arguments it received. The program's reader
        finds the request, with the same code, in exactly the commands where the witness ran. The cases cover
        comments, a quoted separator, line continuation, redirection, heredocs, a shell with variables before it, a
        hash after an escaped separator, and backticks."""
        root = Path(tempfile.mkdtemp(prefix="c09-")).resolve()
        self.addCleanup(shutil.rmtree, str(root), True)
        observed = root / "observed"
        code = "import json, sys\nwith open(%r, 'a') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n" % str(
            observed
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
                if observed.exists():
                    observed.unlink()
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
                real = witness_request(observed)
                self.assertEqual(real, case["request"], "the cases file disagrees with the bash execution")
                self.assertEqual(N.request_code(command), real)

    def test_comment_does_not_send_request_to_another_conversation(self):
        """C09: a comment after the request ends at the end of the line. The `--conversation` option of the command on
        the next line is not part of the request, which stays the conversation's own, and the run is this
        conversation's."""
        command = 'python3 "%s" request # fim\necho --conversation deadbeef' % PROGRAM
        self.assertEqual(N.request_code(command), "")
        scene = Scene(self)
        scene.check()
        scene.append(request("p1", command))
        with mock.patch.object(N, "request_run", return_value=None) as another, writer():
            line = scene.check()
        self.assertEqual((another.call_count, line["request"], line["run"]), (0, True, "request"))

    def test_codex_code_with_quoted_key(self):
        """C09: in the code of Codex's `exec`, the `cmd` key counts with or without quotes, and a key inside a comment
        or another string is not a command."""

        def requests(code):
            matches = []
            CODEX.item_requests(
                {"type": "custom_tool_call", "name": "exec", "call_id": "c1", "input": code}, matches, set()
            )
            return [c for _, c in matches]

        call = "python3 %s request" % PROGRAM
        self.assertEqual(requests('await tools.exec_command({"cmd":"%s"})' % call), [""])
        self.assertEqual(
            requests("await tools.exec_command({ 'command' : '%s --conversation abc12345' })" % call), ["abc12345"]
        )
        self.assertEqual(requests('// exemplo {cmd: "%s"}\nconsole.log(1)' % call), [])
        self.assertEqual(requests('/* {cmd: "%s"} */ f()' % call), [])
        self.assertEqual(requests("const exemplo = 'cmd: \"%s\"';" % call), [])
        self.assertEqual(requests('({cmd: "curl https://example.com/a && %s"})' % call), [""])

    def test_refusal_read_by_run_measurement(self):
        """C09: the refusal of the request arrives after the check's read and before the run. The read the run makes
        before the copy finds the refusal, and there is no run and no writer call."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1"))
        original = N.decide_and_run

        def refusal_arrives(*args):
            scene.append(refusal("t-p1"))
            return original(*args)

        with (
            mock.patch.object(N, "decide_and_run", side_effect=refusal_arrives),
            mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call,
        ):
            line = scene.check()
        state = scene.state()
        self.assertEqual((call.call_count, line["request"], line["run"]), (0, False, ""))
        self.assertEqual((state["requests_pending"], state.get("requests_done") or []), ([], []))
        self.assertFalse((scene.folder() / N.T["d7"]).exists())

    def test_request_after_copy_stays_queued(self):
        """C06: the synchronous run has already copied M6 and is waiting for the writer. M7 and 1 request arrive, and
        another check queues the request and stops before deciding. When the run ends, it does not settle that
        request, and the next check runs it."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "Message from the 1st run."))
        done_one = []

        def request_arrives(ctx, hook_input):
            if not done_one:
                done_one.append(1)
                scene.append(record("n2", "New message."), request("p1"))
                with (
                    mock.patch.object(N, "decide_and_run", side_effect=KeyboardInterrupt),
                    self.assertRaises(KeyboardInterrupt),
                ):
                    scene.check()
            return neutral(), INFO

        with mock.patch.object(N, "call_writer", side_effect=request_arrives):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        call = N.call_identifier("t-p1")
        state = scene.state()
        self.assertEqual(state["requests_pending"], [[call, ""]])
        self.assertNotIn(call, state.get("requests_done") or [])
        with writer():
            line = scene.check()
        self.assertEqual((line["request"], line["run"]), (True, "request"))
        self.assertIn("New message.", (scene.folder() / N.T["d2"]).read_text(encoding="utf-8"))
        self.assertEqual(scene.state()["requests_pending"], [])

    def test_longer_read_is_reread(self):
        """C06 and R12: the check read up to the request, but another, shorter read wrote the position before it. The
        check discards the late read, leaves the reread marker and reads again from the saved position: the request
        is served in the same turn, and the position reaches the end of the file."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "Message before the request."))
        short = N.read_new_part(ident(scene), CLAUDE, scene.state())
        scene.append(request("p1"))
        original, done_one = N.read_new_part, []

        def other_writes_first(ident_, adapter, state):
            reading = original(ident_, adapter, state)
            if not done_one:
                done_one.append(1)
                N.write_state(CONVERSATION, dict(short["extra"], position=short["position"]), "claude-code")
            return reading

        with mock.patch.object(N, "read_new_part", side_effect=other_writes_first), writer():
            line = scene.check()
        state = scene.state()
        self.assertEqual((line["request"], line["run"]), (True, "request"))
        self.assertEqual(state["position"], scene.history.stat().st_size)
        self.assertEqual((state["requests_pending"], bool(state.get("reread"))), ([], False))

    def test_failed_run_is_not_a_served_request(self):
        """C06: the request run fails in the copy. The request leaves the queue without joining the served ones, and the
        history reread from the start brings the request back, with its run."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1"))
        with mock.patch.object(N, "copy_messages", side_effect=N.Failure("test copy")):
            line = scene.check()
        state = scene.state()
        self.assertEqual((line["request"], state["requests_pending"], state.get("requests_done") or []), (True, [], []))
        self.assertFalse((scene.folder() / N.T["d7"]).exists())
        lines = [json.loads(l) for l in scene.history.read_text(encoding="utf-8").splitlines() if l.strip()]
        scene.history.write_text(
            "".join(json.dumps(l, ensure_ascii=False, separators=(", ", ":  ")) + "\n" for l in lines), encoding="utf-8"
        )
        N.write_state(CONVERSATION, {"last_failure": None}, "claude-code")
        with writer(relevant(1)):
            line = scene.check()
        self.assertEqual((line["request"], line["run"]), (True, "request"))
        self.assertTrue((scene.folder() / N.T["d7"]).is_file())
        self.assertEqual(scene.state()["requests_done"], [N.call_identifier("t-p1")])

    def test_same_rewrite_read_twice_counts_once(self):
        """C06: the start of the history changes without changing its size, and 2 reads start from the old fingerprint.
        The 1st writes the volume of the reread file. The 2nd finds the new fingerprint in the state and does not add
        the same volume again."""
        scene = Scene(self)
        scene.check()
        N.write_state(CONVERSATION, {"pending_tokens": 0}, "claude-code")
        data = scene.history.read_bytes()
        target = data.index(b"2026-")
        scene.history.write_bytes(data[:target] + b"2027-" + data[target + 5 :])
        original, done_one, summed = N.read_new_part, [], []

        def other_writes_first(ident_, adapter, state):
            reading = original(ident_, adapter, state)
            if not done_one:
                done_one.append(1)
                another = original(ident_, adapter, scene.state())
                summed.append(N.read_tokens(another, "claude-code"))
                N.write_state(
                    CONVERSATION,
                    dict(another["extra"], position=another["position"], pending_tokens=summed[0]),
                    "claude-code",
                )
            return reading

        with mock.patch.object(N, "read_new_part", side_effect=other_writes_first):
            scene.config["token_limit"] = 10**9
            (scene.data / "config.json").write_text(
                json.dumps({"language": LANGUAGE, "token_limit": 10**9}), encoding="utf-8"
            )
            scene.check()
        self.assertGreater(summed[0], 0)
        self.assertEqual(scene.state()["pending_tokens"], summed[0])

    def test_state_keeps_call_fingerprint(self):
        """R23: the call id comes from the history without redaction. The state keeps only its fingerprint, in the queue
        and in the served list, and a refusal still removes the request by the fingerprint."""
        scene = Scene(self)
        scene.check()
        sensitive = "glpat" + "-" + "Zy9" * 8
        call = request("p1")
        call["message"]["content"][0]["id"] = sensitive
        scene.append(call)
        with (
            mock.patch.object(N, "decide_and_run", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            scene.check()
        self.assertNotIn(sensitive, json.dumps(scene.state()))
        self.assertEqual(scene.state()["requests_pending"], [[N.call_identifier(sensitive), ""]])
        with writer():
            scene.check()
        self.assertNotIn(sensitive, json.dumps(scene.state()))
        self.assertEqual(scene.state()["requests_done"], [N.call_identifier(sensitive)])
        # State written by 3.3.1, with the id without a fingerprint, still works the same way.
        self.assertEqual(N.calls_made({"requests_done": [sensitive]}), [N.call_identifier(sensitive)])

    def test_new_part_from_another_session_is_not_copied(self):
        """C05: only the new history lines are from another session. The request run stops at the read it makes before
        the copy: the other session's text reaches neither document 2 nor the writer. The copy without the writer
        makes the same check."""
        scene = Scene(self)
        scene.check()
        scene.append(record("o1", "Text from another session.", session="other-session"))
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            reason = N.do_run(scene.state(), "request", scene.config)
            backup = N.do_run(scene.state(), "idle", scene.config, copy_only=True)
        self.assertIn(CONVERSATION, reason)
        self.assertIn(CONVERSATION, backup)
        self.assertEqual(call.call_count, 0)
        self.assertNotIn("another session", (scene.folder() / N.T["d2"]).read_text(encoding="utf-8"))

    def test_codex_copy_stops_at_measured_item(self):
        """C06 and R24: in Codex read through the app-server, the run's copy stops at the last item the run's own read
        measured, even if another check has already moved the state forward, and it includes that turn's interruption
        record. Without a measured item, it copies nothing. Without the measurement, or when reading the JSONL, the
        copy takes everything."""
        Scene(self)
        turns = [
            {
                "id": "t1",
                "startedAt": 1,
                "completedAt": 2,
                "status": "interrupted",
                "items": [{"id": "i1"}, {"id": "i2"}],
            },
            {"id": "t2", "startedAt": 3, "status": "inProgress", "items": [{"id": "i3"}]},
        ]
        N.write_state("c-codex", {"surface": "codex", "codex_reading": "app-server", "last_item": "t2/i3"})

        def copied(limit, extra):
            ctx = types.SimpleNamespace(
                conversation="c-codex", surface="codex", config={}, copy_limit=limit, read_extra=extra
            )
            with (
                mock.patch.object(CODEX, "AppServer"),
                mock.patch.object(CODEX, "codex_executable", return_value="codex"),
                mock.patch.object(CODEX, "anchor_turn", return_value=None),
                mock.patch.object(CODEX, "read_conversation", return_value=({}, turns)),
            ):
                return [r["_id"] for r in CODEX.copy_records(ctx)]

        server = {"codex_reading": "app-server"}
        self.assertEqual(copied(2, dict(server, last_item="t1/i2")), ["t1/i1", "t1/i2", "t1/status"])
        self.assertEqual(copied(1, dict(server, last_item="t1/i1")), ["t1/i1"])
        self.assertEqual(copied(0, dict(server, last_item="")), [])
        everything = ["t1/i1", "t1/i2", "t1/status", "t2/i3"]
        self.assertEqual(copied(None, dict(server, last_item="t1/i1")), everything)
        self.assertEqual(copied(2, {"codex_reading": "jsonl"}), everything)
        self.assertEqual(copied(2, {}), everything)


class Recovery(unittest.TestCase):
    def test_3_3_0_journal_is_applied(self):
        """R47: a journal left by 3.3.0, named only by the id and without the source, is applied after the upgrade. A
        run that stopped after document 3 gets the items, the handoff, the index and only 1 completion."""
        scene = Scene(self)
        scene.check()
        n = last(scene)
        response = relevant(n, items=[pending_item()])
        with N.folder_lock(scene.doc):
            N.write_document_3(scene.folder(), CODE, response, 1, n, N.reserve_items(scene.doc, CODE, response))
        old_one = N.subfolder("journals") / ("%s-M1-M%d.json" % (N.safe_name(CONVERSATION), n))
        old_one.write_text(
            json.dumps(
                {
                    "response": response,
                    "map": N.reserve_items(scene.doc, CODE, response),
                    "models": {"m1": 3},
                    "executable": "simulated",
                    "attempts": "",
                }
            ),
            encoding="utf-8",
        )
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 0)
        self.assertIn("### PD1-" + CODE, (scene.doc / N.T["d6"]).read_text(encoding="utf-8"))
        self.assertTrue((scene.folder() / N.T["d7"]).is_file())
        self.assertTrue((scene.doc / N.T["d1"]).is_file())
        self.assertEqual(len(completions(scene)), 1)
        self.assertEqual(list((scene.data / "journals").iterdir()), [])

    def test_journal_source_by_anchors_and_physical_folder(self):
        """C05 and R47: the journal keeps the records of the 1st and last message of the range. With another
        conversation at the same path, the anchors do not match, and the journal is removed without being applied.
        With the same folder written another way in the state, the journal counts."""
        scene = Scene(self)
        scene.check()
        n = last(scene)
        with (
            mock.patch.object(N, "write_items", side_effect=KeyboardInterrupt),
            writer(relevant(n, items=[pending_item()])),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        journal = next((scene.data / "journals").iterdir())
        value = json.loads(journal.read_text(encoding="utf-8"))
        messages = N.Document2(scene.folder() / N.T["d2"]).messages()
        self.assertEqual(value["anchors"], [messages[0]["first"], messages[-1]["last"]])
        ctx = N.Context(scene.state(), "request", scene.config)
        self.assertFalse(
            N.this_conversation_journal(ctx, scene.folder(), dict(value, anchors=["other", "registro"]), 1, n)
        )
        uppercase = scene.project.with_name(scene.project.name.upper())
        if uppercase.exists() and os.path.samefile(str(uppercase), str(scene.project)):
            other = dict(value, project=str(uppercase / N.DOC_FOLDER))
            self.assertNotEqual(other["project"], value["project"])
            self.assertTrue(N.this_conversation_journal(ctx, scene.folder(), other, 1, n))
        self.assertFalse(
            N.this_conversation_journal(ctx, scene.folder(), dict(value, project=str(scene.root / "other")), 1, n)
        )
        # The recovery applies this conversation's journal and completes the run.
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 0)
        self.assertIn("### PD1-" + CODE, (scene.doc / N.T["d6"]).read_text(encoding="utf-8"))

    def test_applied_change_is_not_redone_on_recovery(self):
        """R47: the run closes PD1 and stops before the handoff. Another run reopens PD1. The recovery redoes what was
        missing and does not close PD1 again, because the change only applies to an item still in its previous
        status."""
        scene = Scene(self)
        scene.check()
        open_one, closed = N.T["statuses"]["PD"][0], N.T["statuses"]["PD"][1]
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        scene.append(record("n1", "You can close the pending item."))
        n = last(scene) + 1
        change = {"id": "PD1-" + CODE, "status": "%sM%d-%s" % (closed, n, CODE), "source": ["M%d-%s" % (n, CODE)]}
        with (
            mock.patch.object(N, "write_document_7", side_effect=KeyboardInterrupt),
            writer(relevant(n, changes=[change])),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        d6 = scene.doc / N.T["d6"]
        self.assertIn(change["status"], d6.read_text(encoding="utf-8"))
        reopens = {"id": "PD1-" + CODE, "status": open_one, "source": ["M%d-%s" % (n, CODE)]}
        with N.folder_lock(scene.doc):
            N.apply_changes(scene.doc, {"changes": [reopens]}, {})
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 0)
        self.assertNotIn(change["status"], d6.read_text(encoding="utf-8"))
        self.assertIn("M%d-%s" % (n, CODE), (scene.folder() / N.T["d7"]).read_text(encoding="utf-8"))

    def test_stop_between_final_line_and_mark_does_not_duplicate(self):
        """R47: the run stops after writing the final line and before marking the journal. The recovery finds the
        completion in the runs log and does not write another."""
        scene = Scene(self)
        scene.check()
        original = N.mark_journal

        def stops_at_line_marker(journal, **marks):
            if marks.get("logged"):
                raise KeyboardInterrupt
            return original(journal, **marks)

        with (
            mock.patch.object(N, "mark_journal", side_effect=stops_at_line_marker),
            writer(relevant(1)),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        self.assertEqual(len(completions(scene)), 1)
        self.assertTrue(list((scene.data / "journals").iterdir()))
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual((call.call_count, len(completions(scene))), (0, 1))
        self.assertEqual(list((scene.data / "journals").iterdir()), [])

    def test_document_2_of_another_code_and_non_neutral_block(self):
        """R61: the resume only extends the handoff's coverage by a block that is entirely the fixed text of a run
        without new content, with both ends in the conversation's code and without going past the last message. A
        document 2 with another code has no messages from this conversation. A response with relevant content cannot
        use the fixed subject."""
        scene = Scene(self)
        scene.check()
        n = last(scene)
        with writer(relevant(n)):
            N.do_run(scene.state(), "request", scene.config)
        scene.append(record("n1", "Nothing new."))
        with writer(neutral()):
            N.do_run(scene.state(), "request", scene.config)
        up_to_date, behind = N.T["resume_up_to_date"].split("{")[0], N.T["resume_behind"].split("{")[0]

        def status():
            return N.documentation_status(N.folder_conversations(scene.doc)[0], {})

        self.assertTrue(status().startswith(up_to_date))
        d3, d2 = scene.folder() / N.T["d3"], scene.folder() / N.T["d2"]
        text = d3.read_text(encoding="utf-8")
        word = N.T["range_word"]
        tail_text = " %s M%d-%s" % (word, n + 1, CODE)
        for swap in (" %s M%d-deadbeef" % (word, n + 1), " %s M99-%s" % (word, CODE)):
            d3.write_text(text.replace(tail_text, swap), encoding="utf-8")
            self.assertTrue(status().startswith(behind), swap)
        d3.write_text(text.replace(N.T["no_content"], "Decidimos a cor azul do painel."), encoding="utf-8")
        self.assertTrue(status().startswith(behind), "block with the fixed subject and another body")
        d3.write_text(text, encoding="utf-8")
        self.assertTrue(status().startswith(up_to_date))
        d2.write_text(
            d2.read_text(encoding="utf-8").replace("-" + CODE, "-deadbeef").replace("· " + CODE, "· deadbeef"),
            encoding="utf-8",
        )
        self.assertTrue(status().startswith(behind), "document 2 with another code")
        m = {"M1-abcd1234"}
        fake_one = relevant(1)
        fake_one["simplified_conversation"] = "%s%s.**\n\nDecidimos a cor azul. (M1-abcd1234)" % (
            N.T["subject"],
            N.T["no_content_subject"],
        )
        with self.assertRaises(N.FixableResponse):
            N.validate_response(fake_one, m, set(), m)

    def test_self_replacement_and_closing_reason(self):
        """R40: only a replacement cannot cite the item itself. The reason for closing an item that cites the pending
        item counts and is recorded. 2 new decisions with the same text keep only 1 id, and the one that said
        "replaced" by the other starts as current."""
        scene = Scene(self)
        scene.check()
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        scene.append(record("n1", "The pending item was resolved."))
        n = last(scene) + 1
        closed = "%sM%d-%s (PD1-%s resolvida)" % (N.T["statuses"]["PD"][1], n, CODE, CODE)
        change = {"id": "PD1-" + CODE, "status": closed, "source": ["M%d-%s" % (n, CODE)]}
        with mock.patch.object(N, "call_writer", return_value=(relevant(n, changes=[change]), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 1)
        self.assertIn(closed, (scene.doc / N.T["d6"]).read_text(encoding="utf-8"))
        current_one, replaced = N.T["statuses"]["D"][0], N.T["statuses"]["D"][1]
        scene.append(record("n2", "Decidimos usar a cor azul."))
        n += 1
        source = ["M%d-%s" % (n, CODE)]
        decisions = [
            {
                "ref": "N1",
                "kind": "D",
                "text": "Usar a cor azul.",
                "source": source,
                "status": replaced + "N4",
                "recommendation": "",
                "depends_on": "",
            },
            {
                "ref": "N4",
                "kind": "D",
                "text": "Usar a cor azul.",
                "source": source,
                "status": current_one,
                "recommendation": "",
                "depends_on": "",
            },
        ]
        with writer(relevant(n, items=decisions)):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        d4 = (scene.doc / N.T["d4"]).read_text(encoding="utf-8")
        self.assertEqual(d4.count("### D"), 1)
        self.assertIn("- %s: %s" % (N.T["status"], current_one), d4)
        self.assertNotIn(replaced + "D1-" + CODE, d4)

    def test_folder_swapped_while_waiting_for_lock(self):
        """R03: the conversation folder is replaced by a link while the copy waits for the documentation folder lock.
        The copy checks the folder again with the lock held and does not write document 2 outside the project."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n1", "New message."))
        outside = scene.root / "fora"
        outside.mkdir()
        original, done_one = N.folder_lock, []

        def swap_during_wait(doc_folder):
            lock = original(doc_folder)
            if not done_one:
                done_one.append(1)
                folder = scene.folder()
                folder.rename(folder.with_name(folder.name + ".real"))
                folder.symlink_to(outside, target_is_directory=True)
            return lock

        with mock.patch.object(N, "folder_lock", side_effect=swap_during_wait), writer():
            reason = N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(reason)
        self.assertEqual(list(outside.iterdir()), [])

    def test_cleanup_uses_folder_descriptor(self):
        """C08: the inputs folder is replaced by a link after it is opened. The cleanup removes through the descriptor
        of the folder it opened, and a file with the same name in the folder the link points to stays. Only the name
        the hook gives, `<nanoseconds>-<process>.json`, is cleaned up."""
        scene = Scene(self)
        hook_inputs = scene.data / "inputs"
        hook_inputs.mkdir(exist_ok=True)
        old_time = time.time() - 2 * 60 * 60
        name = "%d-%d.json" % (time.time_ns() - 3 * 60 * 60 * 10**9, os.getpid())
        outside = scene.root / "fora"
        outside.mkdir()
        for file in (hook_inputs / name, outside / name, hook_inputs / "123-4.json", hook_inputs / "2026-10.json"):
            file.write_text("{}", encoding="utf-8")
            os.utime(str(file), (old_time, old_time))
        original, done_one = os.listdir, []

        def swap_after_listing(folder):
            names = original(folder)
            if not done_one and not isinstance(folder, (str, bytes, os.PathLike)):
                done_one.append(1)
                hook_inputs.rename(scene.data / "entradas.real")
                hook_inputs.symlink_to(outside, target_is_directory=True)
            return names

        with mock.patch.object(os, "listdir", side_effect=swap_after_listing):
            N.delete_old_inputs()
        self.assertEqual(done_one, [1])
        self.assertTrue((outside / name).exists(), "a limpeza seguiu o link")
        self.assertEqual(
            sorted(p.name for p in (scene.data / "entradas.real").iterdir()), ["123-4.json", "2026-10.json"]
        )

    def test_old_lock_excludes_new(self):
        """C14: a process from the previous version, holding the lock by the old name, excludes the new lock of the same
        conversation and of the same folder, and the new lock also holds the old name."""
        scene = Scene(self)
        locks = N.subfolder("locks")
        old_ones = ["%s-%s" % (kind, N.safe_name(CONVERSATION)) for kind in ("run", "check", "idle")]
        old_ones.append("pasta-" + hashlib.sha256(os.path.realpath(str(scene.doc)).encode("utf-8")).hexdigest())
        new_ones = [
            lambda t=kind: N.conversation_lock(t, "claude-code", CONVERSATION) for kind in ("run", "check", "idle")
        ]
        new_ones.append(lambda: N.folder_lock(scene.doc))
        for old_one, new in zip(old_ones, new_ones):
            with self.subTest(lock=old_one.split("-")[0]):
                with (locks / (old_one + ".lock")).open("a+") as file:
                    fcntl.flock(file.fileno(), fcntl.LOCK_EX)
                    lock = new()
                    self.assertFalse(lock.try_acquire())
                    fcntl.flock(file.fileno(), fcntl.LOCK_UN)
                    self.assertTrue(lock.try_acquire())
                    with self.assertRaises(OSError):
                        fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    lock.release()

    def test_locks_of_different_surfaces_coexist(self):
        """C14: the old name is held in shared mode. The same conversation on 2 surfaces, which had the same old name,
        does not exclude itself, and the same conversation on the same surface does."""
        Scene(self)
        first = N.conversation_lock("run", "claude-code", CONVERSATION)
        second = N.conversation_lock("run", "grok-build-terminal", CONVERSATION)
        self.assertTrue(first.try_acquire())
        try:
            self.assertTrue(second.try_acquire(), "the lock of another surface stayed held by the old name")
            self.assertFalse(N.conversation_lock("run", "claude-code", CONVERSATION).try_acquire())
        finally:
            second.release()
            first.release()


class Redaction(unittest.TestCase):
    def setUp(self):
        N.use_language(LANGUAGE)

    def test_json_escapes_in_raw_output(self):
        r"""R23: raw output with an escaped slash (`\/`) does not hide an address's password from redaction, a character
        written as 2 `\uXXXX` escapes stays whole, and an escaped value inside nested JSON is redacted."""
        scene = Scene(self)
        state = {"surface": "claude-code", "conversation": CONVERSATION, "code": CODE, "project": str(scene.project)}
        password, key = "S3nh4" + "Fict1c1a", "glpat" + "-" + "z" * 22
        address = json.dumps({"text": "redis://:" + password + "@cache.example.com"}).replace("/", "\\/")
        astral_plane = json.dumps({"message": "a\U0001f600b"})
        nested = json.dumps({"error": json.dumps({"detail": key}).replace("-", "\\u002d")})
        self.assertIn("\\ud83d", astral_plane)
        ctx = N.Context(state, "request", scene.config)
        N.keep_output(ctx, 0, "\n".join((address, astral_plane, nested)), address)
        saved = ctx.raw_output_text.read_text(encoding="utf-8")
        self.assertNotIn(password, saved)
        self.assertNotIn("zzzzzzzz", saved)
        self.assertIn("a\U0001f600b", saved)
        self.assertNotIn(password, N.failure_detail(N.tail(address)))
        self.assertEqual(N.readable_json("\\ud83d sozinha"), "\\ud83d sozinha")

    def test_value_glued_to_marker_and_curly_quotes(self):
        """R23: a quoted value right after the bold marker, a value in curly quotes and a label inside a JSON text are
        removed whole. A bold title that only ends in the field name stays."""
        field, mark = "sen" + "ha:", "**"
        for text in (
            mark + field + mark + '"primeira SEGUNDA" resto',
            mark + field + mark + " “primeira SEGUNDA” resto",
            field + " “primeira SEGUNDA” resto",
            json.dumps({"text": mark + field + mark + ' "primeira SEGUNDA"'}),
            mark + field + mark + "primeira",
        ):
            hidden = N.redact(text)
            self.assertNotIn("SEGUNDA", hidden, text)
            self.assertNotIn("primeira", hidden, text)
        title = mark + "2-Trocar a " + field + mark + " recomendo trocar hoje."
        self.assertEqual(N.redact(title), title)
        self.assertEqual(N.redact(mark + field + mark + "\nlinha seguinte"), mark + field + mark + "\nlinha seguinte")

    def test_marker_before_colon_underscore_and_backticks(self):
        """R23: a label with the marker closed before the colon, a label with double underscores and a value in
        backticks are removed whole. A bold title with other words before the field stays, and the backtick that
        closes the label does not open a value."""
        field, mark = "sen" + "ha", "**"
        for text in (
            mark + field + mark + ': "primeira SEGUNDA" resto',
            mark + field + mark + ' = "primeira SEGUNDA" resto',
            mark + field + mark + ":“primeira SEGUNDA” resto",
            "__" + field + ':__ "primeira SEGUNDA" resto',
            field + ": `primeira SEGUNDA` resto",
            mark + field + ":" + mark + " `primeira SEGUNDA` resto",
            "`" + field + '`: "primeira SEGUNDA" resto',
        ):
            hidden = N.redact(text)
            self.assertNotIn("SEGUNDA", hidden, text)
            self.assertNotIn("primeira", hidden, text)
            self.assertIn("resto", hidden, text)
        title = mark + "Troca de " + field + mark + ": feita ontem"
        self.assertEqual(N.redact(title), title)
        self.assertIn("`other text`", N.redact("`" + field + ":` use the vault and `other text`"))

    def test_output_name_is_not_reused_in_process(self):
        """The output of a run in progress disappears from the folder. Another run of the same process, in the same
        second and with the same code, does not get its name, and the 2 outputs do not mix."""
        scene = Scene(self)
        state = {"surface": "claude-code", "conversation": CONVERSATION, "code": CODE, "project": str(scene.project)}
        fixed_one = N.now()
        with mock.patch.object(N, "now", return_value=fixed_one):
            first = N.Context(state, "request", scene.config)
            N.keep_output(first, 0, "primeira", "")
            first.raw_output_text.unlink()
            second = N.Context(state, "request", scene.config)
            N.keep_output(second, 0, "segunda", "")
            N.keep_output(first, 0, "continuation of the first", "")
        self.assertNotEqual(first.raw_output_text, second.raw_output_text)
        self.assertNotIn("primeira", second.raw_output_text.read_text(encoding="utf-8"))
        self.assertNotIn("segunda", first.raw_output_text.read_text(encoding="utf-8"))

    def test_turn_without_model_is_not_reported(self):
        """R32: in Codex, the model applies to the turn in which it was reported. The next turn, without a model, gets
        the requested model, not reported, in both orders."""
        with_model = [
            {"type": "turn.started", "model": "modelo-a"},
            {"type": "turn.completed", "usage": {"output_tokens": 2}},
        ]
        without = [{"type": "turn.started"}, {"type": "turn.completed", "usage": {"output_tokens": 3}}]
        expected = {"modelo-a": 2, "request": N.T["not_reported"]}
        self.assertEqual(CODEX.event_models(with_model + without, "request"), expected)
        self.assertEqual(CODEX.event_models(without + with_model, "request"), expected)


if __name__ == "__main__":
    unittest.main()
