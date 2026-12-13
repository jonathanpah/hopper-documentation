"""Regression tests for the fixes in 3.3.0, in-process, with the Claude Code copy case and the writer replaced by a
function. Some fixes are covered by the acceptance tests instead, and fixes completed in later versions are tested in
`test_regressions_3_3_1.py` and the files after it. Standard library only, Python 3.9."""

import errno
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from load import CASES, CLAUDE, DATA, LANGUAGE, N

CONVERSATION = "3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05"
CODE = "3f9c2a71"
PROGRAM = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"
INFO = {"models": {"claude-sonnet-5-5": 10}, "executable": "simulated", "attempts": ""}


def neutral():
    """A valid response without new content, in the test language."""
    return {
        "nothing_relevant": True,
        "summary": "No new content",
        "simplified_conversation": "",
        "new_items": [],
        "changes": [],
        "handoff": {k: "No change." for k in N.HANDOFF_SCHEMA},
    }


def record(uuid, text, timestamp="2026-03-14T15:20:00.000Z", kind="user", session=CONVERSATION, **extra):
    content = text if kind == "user" else [{"type": "text", "text": text}]
    return dict(
        {
            "type": kind,
            "uuid": uuid,
            "sessionId": session,
            "timestamp": timestamp,
            "message": {"role": kind, "content": content},
        },
        **extra,
    )


def request(uuid, command='python3 "%s" request' % PROGRAM, **extra):
    return dict(
        {
            "type": "assistant",
            "uuid": uuid,
            "sessionId": CONVERSATION,
            "timestamp": "2026-03-14T15:21:00.000Z",
            "message": {
                "role": "assistant",
                "content": [{"type": "tool_use", "id": "t-" + uuid, "name": "Bash", "input": {"command": command}}],
            },
        },
        **extra,
    )


class Scene:
    """Data folder, project and history of the Claude Code copy case in a temporary folder."""

    def __init__(self, test_case):
        self.root = Path(tempfile.mkdtemp(dir=str(DATA)))
        test_case.addCleanup(shutil.rmtree, str(self.root), True)
        self.data = self.root / "data"
        self.project = self.root / "project"
        self.project.mkdir()
        os.environ["HOPPER_DOCUMENTATION_DATA"] = str(self.data)
        test_case.addCleanup(os.environ.__setitem__, "HOPPER_DOCUMENTATION_DATA", str(DATA))
        N._DATA.clear()
        test_case.addCleanup(N._DATA.clear)
        N.data()
        (self.data / "config.json").write_text(json.dumps({"language": LANGUAGE}), encoding="utf-8")
        self.history = self.root / (CONVERSATION + ".jsonl")
        text = (CASES / "copy" / "claude-code" / "history.jsonl").read_text(encoding="utf-8")
        self.history.write_text(text.replace("/tmp/projeto-teste", str(self.project)), encoding="utf-8")
        self.config = N.configuration()[0]
        N.use_language(LANGUAGE)

    @property
    def doc(self):
        return self.project / N.DOC_FOLDER

    def hook_input(self, **extra):
        value = {
            "session_id": CONVERSATION,
            "transcript_path": str(self.history),
            "cwd": str(self.project),
            "hook_event_name": "Stop",
        }
        value.update(extra)
        file = self.root / ("input-%d.json" % time.time_ns())
        file.write_text(json.dumps(value), encoding="utf-8")
        return file

    def check(self):
        line = N.new_check_line()
        N.check(str(self.hook_input()), line)
        N.use_language(LANGUAGE)
        return line

    def append(self, *records):
        with self.history.open("a", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def state(self):
        return N.read_state(CONVERSATION, "claude-code")

    def folder(self):
        return N.conversation_folder(self.doc, CODE)

    def runs(self):
        return N.log_lines("runs.jsonl")


def writer(*responses):
    queue = list(responses)
    return mock.patch.object(
        N, "call_writer", side_effect=lambda ctx, hook_input: (queue.pop(0) if queue else neutral(), INFO)
    )


class Request(unittest.TestCase):
    def test_quoted_command_is_not_a_request(self):
        """C09: only a call that runs the program is a request; a quote in `echo`, in a search or in text is not."""
        valid_items = [
            'python3 "%s" request' % PROGRAM,
            "cd /x && python3 %s request" % PROGRAM,
            "bash -lc 'python3 \"%s\" request'" % PROGRAM,
            '"%s" request' % PROGRAM,
            'text(await tools.exec_command({cmd:`python3 "%s" request --conversation abc12345`}))' % PROGRAM,
            'python3 "/Users/user/Meu Drive/s/hopper_documentation.py" request',
        ]
        for command in valid_items:
            self.assertIsNotNone(N.request_code(command), command)
        for command in (
            'echo "exemplo hopper_documentation.py request"',
            'echo "python3 %s request"' % PROGRAM,
            'grep -n "hopper_documentation.py request" x',
            'python3 "%s" requests' % PROGRAM,
        ):
            self.assertIsNone(N.request_code(command), command)

    def test_subagent_chain_is_not_a_request(self):
        scene = Scene(self)
        scene.history.write_text(json.dumps(request("s1", isSidechain=True)) + "\n", encoding="utf-8")
        reading = CLAUDE.read({"history": str(scene.history), "conversation": CONVERSATION}, 0, {})
        self.assertEqual(reading["requests"], [])

    def test_request_stays_in_state_until_the_run(self):
        """R17 and R47: a process interrupted after writing the position does not lose the request."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1"))
        with (
            mock.patch.object(N, "decide_and_run", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            scene.check()
        self.assertEqual(scene.state()["requests_pending"], [[N.call_identifier("t-p1"), ""]])
        with writer():
            line = scene.check()
        self.assertEqual((line["request"], line["run"]), (True, "request"))
        self.assertEqual(scene.state()["requests_pending"], [])

    def test_request_during_initial_copy(self):
        """R12: a check that finds the lock busy leaves the marker, and the one that holds the lock reads again before
        exiting."""
        scene = Scene(self)
        original = N.do_run
        concurrent = []

        def during(state, triggering, config, copy_only=False, **kw):
            if triggering == "start" and not concurrent:
                scene.append(request("p2"))
                another = N.new_check_line()
                N.check(str(scene.hook_input()), another)
                concurrent.append(another["result"])
            return original(state, triggering, config, copy_only, **kw)

        with mock.patch.object(N, "do_run", side_effect=during), writer():
            line = scene.check()
        self.assertEqual(concurrent, [N.V_IN_PROGRESS])
        self.assertTrue(line["request"])
        self.assertIn("request", [r["triggering"] for r in scene.runs()])

    def test_foreign_request_keeps_local_limit(self):
        scene = Scene(self)
        scene.check()
        scene.config["token_limit"] = 1
        state = N.write_state(CONVERSATION, {"pending_tokens": 5000}, "claude-code")
        line = dict(N.new_check_line(), limit=1)
        with mock.patch.object(N, "request_run", return_value=None), writer():
            done_items, local_ones, served = N.decide_and_run(state, ["00000000"], scene.config, line)
        self.assertEqual((done_items, local_ones, line["run"], served), (1, 1, "limit", {"00000000"}))


class Volume(unittest.TestCase):
    def test_message_during_run_stays_pending(self):
        """R11 and C06: settling removes only the volume from the start of the run."""
        scene = Scene(self)
        scene.check()

        def message_arrives(ctx, hook_input):
            N.write_state(
                CONVERSATION,
                lambda current: {"pending_tokens": (current.get("pending_tokens") or 0) + 17},
                "claude-code",
            )
            return neutral(), INFO

        scene.append(record("n1", "New message."))
        with mock.patch.object(N, "call_writer", side_effect=message_arrives):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(scene.state()["pending_tokens"], 17)

    def test_position_follows_synchronous_run(self):
        """R60: after a request with --conversation, the next check does not add again what the run documented."""
        scene = Scene(self)
        scene.check()
        scene.append(record("n2", "Another message."))
        with writer():
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        line = scene.check()
        self.assertEqual((line["estimated_tokens"], line["pending_volume"]), (0, 0))

    def test_invalid_line_and_same_size_rewrite(self):
        scene = Scene(self)
        path = scene.root / "h.jsonl"
        path.write_text('{"a": 1}\n{quebrado}\n{"b": 2}\n', encoding="utf-8")
        reader = N.JsonlReader(str(path), 0)
        list(reader.records())
        self.assertEqual(reader.invalid_ones, 1)
        self.assertIn("1", reader.warning())
        fingerprint = reader.fingerprint()
        path.write_text('{"c": 1}\n{"d": 2}\n{"e": 30}\n', encoding="utf-8")
        self.assertEqual(N.JsonlReader(str(path), reader.position, fingerprint).start, 0)


class Folders(unittest.TestCase):
    def test_link_at_root_shares_the_lock(self):
        scene = Scene(self)
        outside = scene.root / "fora"
        outside.mkdir()
        scene.doc.symlink_to(outside, target_is_directory=True)
        line = scene.check()
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(line["result"], N.V_ERROR)
        self.assertIn(str(scene.doc), line["reason"])
        another = scene.root / "atalho"
        another.symlink_to(scene.project, target_is_directory=True)
        scene.doc.unlink()
        self.assertEqual(N.folder_lock(another / N.DOC_FOLDER).path, N.folder_lock(scene.doc).path)

    def test_third_collision_uses_whole_identifier(self):
        scene = Scene(self)
        codes = []
        for conversation in (
            "3f9c2a71-aa11-4111-aaaa-123456789012",
            "3f9c2a71-bb22-4222-bbbb-123456789012",
            "3f9c2a71-bb22-4333-cccc-123456789012",
        ):
            code, _ = N.compute_code(conversation, scene.doc)
            N.write_state(conversation, {"code": code, "project": str(scene.project), "surface": "claude-code"})
            codes.append(code)
        self.assertEqual(len(set(codes)), 3, codes)

    def test_quoted_header_does_not_move_anchor(self):
        """C11: a header quoted in the conversation, with either keyword of the records comment, is not a message."""
        for keyword in ("registros", "records"):
            with self.subTest(keyword=keyword):
                scene = Scene(self)
                fake = "Exemplo\n## M2-%s · 2099-01-01 00:00 +00:00 · Usuário\n<!-- %s: falso falso -->\n\nCitação" % (
                    CODE,
                    keyword,
                )
                scene.history.write_text(
                    "\n".join(
                        json.dumps(r)
                        for r in (
                            record("a", fake, "2026-01-01T01:10:00Z"),
                            record("b", "Real", "2026-01-01T01:11:00Z"),
                        )
                    )
                    + "\n",
                    encoding="utf-8",
                )
                scene.check()
                messages = N.Document2(scene.folder() / N.T["d2"]).messages()
                self.assertEqual([(m["n"], m["last"]) for m in messages], [(1, "a"), (2, "b")])

    def test_crlf_keeps_bytes(self):
        scene = Scene(self)
        scene.check()
        d2 = scene.folder() / N.T["d2"]
        before = d2.read_bytes().replace(b"\n", b"\r\n")
        d2.write_bytes(before)
        scene.append(record("c1", "After the CRLF."))
        N.do_run(scene.state(), "idle", scene.config, copy_only=True)
        self.assertTrue(d2.read_bytes().startswith(before))
        self.assertEqual(N.Document2(d2).messages()[-1]["last"], "c1")


class Validation(unittest.TestCase):
    def setUp(self):
        N.use_language(LANGUAGE)

    def test_status_source_and_summary(self):
        D = N.T["statuses"]["D"]
        self.assertTrue(N.allowed_status("D", D[2] + "M3-abcd1234"))
        self.assertFalse(N.allowed_status("D", D[2] + "ontem"))
        self.assertTrue(N.allowed_status("D", D[1] + "D2-abcd1234"))
        self.assertTrue(N.allowed_status("PD", N.T["statuses"]["PD"][1] + "M3-abcd1234 (feito)"))
        m = {"M1-abcd1234"}
        item = {
            "ref": "N1",
            "kind": "D",
            "text": "x",
            "source": ["N1"],
            "status": D[0],
            "recommendation": "",
            "depends_on": "",
        }
        response = dict(neutral(), new_items=[item])
        with self.assertRaises(N.FixableResponse):
            N.validate_response(response, m, set(), m)
        item["source"] = ["M1-abcd1234"]
        self.assertEqual(N.validate_response(response, m, set(), m)["new_items"][0]["source"], ["M1-abcd1234"])
        with self.assertRaises(N.FixableResponse):
            N.validate_response(dict(response, summary="M999-abcd1234"), m, set(), m)
        with self.assertRaises(N.FixableResponse):
            N.validate_response(
                dict(neutral(), handoff=dict(neutral()["handoff"], goal="D0-abcd1234")), m, {"D1-abcd1234"}, m
            )

    def test_redaction(self):
        sample = "glpat-" + "z" * 22
        self.assertNotIn(sample, json.dumps(N.redact_values({"a": [sample], "b": {"c": sample}})))
        for text in ("hf_" + "aB" * 17, "npm_" + "xY" * 18):
            self.assertEqual(N.redact(text), N.T["hidden"])
        field, mark = "sen" + "ha:", "**"
        self.assertNotIn("amostra", N.redact(mark + field + mark + " amostra"))
        title = mark + "2-Trocar a " + field + mark + " recomendo trocar hoje."
        self.assertEqual(N.redact(title), title)
        escaped_value = json.dumps({"t": sample}).replace("-", "\\u002d")
        self.assertNotIn("zzzzzzzzzz", N.redact(N.readable_json(escaped_value)))
        self.assertNotIn("glpat", N.failure_detail("x " * 140 + sample, 300))

    def test_json_target_with_carriage_return(self):
        self.assertIn("nota.txt", N.tool_target(json.dumps({"Path": "nota.txt"})))
        self.assertNotIn("\r", N.tool_target({"command": "a\rb"}))

    def test_text_quoting_the_notification_is_kept(self):
        value = CLAUDE.user_message({"message": {"content": "Explain the <task-notification> marker in the file."}})
        self.assertIsNotNone(value)

    def test_timezone_and_configuration(self):
        self.assertIsNone(N.parse_date("2026-12-10 01:00 +25:00"))
        scene = Scene(self)
        (scene.data / "config.json").write_text(json.dumps({"executables": {"other": "/x"}}), encoding="utf-8")
        self.assertEqual(N.configuration()[1], ["executables.other"])


class Records(unittest.TestCase):
    def test_search_without_result_does_not_create_folder(self):
        folder = Path(tempfile.mkdtemp(dir=str(DATA))) / "dados-novos"
        with mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_DATA": str(folder)}):
            N._DATA.clear()
            self.addCleanup(N._DATA.clear)
            N.document_conversation("00000000")
            self.assertFalse(folder.exists())

    def test_raw_output_is_own_and_private(self):
        scene = Scene(self)
        state = {"surface": "claude-code", "conversation": CONVERSATION, "code": CODE, "project": str(scene.project)}
        contexts = [N.Context(state, "request", scene.config) for _ in range(2)]
        for ctx in contexts:
            N.keep_output(ctx, 0, "output", "")
        self.assertNotEqual(contexts[0].raw_output_text, contexts[1].raw_output_text)
        self.assertEqual(oct(contexts[0].raw_output_text.stat().st_mode & 0o777), "0o600")

    def test_hook_without_check_logs_and_deletes_input(self):
        scene = Scene(self)
        text = json.dumps({"conversationId": CONVERSATION, "terminationReason": "x", "cwd": str(scene.project)})
        with (
            mock.patch.object(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(text.encode()))),
            mock.patch.object(subprocess, "Popen", side_effect=OSError("sonda")),
            redirect_stdout(io.StringIO()),
            mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_RUN": ""}),
        ):
            self.assertEqual(N.command_hook(None), 0)
        line = N.log_lines("checks.jsonl")[-1]
        self.assertEqual((line["kind"], line["result"]), ("hook", N.V_ERROR))
        self.assertEqual(list((scene.data / "inputs").iterdir()), [])

    def test_hook_date_after_rotation(self):
        scene = Scene(self)
        N.mark_hook("codex")
        (scene.data / "checks.jsonl").write_text("", encoding="utf-8")
        self.assertIn("codex", N.last_hooks())

    def test_lock_error_propagates(self):
        Scene(self)
        lock = N.Lock("test-error")
        with (
            mock.patch.object(N.fcntl, "flock", side_effect=OSError(errno.ENOLCK, "no locks")),
            self.assertRaises(OSError),
        ):
            lock.try_acquire()

    def test_invalid_input_does_not_look_for_idle_conversations(self):
        scene = Scene(self)
        scene.check()
        N.write_state(CONVERSATION, {"activity": time.time() - 4000, "pending_tokens": 300}, "claude-code")
        before = len(scene.runs())
        with mock.patch.dict(os.environ, {}):
            N.command_check(types.SimpleNamespace(hook_input=str(scene.root / "missing.json")))
        self.assertEqual(len(scene.runs()), before)


class Histories(unittest.TestCase):
    def test_history_of_another_session(self):
        scene = Scene(self)
        scene.history.write_text(json.dumps(record("o1", "x", session="other")) + "\n", encoding="utf-8")
        with self.assertRaises(N.HistoryNotFound):
            CLAUDE.read({"history": str(scene.history), "conversation": CONVERSATION}, 0, {})

    def test_identifier_from_first_rollout_line(self):
        scene = Scene(self)
        rollout = scene.root / "rollout.jsonl"
        uuid = "019c0000-0000-7000-8000-0000000000aa"
        rollout.write_text(json.dumps({"type": "session_meta", "payload": {"id": uuid}}) + "\n", encoding="utf-8")
        self.assertEqual(N.rollout_conversation(str(rollout)), uuid)

    def test_same_identifier_in_2_tools(self):
        Scene(self)
        N.write_state("same-id", {"surface": "claude-code", "pending_tokens": 1})
        N.write_state("same-id", {"surface": "codex", "pending_tokens": 42})
        self.assertEqual(N.read_state("same-id", "claude-code")["pending_tokens"], 1)
        self.assertEqual(N.read_state("same-id", "codex")["pending_tokens"], 42)


class Run(unittest.TestCase):
    def test_journal_stays_until_index(self):
        scene = Scene(self)
        scene.check()
        scene.append(record("d1", "One more."))
        original, calls = N.write_document_1, []

        def fail_once(*args):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt
            return original(*args)

        with (
            mock.patch.object(N, "write_document_1", side_effect=fail_once),
            writer(),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(list((scene.data / "journals").iterdir()))
        index = scene.doc / N.T["d1"]
        index.unlink()
        with writer():
            N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(index.exists())
        self.assertEqual(list((scene.data / "journals").iterdir()), [])

    def test_resume_with_nothing_relevant_and_wrong_code(self):
        scene = Scene(self)
        scene.check()
        with writer():
            N.do_run(scene.state(), "request", scene.config)
        scene.append(record("r1", "Nada relevante aqui."))
        with writer():
            N.do_run(scene.state(), "request", scene.config)
        conversation = N.folder_conversations(scene.doc)[0]
        self.assertTrue(N.documentation_status(conversation, {}).startswith(N.T["resume_up_to_date"].split("{")[0]))
        conversation["d7"] = conversation["d7"].replace("-" + CODE, "-deadbeef")
        self.assertTrue(N.documentation_status(conversation, {}).startswith(N.T["resume_behind"].split("{")[0]))

    def test_failure_in_later_part_reports_progress(self):
        scene = Scene(self)
        scene.check()
        scene.append(*[record("q%d" % i, "Long message %d " % i + "x" * 300) for i in range(3)])
        with mock.patch.object(N, "PART_LIMIT", 400), writer(neutral(), {}, {}):
            reason = N.do_run(scene.state(), "request", scene.config)
        self.assertTrue(reason)
        failure = [r for r in scene.runs() if r["result"] == N.T["res_failed"]][-1]
        self.assertTrue(any(N.T["note_partial"].split("{")[0] in o for o in failure["notes"]), failure)

    def test_reread_updates_activity(self):
        scene = Scene(self)
        scene.check()
        N.write_state(CONVERSATION, {"activity": 1.0}, "claude-code")
        scene.append(request("a1"))

        moments = []

        def write_other_request(*args, **kw):
            if not moments:
                # The time of the 1st read has passed: from here on, only the reread records an activity.
                time.sleep(0.02)
                moments.append(time.time())
                scene.append(request("a2"))
            return neutral(), INFO

        with mock.patch.object(N, "call_writer", side_effect=write_other_request):
            scene.check()
        self.assertGreaterEqual(scene.state()["activity"], moments[0])


class Adapters(unittest.TestCase):
    def test_editor_database_that_disappears_and_returns(self):
        scene = Scene(self)
        grok = N.load_adapter("grok-build-editor")
        history = scene.root / "editor.jsonl"
        history.write_text(
            json.dumps({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}}) + "\n",
            encoding="utf-8",
        )
        ident = {"surface": "grok-build-editor", "conversation": "no-database", "history": str(history)}
        reading = grok.read(ident, {"jsonl": 0, "database": 7}, {})
        self.assertIsNone(reading["position"]["database"], "the position of the database that disappeared is forgotten")
        self.assertEqual(
            (reading["position"]["read_from"], reading["characters"]),
            ("jsonl", 2),
            "without the database, the volume moves to the JSONL",
        )

    def test_relative_data_folder_becomes_absolute(self):
        with mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_DATA": "relativa/dados"}):
            self.assertTrue(N.data_folder().is_absolute())

    def test_duration_includes_startup(self):
        """R06: the duration the hook records, measured from outside the process, fits in the whole process time and
        exceeds the time the program takes after loading, because it adds Python's startup."""
        scene = Scene(self)
        program = Path(N.__file__)
        environment = dict(os.environ, HOPPER_DOCUMENTATION_DATA=str(scene.data), HOPPER_DOCUMENTATION_RUN="")
        start = time.monotonic()
        subprocess.run([sys.executable, str(program), "hook"], input=b"{}", env=environment, check=True)
        total = (time.monotonic() - start) * 1000
        line = [l for l in N.log_lines("checks.jsonl") if l["kind"] == "hook"][-1]
        self.assertGreater(line["duration_ms"], 0)
        self.assertLessEqual(line["duration_ms"], total + 1)
        # Inside the same process, the startup part makes the duration longer than the time since the 1st instruction.
        self.assertGreater(N.STARTUP, 0)
        self.assertGreaterEqual(N.duration_ms(), int((time.monotonic() - N.START) * 1000))


if __name__ == "__main__":
    unittest.main()
