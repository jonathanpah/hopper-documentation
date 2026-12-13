"""Acceptance tests for the hook and the check (R05 to R15 and R59)."""

import json
import os
import signal
import sqlite3
import statistics
import subprocess
import sys
import time
import unittest
from pathlib import Path

from support import (
    MEASURED_ENVIRONMENT,
    CASES,
    CEILING_SECONDS,
    HARNESS,
    LANGUAGE,
    PACKAGE,
    TEXT,
    AcceptanceCase,
    assistant,
    copy_cases,
    volume_cases,
    case_hook_input,
    wait,
    write_json,
    messages,
    inventory,
    json_of,
    reads,
    json_lines,
    records_of,
    without_history_time,
    user,
    expected_volume,
)

RUNNING_AS_ROOT = os.name == "posix" and os.geteuid() == 0
HOOK_CASE_CONVERSATION = "cccc0000-0000-4000-8000-0000000000c5"
# Keys a tool reads in the hook output as a request to block or continue the turn.
TOOL_REQUESTS = ("decision", "continue", "stopReason", "followup_message", "hookSpecificOutput", "reason")

HOOKS = {
    "hooks/claude-code.json": {
        "hooks": {
            "Stop": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "timeout": 10,
                            "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/skills/hopper-documentation/scripts/hopper_documentation.py" hook',
                        }
                    ]
                }
            ]
        }
    },
    "hooks/codex.json": {
        "hooks": {
            "Stop": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "timeout": 10,
                            "command": 'python3 "$HOME/.local/share/hopper-documentation/current/hopper-documentation/skills/'
                            'hopper-documentation/scripts/hopper_documentation.py" hook',
                        }
                    ]
                }
            ]
        }
    },
    "hooks/grok-build-editor.json": {
        "version": 1,
        "hooks": {
            "stop": [
                {
                    "timeout": 10,
                    "command": 'python3 "${CURSOR_PLUGIN_ROOT}/skills/hopper-documentation/scripts/hopper_documentation.py" hook',
                }
            ]
        },
    },
    "hooks.json": {
        "hopper-documentation": {
            "Stop": [
                {
                    "type": "command",
                    "timeout": 10,
                    "command": "python3 skills/hopper-documentation/scripts/hopper_documentation.py hook",
                }
            ]
        }
    },
}
HOOKS.update(MEASURED_ENVIRONMENT.get("hooks", {}))


def has_key(value, key):
    if isinstance(value, dict):
        return key in value or any(has_key(v, key) for v in value.values())
    if isinstance(value, list):
        return any(has_key(v, key) for v in value)
    return False


def requests_in_output(text):
    """Standard output lines that a tool would read as a request to block or continue the turn."""
    matches = []
    for line in (text or "").splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and any(k in value for k in TOOL_REQUESTS):
            matches.append(line)
    return matches


def change_format(sandbox, conversation):
    """Replaces the installed history with one in a format no reader recognizes, keeping the path (R14, R27)."""
    path = conversation.rollout if conversation.surface == "codex" else conversation.history
    if str(path).endswith(".sqlite"):
        os.remove(str(path))
        database = sqlite3.connect(str(path))
        database.execute("create table other (value text)")
        database.execute("insert into other values ('changed format')")
        database.commit()
        database.close()
        return path
    lines = []
    for line in reads(path).splitlines():
        if line.strip():
            lines.append(json.dumps({"x_" + k: v for k, v in json.loads(line).items()}, ensure_ascii=False))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if conversation.surface == "codex":
        write_json(sandbox.codex_history, {"threads": []})
    return path


class Hook(AcceptanceCase):
    def lines(self, kind, sandbox=None, conversation=None):
        return [
            l
            for l in (sandbox or self.sandbox).checks()
            if l.get("kind") == kind and (conversation is None or l.get("conversation") == conversation)
        ]

    def last(self, requirement, sandbox=None, conversation=None):
        """Last check line; fails with the requirement ID when the log has none."""
        lines = self.lines("check", sandbox, conversation)
        self.assertTrue(lines, requirement + ": no check line in the log")
        return lines[-1]

    def test_R05_package_hook_files(self):
        """The 4 hook files of the package have the expected text, with the changes from environment.json: synchronous,
        with a 10 second timeout and no `async`. The Codex one uses the fixed path of the `current` link, because it
        lives in the account's hooks.json (R63)."""
        for file, expected in HOOKS.items():
            path = PACKAGE / file
            self.assertTrue(path.is_file(), "R05: " + file)
            value = json_of(path)
            self.assertEqual(value, expected, "R05: " + file)
            self.assertFalse(has_key(value, "async"), "R05: " + file)

    def test_R06_hook_saves_input_starts_check_and_exits_fast(self):
        """20 hook runs, with a median within 300 ms including Python startup and none above the ceiling (C37), with
        empty output and exit code 0, on a 50 MB history without read permission. The hook writes its own line, and the
        check runs later in a separate process."""
        path = self.sandbox.claude_history(HOOK_CASE_CONVERSATION)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            f.truncate(50 * 1024 * 1024)
        path.chmod(0)
        self.addCleanup(path.chmod, 0o600)
        hook_input = json.dumps(
            case_hook_input("claude-code.json", self.sandbox, conversation=HOOK_CASE_CONVERSATION, history=path)
        )
        durations = []
        for _ in range(20):
            start = time.monotonic()
            r = self.sandbox.hook(hook_input)
            durations.append(time.monotonic() - start)
            self.assertEqual(r.returncode, 0, "R06: " + r.stderr)
            self.assertEqual(r.stdout, "", "R06: the hook wrote to standard output")
        self.assertLessEqual(statistics.median(durations), 0.3, "R06: hook durations in seconds: %r" % durations)
        self.assertLessEqual(max(durations), CEILING_SECONDS, "R06: hook durations in seconds: %r" % durations)
        hook_lines = self.lines("hook", conversation=HOOK_CASE_CONVERSATION)
        self.assertEqual(len(hook_lines), 20, "R06: 1 line per hook run")
        recorded = [l.get("duration_ms", 10**9) for l in hook_lines]
        self.assertLessEqual(statistics.median(recorded), 300, "R06: recorded durations in ms: %r" % recorded)
        self.assertLessEqual(max(recorded), CEILING_SECONDS * 1000, "R06: recorded durations in ms: %r" % recorded)
        for l in hook_lines:
            self.assertEqual(l.get("surface"), "claude-code", "R06")
            self.assertTrue(
                {"date", "kind", "surface", "conversation", "duration_ms", "result", "reason"} <= set(l),
                "R06: fields of the hook line",
            )
        self.assertTrue(
            wait(lambda: self.lines("check", conversation=HOOK_CASE_CONVERSATION), 20),
            "R06: the check in a separate process wrote no line",
        )
        self.assertTrue(
            wait(lambda: len(self.lines("check", conversation=HOOK_CASE_CONVERSATION)) >= 20, 30),
            "R06: not all 20 checks in separate processes finished",
        )
        self.assertEqual(len(self.lines("check", conversation=HOOK_CASE_CONVERSATION)), 20, "R06: 1 check per hook")

    def test_R06_hook_inside_writer(self):
        """Edge cases: with HOPPER_DOCUMENTATION_RUN=1, the hook exits with 0 and writes nothing. Without the variable,
        the check ignores a conversation whose project folder is inside the data folder."""
        c = self.sandbox.install("claude-code")
        self.sandbox.low_limit(1)
        before = inventory(self.sandbox.data)
        r = self.sandbox.hook(c.hook_input(), extra={"HOPPER_DOCUMENTATION_RUN": "1"})
        self.assertEqual((r.returncode, r.stdout), (0, ""), "R06")
        time.sleep(0.5)
        self.assertEqual(inventory(self.sandbox.data), before, "R06: the writer's hook wrote to the data folder")
        sandbox = self.new_environment()
        folder = sandbox.data / "tmp" / "writer-0001"
        folder.mkdir(parents=True)
        path = sandbox.write_claude(
            HOOK_CASE_CONVERSATION, [user("r1", "Writer input.", "2026-03-14T15:00:00.000Z")], project_folder=folder
        )
        sandbox.low_limit(1, folder)
        r = sandbox.check(
            case_hook_input("writer.json", sandbox, conversation=HOOK_CASE_CONVERSATION, history=path),
            responses=[sandbox.neutral()],
        )
        self.assertNotEqual(r.returncode, 2, "R06")
        lines = self.lines("check", sandbox)
        self.assertEqual([l.get("result") for l in lines], ["ignored"], "R06")
        self.assertEqual(sandbox.calls(), [], "R06: the writer's conversation called the writer")
        self.assertFalse(any(Path(sandbox.data).rglob(TEXT["d2"])), "R06: the writer's conversation was documented")

    @unittest.skipIf(RUNNING_AS_ROOT, "the root user can write to a folder without write permission")
    def test_R06_read_only_data_folder(self):
        """Edge case: the hook exits with 0 and empty output, without starting the check."""
        # Control: in another environment, with a writable data folder, the same hook writes the line to the check log.
        # Without the control, the test would pass against a program that does nothing.
        control = self.new_environment()
        control.hook(control.install("claude-code").hook_input())
        self.assertTrue(self.lines("hook", control), "R06: control without the hook line in the log")
        c = self.sandbox.install("claude-code")
        self.sandbox.data.chmod(0o500)
        self.addCleanup(self.sandbox.data.chmod, 0o700)
        r = self.sandbox.hook(c.hook_input())
        self.assertEqual((r.returncode, r.stdout), (0, ""), "R06")
        time.sleep(1)
        self.assertEqual(self.sandbox.calls(), [], "R06")

    def test_R07_check_continues_after_session_ends(self):
        """The process that calls the hook ends together with its process group, and the run writes afterwards."""
        c = self.sandbox.install("claude-code")
        self.sandbox.low_limit(1)
        slow = self.sandbox.object_response({"neutral": LANGUAGE, "wait_seconds": 150}, "slow")
        mark = self.sandbox.root / "sessao-terminou"
        script = (
            "import subprocess, sys, time\n"
            "subprocess.run([sys.executable, %r, 'hook'], input=%r, text=True)\n"
            "open(%r, 'w').write(str(time.time()))\n"
            "time.sleep(60)\n"
        ) % (str(HARNESS), json.dumps(c.hook_input()), str(mark))
        session = subprocess.Popen(
            [sys.executable, "-c", script],
            start_new_session=True,
            env=self.sandbox.environment(responses=[slow]),
            cwd=str(self.sandbox.root),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.sandbox.processes.append(session)
        self.assertTrue(wait(mark.exists, 20), "R07: the hook did not finish")
        os.killpg(session.pid, signal.SIGKILL)
        session_end = time.time()
        self.assertTrue(
            wait(lambda: any(l.get("stage") == "writing" for l in self.sandbox.runs()), 30),
            "R07: the run did not finish after the session ended",
        )
        self.run_finished("R07", conversation=c)
        ends = json_lines(self.sandbox.fake_record / "ends.jsonl")
        self.assertTrue(ends and ends[-1]["end"] > session_end, "R07: the writer finished before the session ended")

    def test_R08_identifies_surface_from_input(self):
        """The valid hook input cases identify the surface from the input table, in the check and in the hook. In
        Codex, the conversation comes from the file name in transcript_path, not from session_id."""
        hook_cases = json_of(CASES / "hook-inputs" / "case.json")
        another = "019c0000-0000-7000-8000-0000000000d8"
        for name in hook_cases["valid"]:
            with self.subTest(hook_input=name):
                sandbox = self.new_environment()
                surface = name[: -len(".json")]
                history = sandbox.root / "missing" / (HOOK_CASE_CONVERSATION + ".jsonl")
                conversation = HOOK_CASE_CONVERSATION
                if surface == "codex":
                    history = sandbox.codex_rollout(another)
                    conversation = another
                hook_input = case_hook_input(name, sandbox, conversation=HOOK_CASE_CONVERSATION, history=history)
                r = sandbox.check(hook_input)
                self.assertNotEqual(r.returncode, 2, "R08")
                lines = self.lines("check", sandbox)
                self.assertEqual(len(lines), 1, "R08: 1 line per check")
                self.assertEqual(lines[0].get("surface"), surface, "R08")
                self.assertEqual(lines[0].get("conversation"), conversation, "R08")
                self.assertEqual(sandbox.hook(hook_input).returncode, 0, "R08")
                hook_lines = self.lines("hook", sandbox)
                self.assertEqual(
                    [(l.get("surface"), l.get("conversation")) for l in hook_lines],
                    [(surface, conversation)],
                    "R08: surface and conversation in the hook line",
                )
                self.assertTrue(
                    wait(lambda: len(self.lines("check", sandbox)) >= 2, 10),
                    "R08: the check started by the hook did not finish",
                )

    def test_R08_unrecognized_input(self):
        """An input that matches no row of the input table writes 1 `unrecognized input` line and nothing else."""
        hook_cases = json_of(CASES / "hook-inputs" / "case.json")
        for name, result in hook_cases["invalid"].items():
            if result != "unrecognized input":
                continue
            with self.subTest(hook_input=name):
                sandbox = self.new_environment()
                c = sandbox.install("claude-code")
                sandbox.low_limit(1)
                outside = [sandbox.hook_inputs, sandbox.data / "checks.jsonl"]
                neutral = sandbox.neutral()
                before = inventory(sandbox.root, outside)
                r = sandbox.check(
                    case_hook_input(name, sandbox, conversation=c.conversation, history=c.history), responses=[neutral]
                )
                self.assertNotEqual(r.returncode, 2, "R08")
                self.assertEqual([l.get("result") for l in sandbox.checks()], [result], "R08")
                self.assertEqual(inventory(sandbox.root, outside), before, "R08: wrote more than the log line")

    def test_R09_volume_of_each_surface(self):
        """The check reads only the new part, adds up the volume by the counting rule and saves the position and the
        pending volume, without calling an AI and without the writer's documents (R58). The cases captured from Grok Build and
        Antigravity, and the Claude Code and Codex volume cases, carry the `request` command in message 5, and the same check performs the
        run (R17)."""
        names = copy_cases() + [n for n in volume_cases() if n not in copy_cases()]
        for name in names:
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                source = c.rollout if c.surface == "codex" else c.history
                expected = c.case.get("volume") or self.case_volume(c, source)
                request = bool(c.case.get("request_in_history"))
                self.success(sandbox.check(c.hook_input(), responses=[sandbox.neutral()] if request else ()), "R09")
                line = self.last("R09", sandbox)
                self.assertEqual(line.get("result"), "ok", "R09")
                for field in ("characters", "images", "estimated_tokens"):
                    self.assertEqual(line.get(field), expected[field], "R09: " + field)
                if request:
                    self.assertIs(line.get("request"), True, "R17: request in the history")
                    self.assertEqual(line.get("run"), "request", "R17")
                else:
                    self.assertEqual(line.get("pending_volume"), expected["estimated_tokens"], "R09")
                    self.assertEqual(sandbox.calls(), [], "R09: the check called the writer")
                    # On the 1st check, the conversation only gets the R58 copy, without the writer's documents.
                    self.assertFalse(c.d(3).exists() or c.d(7).exists(), "R09: the check wrote documents")
                pending = line.get("pending_volume")
                self.success(sandbox.check(c.hook_input()), "R09")
                line = self.last("R09", sandbox)
                self.assertEqual(line.get("result"), "no new lines", "R09: the position was not saved")
                self.assertFalse(line.get("estimated_tokens"), "R09")
                self.assertEqual(line.get("pending_volume"), pending, "R09")

    def case_volume(self, c, source):
        if c.surface == "grok-build-editor" and MEASURED_ENVIRONMENT.get("editor_volume_source") == "database":
            database = c.sandbox.home / ".grok" / "agent-host-daemon" / "sessions" / c.conversation / "session.sqlite"
            return expected_volume(database, "grok-build-editor")
        return expected_volume(source, c.surface)

    def test_R09_new_part_and_rewritten_file(self):
        """The 2nd check adds only the appended lines. When the file is rewritten shorter than the position, the check
        starts over from the beginning (edge case)."""
        c = self.sandbox.install("claude-code")
        self.success(self.sandbox.check(c.hook_input()), "R09")
        first_one = self.last("R09").get("estimated_tokens")
        size = c.history.stat().st_size
        self.sandbox.append_claude(c.conversation, records_of(CASES / "copy" / "claude-code" / "second-run.jsonl"))
        expected = expected_volume(c.history, "claude-code", since=size)
        self.success(self.sandbox.check(c.hook_input()), "R09")
        line = self.last("R09")
        self.assertEqual(line.get("estimated_tokens"), expected["estimated_tokens"], "R09: only the new part")
        self.assertEqual(line.get("pending_volume"), (first_one or 0) + expected["estimated_tokens"], "R09")
        records = records_of(CASES / "copy" / "claude-code" / "history.jsonl")[:2]
        self.sandbox.write_claude(c.conversation, records)
        rewritten = expected_volume(c.history, "claude-code")
        self.success(self.sandbox.check(c.hook_input()), "R09")
        line = self.last("R09")
        self.assertEqual(line.get("estimated_tokens"), rewritten["estimated_tokens"], "R09: file rewritten")

    def test_R09_unknown_image_block_counts_as_text(self):
        """Edge case: an image block the adapter does not recognize counts its characters as text, not as an image, and
        the check does not stop because of the format."""
        text = [{"type": "text", "text": "Veja a figura."}]
        block = {"type": "image_ref", "source": {"kind": "file", "path": "/tmp/projeto-teste/figura.png"}}
        measures = []
        for n, content in enumerate((text, text + [block])):
            sandbox = self.new_environment()
            session = "aaaa0909-0000-4000-8000-00000000000%d" % n
            c = sandbox.claude_conversation(session, [user("u%d" % n, content, "2026-03-14T15:00:00.000Z")])
            self.success(sandbox.check(c.hook_input()), "R09")
            line = self.last("R09", sandbox)
            self.assertEqual(line.get("result"), "ok", "R09: unknown block stopped the check")
            measures.append(line)
        self.assertGreater(
            measures[1].get("characters") or 0,
            measures[0].get("characters") or 0,
            "R09: the characters of the unknown block did not count as text",
        )
        self.assertEqual(
            measures[1].get("images"), measures[0].get("images"), "R09: o bloco desconhecido contou como imagem"
        )

    def test_R09_queued_list_and_unknown_kind_computed_by_hand(self):
        """Edge cases computed by hand, without the reference program. In Claude Code, the `prompt` of a queued command
        written as a list of blocks counts the text of the blocks ("Novo", 4 characters) and each image, and a block
        of unknown type counts its texts ("xxxxxxxxx", 9). In Codex, a message item of unknown type counts its texts
        ("yyyyyyy", 7) and not as an image."""
        sandbox = self.new_environment()
        session = "aaaa0909-0000-4000-8000-0000000000f1"
        queue = {
            "type": "attachment",
            "uuid": "f1",
            "timestamp": "2026-03-14T15:00:00.000Z",
            "attachment": {
                "type": "queued_command",
                "prompt": [{"type": "text", "text": "Novo"}, {"type": "image", "source": {"data": "AAAA"}}],
            },
        }
        unknown = user("f2", [{"type": "image_ref", "source": "xxxxxxxxx"}], "2026-03-14T15:00:01.000Z")
        c = sandbox.claude_conversation(session, [queue, unknown])
        self.success(sandbox.check(c.hook_input()), "R09")
        line = self.last("R09", sandbox)
        self.assertEqual(
            (line.get("characters"), line.get("images"), line.get("estimated_tokens")),
            (13, 1, 5006),
            "R09: Claude Code, 13 characters and 1 image, 13 / 2.2 = 6, plus 5,000",
        )
        reference = expected_volume(c.history, "claude-code")
        self.assertEqual(
            (reference["characters"], reference["images"], reference["estimated_tokens"]),
            (13, 1, 5006),
            "R09: dev/acceptance/volume.py disagrees with the hand count in Claude Code",
        )
        sandbox = self.new_environment()
        conversation = "019c0000-0000-7000-8000-0000000000f2"
        rollout = sandbox.write_rollout(
            sandbox.codex_rollout(conversation),
            conversation,
            [
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": "Oi"}, {"type": "input_audio_ref", "ref": "yyyyyyy"}],
                }
            ],
        )
        self.success(
            sandbox.check(case_hook_input("codex.json", sandbox, conversation=conversation, history=rollout)), "R09"
        )
        line = self.last("R09", sandbox)
        self.assertEqual(
            (line.get("characters"), line.get("images"), line.get("estimated_tokens")),
            (9, 0, 3),
            "R09: Codex, 2 + 7 characters, 9 / 3.5 = 3",
        )
        reference = expected_volume(rollout, "codex")
        self.assertEqual(
            (reference["characters"], reference["images"], reference["estimated_tokens"]),
            (9, 0, 3),
            "R09: dev/acceptance/volume.py disagrees with the hand count in Codex",
        )
        # In the Grok Build editor and in Antigravity, a block or field of unknown type counts its texts ("ABCD", 4
        # characters, 4 / 3.5 = 2), in the reference program as in the plugin.
        folder = Path(sandbox.root) / "desconhecidos"
        folder.mkdir()
        editor = folder / "editor.jsonl"
        editor.write_text(
            json.dumps({"role": "assistant", "message": {"content": [{"type": "novo", "datum": "ABCD"}]}}) + "\n",
            encoding="utf-8",
        )
        antigravity = folder / "antigravity.jsonl"
        antigravity.write_text(
            json.dumps({"type": "GENERIC", "step_index": 1, "content": {"parts": ["ABCD"]}}) + "\n", encoding="utf-8"
        )
        for path, surface in ((editor, "grok-build-editor"), (antigravity, "antigravity")):
            reference = expected_volume(path, surface)
            self.assertEqual(
                (reference["characters"], reference["images"], reference["estimated_tokens"]),
                (4, 0, 2),
                "R09: dev/acceptance/volume.py does not count the unknown type in " + surface,
            )

    def test_R09_reference_reads_database_with_symbols_in_path(self):
        """Edge case of the reference program: the SQLite database in a folder with `#`, `?` and `%` in its name is read
        by its full path, with the hand count ("Oi", 2 characters, 2 / 3.5 = 1)."""
        folder = Path(self.sandbox.root) / "a#b?c%d"
        folder.mkdir()
        database = folder / "session.sqlite"
        conn = sqlite3.connect(str(database))
        conn.execute("CREATE TABLE cursorDiskKV (key TEXT, value BLOB)")
        conn.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", ("m1", json.dumps({"role": "user", "content": "Oi"})))
        conn.commit()
        conn.close()
        reference = expected_volume(database, "grok-build-terminal")
        self.assertEqual((reference["characters"], reference["estimated_tokens"]), (2, 1), "R09: banco com sinais")

    def test_R09_compressed_codex_history(self):
        """Edge case: with a compressed Codex `transcript_path`, the check counts the volume from the records the
        app-server returns (C13), without stopping because of the format."""
        if "codex" not in copy_cases():
            self.fail("R09: Codex copy case missing")
        c = self.sandbox.install("codex")
        c.rollout.write_bytes(b"\x28\xb5\x2f\xfd" + bytes(range(256)) * 4)
        self.success(self.sandbox.check(c.hook_input()), "R09")
        line = self.last("R09")
        self.assertEqual(line.get("result"), "ok", "R09: the compressed file stopped the check")
        readings = [
            l
            for l in self.sandbox.rpc()
            if l.get("method") in ("thread/read", "thread/turns/list", "thread/items/list")
        ]
        self.assertTrue(readings, "R09: the check did not read the records through the app-server")
        self.assertTrue(
            all((l.get("params") or {}).get("threadId") == c.conversation for l in readings),
            "R09: read another conversation through the app-server",
        )
        # Floor from the app-server records (C13): the text of user and AI messages and the attached images, which R09
        # always counts. The 1,028 compressed bytes read as text would give much less than that.
        characters, images = 0, 0
        for turn in json_of(c.case["folder"] / c.case["app_server"])["turns"]:
            for item in turn["items"]:
                if item["type"] == "agentMessage":
                    characters += len(item.get("text", ""))
                elif item["type"] == "userMessage":
                    for block in item.get("content", []):
                        if block.get("type") == "text":
                            characters += len(block["text"])
                        else:
                            images += 1
        floor = -(-characters * 10 // 35) + 5000 * images
        self.assertGreaterEqual(
            line.get("estimated_tokens") or 0, floor, "R09: volume below the text and images the app-server returns"
        )

    def test_R10_50_mb_history_with_1_mb_new(self):
        """With a 50 MB history and 1 MB of new content, the check finishes within 1 second, with the C12 wait set to
        zero, and uses at most 100 MB of memory."""
        text = "synthetic volume record " * 30
        line = lambda n: json.dumps(user("v%07d" % n, text, "2026-03-14T15:00:00.000Z"), ensure_ascii=False)
        path = self.sandbox.write_claude(HOOK_CASE_CONVERSATION, [user("v0", "start", "2026-03-14T15:00:00.000Z")])
        with path.open("a", encoding="utf-8") as f:
            n = 0
            while f.tell() < 50 * 1024 * 1024:
                n += 1
                f.write(line(n) + "\n")
        self.sandbox.configure(token_limit=10**12)
        hook_input = case_hook_input(
            "claude-code.json", self.sandbox, conversation=HOOK_CASE_CONVERSATION, history=path
        )
        self.success(self.sandbox.check(hook_input, scale="0"), "R10")
        new_start = path.stat().st_size
        with path.open("a", encoding="utf-8") as f:
            while f.tell() < new_start + 1024 * 1024:
                n += 1
                f.write(line(n) + "\n")
        meter = (
            "import resource, subprocess, sys, time\n"
            "inicio = time.monotonic()\n"
            "r = subprocess.run(sys.argv[1:])\n"
            "duracao = time.monotonic() - inicio\n"
            "uso = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss\n"
            "print(duracao, uso * (1 if sys.platform == 'darwin' else 1024), r.returncode)\n"
        )
        r = subprocess.run(
            [
                sys.executable,
                "-c",
                meter,
                sys.executable,
                str(HARNESS),
                "check",
                "--input",
                str(self.sandbox.input_file(hook_input)),
            ],
            capture_output=True,
            text=True,
            env=self.sandbox.environment(scale="0"),
            cwd=str(self.sandbox.root),
        )
        duration, memory, code = r.stdout.split()
        self.assertEqual(int(code), 0, "R10: " + r.stderr)
        self.assertLessEqual(float(duration), 1.0, "R10: duration in seconds")
        self.assertLessEqual(int(memory), 100 * 1024 * 1024, "R10: memory in bytes")
        expected = expected_volume(path, "claude-code", since=new_start)
        self.assertEqual(self.last("R10").get("estimated_tokens"), expected["estimated_tokens"], "R10")

    def test_R11_limit_run_resets_volume(self):
        """Above the limit, the check performs the run in the same process, and the pending volume goes back to 0."""
        c = self.sandbox.install("claude-code")
        self.success(self.sandbox.run(c), "R11")
        line = self.last("R11")
        self.assertEqual(line.get("run"), "limit", "R11")
        self.assertEqual(line.get("limit"), 1, "R11: effective limit of the folder")
        self.run_finished("R11", conversation=c)
        size = c.history.stat().st_size
        self.sandbox.append_claude(c.conversation, records_of(CASES / "copy" / "claude-code" / "second-run.jsonl"))
        self.sandbox.configure(token_limit=10**9)
        self.success(self.sandbox.check(c.hook_input()), "R11")
        new_one = expected_volume(c.history, "claude-code", since=size)["estimated_tokens"]
        line = self.last("R11")
        self.assertEqual(
            line.get("pending_volume"), new_one, "R11: the pending volume did not go back to 0 after the run"
        )
        self.assertFalse(line.get("run"), "R11: run below the limit")

    def test_R11_waits_30_minutes_after_a_failure(self):
        """After a failed run, the next run triggered by the limit only starts 30 minutes after the failure, on the C31
        time scale."""
        c = self.sandbox.install("claude-code")
        failure, neutral = self.sandbox.response("failure"), self.sandbox.neutral()
        r = self.sandbox.run(c, responses=[failure, neutral], scale="0.001")
        self.assertNotEqual(r.returncode, 2, "R11")
        self.assertEqual(len(self.sandbox.calls()), 1, "R11")
        self.assertTrue(any(l.get("result") == TEXT["res_failed"] for l in self.sandbox.runs()), "R11")
        self.sandbox.append_claude(
            c.conversation, [user("after-the-failure", "Message right after the failure.", "2026-03-14T15:30:00.000Z")]
        )
        self.sandbox.check(c.hook_input(), responses=[failure, neutral], scale="0.001")
        self.assertEqual(
            len(self.sandbox.calls()), 1, "R11: run triggered by the limit within 30 minutes of the failure"
        )
        time.sleep(2.0)
        self.sandbox.append_claude(
            c.conversation, [user("much-later", "Message 30 minutes later.", "2026-03-14T16:10:00.000Z")]
        )
        self.success(self.sandbox.check(c.hook_input(), responses=[failure, neutral], scale="0.001"), "R11")
        self.assertEqual(len(self.sandbox.calls()), 2, "R11: the run did not come back after 30 minutes")
        self.run_finished("R11", conversation=c)

    def test_R12_one_check_per_conversation(self):
        """While a run is in progress, a new check exits with `in progress` without moving the position, and its lines
        come in later, counted once."""
        c = self.sandbox.install("claude-code")
        self.sandbox.low_limit(1)
        slow = self.sandbox.object_response({"neutral": LANGUAGE, "wait_seconds": 200}, "slow")
        responses = [slow, self.sandbox.neutral()]
        first = self.sandbox.starts_check(c.hook_input(), responses=responses)
        self.assertTrue(wait(lambda: self.sandbox.calls(), 20), "R12: the 1st run did not call the writer")
        self.sandbox.append_claude(c.conversation, records_of(CASES / "copy" / "claude-code" / "second-run.jsonl"))
        r = self.sandbox.check(c.hook_input(), responses=responses)
        self.assertNotEqual(r.returncode, 2, "R12")
        self.assertEqual(self.last("R12").get("result"), "in progress", "R12")
        first.wait(60)
        self.sandbox.check(c.hook_input(), responses=responses)
        total = sum(l.get("estimated_tokens") or 0 for l in self.lines("check", conversation=c.conversation))
        self.assertEqual(
            total, expected_volume(c.history, "claude-code")["estimated_tokens"], "R12: lines lost or counted twice"
        )

    def test_R13_duplicate_triggers(self):
        """2 triggers for the same turn, one after the other or at the same time, neither add the volume twice nor copy
        the same message twice."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                source = c.rollout if c.surface == "codex" else c.history
                processes = [sandbox.starts_check(c.hook_input()) for _ in range(2)]
                for p in processes:
                    p.wait(60)
                    self.assertNotEqual(p.returncode, 2, "R13")
                sandbox.check(c.hook_input())
                lines = self.lines("check", sandbox, c.conversation)
                self.assertEqual(
                    sum(l.get("estimated_tokens") or 0 for l in lines),
                    self.case_volume(c, source)["estimated_tokens"],
                    "R13: volume counted twice",
                )
                self.assertIn(lines[-1].get("result"), ("no new lines", "in progress"), "R13")
                sandbox.low_limit(1)
                for _ in range(2):
                    sandbox.check(c.hook_input(), responses=[sandbox.neutral()])
                text = reads(c.d(2)) if c.d(2).is_file() else ""
                ids = [l for l in text.splitlines() if l.startswith("## M")]
                self.assertTrue(ids, "R13: document 2 missing")
                self.assertEqual(len(ids), len(set(ids)), "R13: message copied twice")
                expected = c.case.get("expected")
                if expected:
                    body = without_history_time(text[text.index("## M1-") :], c.case)
                    self.assertEqual(body, reads(c.case["folder"] / expected.format(language=LANGUAGE)), "R13")

    def test_R14_missing_disabled_or_changed_format_history(self):
        """A history that does not exist, a null `transcript_path` and a format the reader does not recognize. The check
        adds no volume, writes nothing to the documents and logs the reason."""
        hook_cases = json_of(CASES / "hook-inputs" / "case.json")
        for name in ("claude-no-history.json", "claude-session-title.json", "editor-null-history.json"):
            with self.subTest(hook_input=name):
                sandbox = self.new_environment()
                sandbox.low_limit(1)
                r = sandbox.check(
                    case_hook_input(name, sandbox, conversation=HOOK_CASE_CONVERSATION), responses=[sandbox.neutral()]
                )
                self.assertNotEqual(r.returncode, 2, "R14")
                lines = self.lines("check", sandbox)
                self.assertEqual([l.get("result") for l in lines], [hook_cases["invalid"][name]], "R14")
                self.assertFalse(lines[0].get("estimated_tokens"), "R14")
                self.assertFalse(sandbox.doc.exists(), "R14")
                self.assertEqual(sandbox.calls(), [], "R14")
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                change_format(sandbox, c)
                sandbox.low_limit(1)
                r = sandbox.check(c.hook_input(), responses=[sandbox.neutral()])
                self.assertNotEqual(r.returncode, 2, "R14")
                line = self.last("R14", sandbox)
                self.assertEqual(line.get("result"), "history format not recognized", "R14")
                self.assertFalse(line.get("estimated_tokens"), "R14")
                self.assertFalse(sandbox.doc.exists(), "R14: documents written with an unrecognized format")

    def test_R15_never_exits_with_2_or_asks_to_continue(self):
        """The hook and the check, with the hook input cases, empty input, invalid JSON, an interruption at each stage and an
        internal error, never exit with code 2 and never write a request to the tool. The hook only writes to
        standard output in Antigravity, with the Stop `decision` that lets the turn end, and in Codex, with the empty
        JSON object that Stop expects (C03)."""
        hook_cases = json_of(CASES / "hook-inputs" / "case.json")
        names = hook_cases["valid"] + list(hook_cases["invalid"])
        hook_inputs = [
            case_hook_input(n, self.sandbox, conversation=HOOK_CASE_CONVERSATION, history=self.sandbox.root / "h.jsonl")
            for n in names
        ]
        outputs = [{"decision": "stop"} if n == "antigravity.json" else {} if n == "codex.json" else "" for n in names]
        self.assertIn({"decision": "stop"}, outputs, "R15: Antigravity hook input")
        self.assertIn({}, outputs, "R15: Codex hook input")
        hook_inputs += ["", "{", "[]", "null"]
        outputs += ["", "", "", ""]
        for hook_input, output in zip(hook_inputs, outputs):
            r = self.sandbox.hook(hook_input)
            self.assertNotEqual(r.returncode, 2, "R15")
            if output != "":
                self.assertEqual(json.loads(r.stdout), output, "R15: hook output in Antigravity and Codex")
            else:
                self.assertEqual(r.stdout, "", "R15: hook output with input %r" % (hook_input,))
            r = self.sandbox.check(hook_input)
            self.assertNotEqual(r.returncode, 2, "R15")
            self.assertEqual(requests_in_output(r.stdout), [], "R15")
        # Positive assertion: the hook wrote the line of each valid input to the check log.
        self.assertGreaterEqual(
            len(self.lines("hook")), len(hook_cases["valid"]), "R15: the hook did not write the lines to the check log"
        )
        file = self.sandbox.root / "data-in-a-file"
        file.write_text("not a folder\n", encoding="utf-8")
        c = self.sandbox.install("claude-code")
        for extra in ({"HOPPER_DOCUMENTATION_DATA": str(file)},):
            for command in ("hook", "check"):
                r = (
                    self.sandbox.hook(c.hook_input(), extra=extra)
                    if command == "hook"
                    else self.sandbox.check(c.hook_input(), extra=extra)
                )
                self.assertNotEqual(r.returncode, 2, "R15: erro interno em " + command)
                self.assertEqual(requests_in_output(r.stdout), [], "R15")
                if command == "hook":
                    self.assertEqual(r.stdout, "", "R15")
        for stage in ("mid-copy", "after-copy", "after-journal", "mid-write"):
            sandbox = self.new_environment()
            c = sandbox.install("claude-code")
            r = sandbox.run(c, extra={"HOPPER_DOCUMENTATION_INTERRUPT_AT": stage})
            self.assertNotEqual(r.returncode, 2, "R15: interruption " + stage)
            self.assertEqual(requests_in_output(r.stdout), [], "R15")
        time.sleep(1)  # the checks started by the hooks finish before the environment is cleaned up


def stop(sandbox, c, minutes=31):
    """Moves back the time of the last new line in the conversation state (C06), as if it had been idle for `minutes`."""
    path = sandbox.data / "conversations" / ("%s-%s.json" % (c.surface, c.conversation))
    state = json.loads(path.read_text(encoding="utf-8"))
    state["activity"] = time.time() - minutes * 60
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


class IdleConversation(AcceptanceCase):
    def runs_of(self, c):
        return [
            (l.get("triggering"), l.get("stage"), l.get("result"))
            for l in self.sandbox.runs()
            if l.get("conversation") == c.conversation
        ]

    def pending(self, c):
        return json_of(self.sandbox.data / "conversations" / ("%s-%s.json" % (c.surface, c.conversation))).get(
            "pending_tokens"
        )

    def test_R59_idle_conversation_gets_one_run(self):
        """A conversation idle for 30 minutes with pending volume gets 1 run triggered as `idle` during the check of
        another conversation in the account, from another folder. With 5,000 pending tokens or more, the run calls
        the writer and clears the volume. Below that, it only copies document 2, and the volume stays. A conversation
        that is still active stays as it is, and an idle conversation gets no other run without a new line."""
        sandbox = self.sandbox
        large = sandbox.install("claude-code")
        self.success(sandbox.check(large.hook_input()), "R59")
        self.assertGreaterEqual(self.pending(large), 5000, "R59: the Claude Code case does not go over the floor")
        short = sandbox.claude_conversation(
            "cccc5959-0000-4000-8000-000000000059", [user("c1", "Oi.", "2026-03-14T15:00:00.000Z")]
        )
        self.success(sandbox.check(short.hook_input()), "R59")
        sandbox.append_claude(short.conversation, [assistant("c2", "Hello.", "2026-03-14T15:00:05.000Z")])
        self.success(sandbox.check(short.hook_input()), "R59")
        self.assertEqual([m[0] for m in messages(reads(short.d(2)))], [short.M(1)], "R59: copy outside R58")
        third = sandbox.root / "terceiro-projeto"
        third.mkdir()
        another = sandbox.claude_conversation(
            "dddd5959-0000-4000-8000-000000000059",
            [user("d1", "Another conversation.", "2026-03-14T15:00:00.000Z")],
            project_folder=third,
        )
        self.success(sandbox.check(another.hook_input()), "R59")
        self.assertFalse(
            [r for c in (large, short) for r in self.runs_of(c) if r[0] == "idle"],
            "R59: run for a conversation that is still active",
        )
        stop(sandbox, large)
        stop(sandbox, short)
        short_pending = self.pending(short)
        response = sandbox.response(large.case["response"], conversation=large)
        sandbox.append_claude(another.conversation, [user("d2", "Mais uma.", "2026-03-14T15:40:00.000Z")], third)
        self.success(sandbox.check(another.hook_input(), responses=[response]), "R59")
        self.assertEqual(
            self.runs_of(large)[-2:],
            [("idle", "copy", TEXT["res_nothing_new"]), ("idle", "writing", TEXT["res_done"])],
            "R59: run with the writer above the floor",
        )
        self.assertTrue(large.d(7).is_file(), "R59: document 7")
        self.assertEqual(self.pending(large), 0, "R59: volume of the documented conversation")
        self.assertEqual(len(sandbox.calls()), 1, "R59: calls to the writer")
        self.assertEqual(self.runs_of(short)[-1], ("idle", "copy", TEXT["res_done"]), "R59: copy below the floor")
        self.assertEqual([m[0] for m in messages(reads(short.d(2)))], [short.M(1), short.M(2)], "R59: document 2")
        self.assertFalse(short.d(7).exists(), "R59: writer below the floor")
        self.assertEqual(self.pending(short), short_pending, "R59: volume abaixo do piso")
        before = len(sandbox.runs())
        sandbox.append_claude(another.conversation, [user("d3", "Yet another.", "2026-03-14T15:50:00.000Z")], third)
        self.success(sandbox.check(another.hook_input(), responses=[response]), "R59")
        self.assertFalse(
            [l for l in sandbox.runs()[before:] if l.get("triggering") == "idle"],
            "R59: 2nd run for the same idle period",
        )
        self.assertEqual(len(sandbox.calls()), 1, "R59")
        sandbox.append_claude(short.conversation, [user("c3", "Voltei.", "2026-03-14T16:30:00.000Z")])
        self.success(sandbox.check(short.hook_input()), "R59")
        stop(sandbox, short)
        sandbox.append_claude(another.conversation, [user("d4", "De novo.", "2026-03-14T17:10:00.000Z")], third)
        self.success(sandbox.check(another.hook_input()), "R59")
        self.assertEqual(
            self.runs_of(short)[-1],
            ("idle", "copy", TEXT["res_done"]),
            "R59: the idle period after the new line got no run",
        )
        self.assertEqual([m[0] for m in messages(reads(short.d(2)))], [short.M(n) for n in (1, 2, 3)], "R59")


if __name__ == "__main__":
    unittest.main()
