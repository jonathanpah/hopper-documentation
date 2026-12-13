"""Unit tests for the Grok Build adapter. They check the 2 readers beyond the copy cases (the tool's context, the
compaction summary, a rebuilt database, an old position, an image with only `[Image]`, a turn end with another
error), the R28 times, the `grok -p` writer and the R17 reread during a run. Standard library only, Python 3.9."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from load import CASES, HARNESS, LANGUAGE, N, PACKAGE

GROK = N.load_adapter("grok-build-terminal")
REQUEST = 'python3 "/x/skills/hopper-documentation/scripts/hopper_documentation.py" request'
CONVERSATION = "5b1c2d3e-0000-4000-8000-00000000000a"


def user(text, **extra):
    return dict(
        {
            "role": "user",
            "content": [{"type": "text", "text": text}],
            "providerOptions": {"cursor": {"requestId": "r"}},
        },
        **extra,
    )


def assistant(*blocks):
    return {"role": "assistant", "content": list(blocks)}


def database(path, *values):
    """SQLite in the terminal format: cursorDiskKV with JSON as text or bytes, and binary blobs."""
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE IF NOT EXISTS cursorDiskKV (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")
    for n, value in enumerate(values):
        data = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode("utf-8")
        conn.execute(
            "INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)", ("agentKv:blob:%d-%d" % (n, len(data)), data)
        )
    conn.commit()
    conn.close()
    return path


class Ctx:
    def __init__(self, surface, history, state=None):
        self.surface, self.history, self.state, self.author = surface, str(history), state or {}, "Grok"
        self.observations = []


class Terminal(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="grok-terminal-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)
        self.path = self.folder / "session.sqlite"

    def ident(self):
        return {"surface": "grok-build-terminal", "history": str(self.path), "conversation": CONVERSATION}

    def test_context_summary_and_blobs_are_left_out(self):
        """R25 and volume rule: the tool's context message and the compaction summary stay out of document 2 and of the
        turn count; binary blobs do not count as lines; the image and the `<image_files>` list of the same image
        become 1 fixed text; the reasoning stays out."""
        context = {
            "role": "user",
            "content": "tool instructions",
            "providerOptions": {"cursor": {"requestContextCompleteness": {"rules": True}}},
        }
        summary = user("[Previous conversation summary]\nsummary of the previous conversation")
        real = {
            "role": "user",
            "providerOptions": {"cursor": {"requestId": "r1"}},
            "content": [
                {"type": "image", "image": {"hex": "00"}, "mimeType": "image/png"},
                {
                    "type": "text",
                    "text": "<image_files>\nThe following images were provided:\n1. /tmp/a.png\n\nThese files "
                    "can be read.\n</image_files>",
                },
                {"type": "text", "text": "<timestamp>now</timestamp>\n<user_query>\nHello\n</user_query>"},
            ],
        }
        response = assistant(
            {"type": "reasoning", "text": "thinking"},
            {"type": "text", "text": "Done."},
            {"type": "tool-call", "toolName": "Shell", "args": {"command": REQUEST, "description": "Run"}},
        )
        result = {"role": "tool", "content": [{"type": "tool-result", "toolName": "Shell", "result": "ok"}]}
        database(
            self.path,
            {"role": "system", "content": "system"},
            context,
            b"\x00\xffblob",
            summary,
            real,
            response,
            b"\x01\x02",
            result,
        )
        reading = GROK.read(self.ident(), 0, {})
        self.assertEqual(
            (reading["lines"], reading["position"], reading["requests"], reading["reason"]), (6, 8, [""], "")
        )
        self.assertEqual((reading["time_from"], reading["time_to"]), (0, 8))
        ctx = Ctx("grok-build-terminal", self.path, {"read_times": [[8, "2026-12-09T10:00:00+00:00"]]})
        messages = GROK.copy_messages_list(GROK.copy_records(ctx), ctx)
        self.assertEqual(
            [(m["author"], m["text"], m["first"], m["last"], m["time"]) for m in messages],
            [
                (N.T["authors"]["user"], "Hello\n\n" + N.T["image"], "5", "5", "2026-12-09T10:00:00+00:00"),
                ("Grok", "Done.\n\n" + N.T["tool"] + "Shell · Run", "6", "6", "2026-12-09T10:00:00+00:00"),
            ],
        )
        self.assertEqual(GROK.read(self.ident(), 8, {})["lines"], 0, "R13: the 2nd firing finds no new lines")
        database(self.path, b"\x03blob written on close")
        self.assertEqual(GROK.read(self.ident(), 8, {})["lines"], 0, "R13: blob written on close")

    def test_rebuilt_database_restarts_from_start(self):
        """R09 edge case: the largest rowid smaller than the saved position restarts the read from the beginning."""
        database(self.path, user("<user_query>\nA\n</user_query>"), assistant({"type": "text", "text": "B"}))
        reading = GROK.read(self.ident(), 500, {})
        self.assertEqual((reading["lines"], reading["position"], reading["time_from"]), (2, 2, 0))

    def test_format_and_missing_history(self):
        """C13 and R14: without the table, with a file that is not SQLite or with JSON objects without `role`, the
        format is not recognized; without the file, the history does not exist."""
        with self.assertRaises(N.HistoryNotFound):
            GROK.read(self.ident(), 0, {})
        self.path.write_bytes(b"text that is not sqlite\n" * 10)
        with self.assertRaises(N.UnrecognizedFormat):
            GROK.read(self.ident(), 0, {})
        self.path.unlink()
        conn = sqlite3.connect(str(self.path))
        conn.execute("CREATE TABLE other (value TEXT)")
        conn.commit()
        conn.close()
        with self.assertRaises(N.UnrecognizedFormat):
            GROK.read(self.ident(), 0, {})
        self.path.unlink()
        database(self.path, {"speaker": "user", "text": "x"})
        with self.assertRaises(N.UnrecognizedFormat):
            GROK.read(self.ident(), 0, {})

    def test_late_read_goes_to_reason(self):
        """R28 edge case: 2 user messages in the new part show that the hook of one turn did not run. A read that
        restarts from the beginning, with a rebuilt database, is not a lost turn."""
        database(
            self.path,
            user("<user_query>\nA\n</user_query>"),
            assistant({"type": "text", "text": "B"}),
            user("<user_query>\nC\n</user_query>"),
        )
        self.assertEqual(GROK.read(self.ident(), 0, {})["reason"], N.T["reason_late_read"])
        self.assertEqual(GROK.read(self.ident(), 2, {})["reason"], "")
        redone_one = GROK.read(self.ident(), 50, {})
        self.assertEqual((redone_one["time_from"], redone_one["lines"], redone_one["reason"]), (0, 3, ""))

    def test_reshaped_messages_do_not_advance_silently(self):
        """C13 and R14: a database with only binary values, without any message, has an unrecognized format; new binary
        blobs in a database with messages stay out of the count, including the 32-byte hash that starts like gzip
        (`1f 8b`), like the editor's `agentHost:*` rows."""
        database(self.path, b"\x0a\x20" + b"x" * 40, b"\x0a\x21" + b"y" * 40)
        with self.assertRaises(N.UnrecognizedFormat):
            GROK.read(self.ident(), 0, {})
        self.path.unlink()
        database(self.path, user("<user_query>\nA\n</user_query>"), b"\x0a\x20blob")
        self.assertEqual(GROK.read(self.ident(), 1, {})["lines"], 0)
        database(self.path, b"\x1f\x8b" + bytes(range(30)), user("<user_query>\nB\n</user_query>"))
        reading = GROK.read(self.ident(), 2, {})
        self.assertEqual((reading["lines"], reading["position"]), (1, 4))

    def test_locked_database_is_not_a_format_error(self):
        """C13: a database locked by another process is not an unknown format; the check writes `error` with the reason,
        does not move the position and does not add volume, and the copy fails with the same reason."""
        database(self.path, user("<user_query>\nA\n</user_query>"))
        lock = sqlite3.connect(str(self.path), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        self.addCleanup(lock.close)
        with self.assertRaises(N.HistoryBusy):
            GROK.read(self.ident(), 0, {})
        with self.assertRaises(N.HistoryBusy):
            GROK.copy_records(Ctx("grok-build-terminal", self.path))
        ctx = Ctx("grok-build-terminal", self.path)
        ctx.adapter = GROK
        with self.assertRaises(N.Failure) as error:
            N.copy_messages(ctx)
        self.assertEqual(str(error.exception), N.T["reason_busy"])

    def test_check_with_locked_database_logs_error_and_joins_reasons(self):
        """A check with a locked database writes `error`, joins the lock reason to the configuration reasons and does
        not change the state."""

        class Locked:
            def read(self, ident, position, state):
                raise N.HistoryBusy("database is locked")

        line = {"reason": "configuration reason", "date": N.iso(N.now())}
        ident = {
            "conversation": "7a6b5c4d-0000-4000-8000-0000000000aa",
            "history": "",
            "project": str(self.folder),
            "surface": "grok-build-terminal",
            "cwd": "",
        }
        N.process_lines(ident, Locked(), {}, line)
        self.assertEqual((line["result"], line["reason"]), (N.V_ERROR, "configuration reason; " + N.T["reason_busy"]))
        self.assertEqual(N.read_state(ident["conversation"]).get("position"), None)

    def test_unknown_block_counts_as_text(self):
        """R09 edge case: a block of a type the reader does not know counts its texts as text, never 0."""
        database(self.path, {"role": "user", "content": [{"type": "file", "data": "a" * 100, "name": "b.pdf"}]})
        self.assertEqual(GROK.read(self.ident(), 0, {})["characters"], 105)

    def test_summary_after_markers_is_left_out(self):
        """R25: the compaction summary after `<timestamp>` or `<system_reminder>` in the same block stays out."""
        for text in (
            "<timestamp>t</timestamp>\n[Previous conversation summary]\nresumo",
            "<system_reminder>r</system_reminder>\n\n[Previous conversation summary] resumo",
        ):
            self.assertEqual(GROK.user_text([{"type": "text", "text": text}]), "")

    def test_refused_request_does_not_count(self):
        """C09: a request call whose result carries `isError` and the user's refusal does not count; one that failed for
        another reason counts."""

        def result(call, text):
            return {
                "role": "tool",
                "content": [{"type": "tool-result", "toolCallId": call, "toolName": "Shell", "result": text}],
                "providerOptions": {
                    "cursor": {
                        "highLevelToolCallResult": {"isError": True, "output": {"error": {"errorMessage": text}}}
                    }
                },
            }

        database(
            self.path,
            user("<user_query>\nA\n</user_query>"),
            assistant({"type": "tool-call", "toolCallId": "c1", "toolName": "Shell", "args": {"command": REQUEST}}),
            result("c1", "Tool call rejected by user."),
            assistant({"type": "tool-call", "toolCallId": "c2", "toolName": "Shell", "args": {"command": REQUEST}}),
            result("c2", "python3: can't open file"),
            assistant({"type": "tool-call", "toolCallId": "c3", "toolName": "Shell", "args": {"command": REQUEST}}),
            {
                "role": "tool",
                "content": [
                    {
                        "type": "tool-result",
                        "toolCallId": "c3",
                        "toolName": "Shell",
                        "result": "Request recorded. (the call was not rejected by user)",
                    }
                ],
            },
        )
        self.assertEqual(GROK.read(self.ident(), 0, {})["requests"], ["", ""])
        self.assertEqual(GROK.read(self.ident(), 3, {})["requests"], ["", ""])


class Editor(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="grok-editor-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)
        self.jsonl = self.folder / "conversation.jsonl"
        home = self.folder / "home"
        self.database = home / ".grok" / "agent-host-daemon" / "sessions" / CONVERSATION / "session.sqlite"
        old = os.environ.get("HOME")
        os.environ["HOME"] = str(home)
        self.addCleanup(lambda: os.environ.__setitem__("HOME", old) if old else os.environ.pop("HOME", None))

    def ident(self):
        return {"surface": "grok-build-editor", "history": str(self.jsonl), "conversation": CONVERSATION}

    def write(self, *lines, mode="w"):
        with self.jsonl.open(mode, encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")

    def test_volume_from_database_with_2_positions_and_from_jsonl_without_it(self):
        """C06 and C13: with the editor database, the volume comes from it, and the state keeps the 2 positions and how
        far the JSONL already had its volume counted by the database; without the database, it comes from the JSONL.
        An old whole-number position applies to the JSONL."""
        line = {"role": "user", "message": {"content": [{"type": "text", "text": "<user_query>\nOi\n</user_query>"}]}}
        self.write(line)
        without_database = GROK.read(self.ident(), 0, {})
        self.assertEqual(
            (without_database["characters"], without_database["position"]["database"]),
            (len(line["message"]["content"][0]["text"]), None),
        )
        self.database.parent.mkdir(parents=True)
        database(self.database, user("12345"), assistant({"type": "text", "text": "678"}))
        with_database = GROK.read(self.ident(), 0, {})
        end = self.jsonl.stat().st_size
        self.assertEqual(
            (with_database["characters"], with_database["position"]), (8, {"jsonl": end, "database": 2, "counted": end})
        )
        self.write({"role": "assistant", "message": {"content": [{"type": "text", "text": "Resposta"}]}}, mode="a")
        database(self.database, assistant({"type": "text", "text": "abcd"}))
        next_one = GROK.read(self.ident(), with_database["position"], {})
        self.assertEqual((next_one["lines"], next_one["characters"], next_one["position"]["database"]), (1, 4, 3))
        old = GROK.read(self.ident(), with_database["position"]["jsonl"], {})
        self.assertEqual((old["lines"], old["time_from"]), (1, with_database["position"]["jsonl"]))

    def test_database_that_appears_later_is_not_used(self):
        """C13: the volume source is chosen on the conversation's 1st read. A database that appears after checks through
        the JSONL is not used, and the conversation goes on through the JSONL: nothing is added again, and text the
        database had ahead counts when it reaches the JSONL. A block of unknown type counts as text (R09)."""
        self.write({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        first = GROK.read(self.ident(), 0, {})
        self.assertEqual(
            (first["characters"], first["position"]["database"], first["position"].get("read_from")), (2, None, "jsonl")
        )
        self.write({"role": "assistant", "message": {"content": [{"type": "new", "text": "abc"}]}}, mode="a")
        self.database.parent.mkdir(parents=True)
        database(
            self.database,
            user("12345"),
            assistant({"type": "text", "text": "678"}),
            assistant({"type": "text", "text": "abcd"}),
        )
        second = GROK.read(self.ident(), first["position"], {})
        self.assertEqual(
            (second["characters"], second["position"]["database"], second["position"]["read_from"]), (3, None, "jsonl")
        )
        third = GROK.read(self.ident(), second["position"], {})
        self.assertEqual((third["lines"], third["characters"]), (0, 0))
        self.write({"role": "assistant", "message": {"content": [{"type": "text", "text": "abcd"}]}}, mode="a")
        fourth = GROK.read(self.ident(), third["position"], {})
        self.assertEqual((fourth["characters"], fourth["position"]["read_from"]), (4, "jsonl"))

    def test_database_that_disappears_and_returns_ahead_keeps_volume(self):
        """C13: the database disappears and comes back with 1 text the JSONL does not have yet. The volume stays on the
        JSONL, and the sum of the reads is the conversation's texts, 1 + 4 + 5 = 10, with nothing repeated or lost."""
        self.write({"role": "user", "message": {"content": [{"type": "text", "text": "a"}]}})
        self.database.parent.mkdir(parents=True)
        database(self.database, user("a"))
        readings = [GROK.read(self.ident(), 0, {})]
        self.database.unlink()
        self.write({"role": "assistant", "message": {"content": [{"type": "text", "text": "bbbb"}]}}, mode="a")
        readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        database(
            self.database,
            user("a"),
            assistant({"type": "text", "text": "bbbb"}),
            assistant({"type": "text", "text": "ccccc"}),
        )
        readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        self.write({"role": "assistant", "message": {"content": [{"type": "text", "text": "ccccc"}]}}, mode="a")
        readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        self.assertEqual([l["characters"] for l in readings], [1, 4, 0, 5])
        self.assertEqual(readings[-1]["position"]["read_from"], "jsonl")

    def test_locked_then_missing_database_counts_whole_jsonl(self):
        """C13: the database is locked on the 1st read and disappears before counting. The volume of what the JSONL
        already had goes into the read where the database was missing, 4 + 4 + 4 = 12, and the conversation goes on
        through the JSONL."""
        self.write(*[{"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}} for _ in range(3)])
        self.database.parent.mkdir(parents=True)
        database(self.database, user("abcd"), user("abcd"), user("abcd"))
        lock = sqlite3.connect(str(self.database), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        readings = [GROK.read(self.ident(), 0, {})]
        lock.close()
        self.database.unlink()
        readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        database(self.database, user("abcd"), user("abcd"), user("abcd"))
        for _ in range(2):
            readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        self.assertEqual([l["characters"] for l in readings], [0, 12, 0, 0])
        self.assertEqual(readings[-1]["position"]["read_from"], "jsonl")

    def test_database_locked_after_counting_then_missing_counts_only_the_rest(self):
        """C13: the database counts 1 message, then stays locked while 3 arrive and disappears before counting. The
        volume of the 3 goes into the read where the database was missing, 4 + 4 + 4 = 12, without repeating the 1st."""
        message = {"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}}
        self.write(message)
        self.database.parent.mkdir(parents=True)
        database(self.database, user("abcd"))
        readings = [GROK.read(self.ident(), 0, {})]
        self.write(message, message, message, mode="a")
        database(self.database, user("abcd"), user("abcd"), user("abcd"))
        lock = sqlite3.connect(str(self.database), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        lock.close()
        self.database.unlink()
        for _ in range(2):
            readings.append(GROK.read(self.ident(), readings[-1]["position"], {}))
        self.assertEqual([reading["characters"] for reading in readings], [4, 0, 12, 0])
        self.assertEqual(readings[-1]["position"]["read_from"], "jsonl")

    def test_database_locked_on_first_read_counts_on_next(self):
        """C13: a database locked on the 1st read stays the volume source. Its volume goes to the next read, from the
        start of the database, without counting the JSONL instead."""
        self.write({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        self.database.parent.mkdir(parents=True)
        database(self.database, user("12345"))
        lock = sqlite3.connect(str(self.database), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        locked = GROK.read(self.ident(), 0, {})
        self.assertEqual(
            (locked["characters"], locked["position"]["database"], locked["position"].get("read_from")), (0, 0, None)
        )
        self.assertIn(N.T["reason_busy"], locked["reason"])
        lock.close()
        next_one = GROK.read(self.ident(), locked["position"], {})
        self.assertEqual((next_one["characters"], next_one["position"]["database"]), (5, 1))

    def test_locked_database_with_readable_jsonl(self):
        """C13 and R17: in the editor, the database is only used for volume. When it is locked, the request and the
        JSONL position go on, the database volume waits for the next check, and the reason records the lock."""
        self.write({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        self.database.parent.mkdir(parents=True)
        database(self.database, user("12345"))
        first = GROK.read(self.ident(), 0, {})
        self.write(
            {
                "role": "assistant",
                "message": {"content": [{"type": "tool_use", "name": "Shell", "input": {"command": REQUEST}}]},
            },
            mode="a",
        )
        database(self.database, assistant({"type": "text", "text": "678"}))
        lock = sqlite3.connect(str(self.database), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        locked = GROK.read(self.ident(), first["position"], {})
        self.assertEqual(
            (locked["requests"], locked["lines"], locked["characters"], locked["position"]["database"]),
            ([""], 1, 0, first["position"]["database"]),
        )
        self.assertEqual(locked["position"]["jsonl"], self.jsonl.stat().st_size)
        self.assertIn(N.T["reason_busy"], locked["reason"])
        lock.close()
        next_one = GROK.read(self.ident(), locked["position"], {})
        self.assertEqual((next_one["lines"], next_one["characters"], next_one["reason"]), (0, 3, ""))

    def test_text_content_and_restarting_read(self):
        """Volume rule and R28: text content counts as text, with the `<image_files>` images; a rewritten JSONL, read
        from the start with more than 1 user message, does not mark a late read."""
        text = "Veja\n<image_files>\nAnexos:\n1. /x/a.png\nFim.\n</image_files>"
        self.write({"role": "user", "message": {"content": text}}, {"role": "user", "message": {"content": "Mais"}})
        reading = GROK.read(self.ident(), 0, {})
        self.assertEqual((reading["characters"], reading["images"]), (len(text) + 4, 1))
        late = GROK.read(self.ident(), 0, {})
        self.assertEqual(late["reason"], N.T["reason_late_read"])
        redone = GROK.read(self.ident(), self.jsonl.stat().st_size + 50, {})
        self.assertEqual((redone["time_from"], redone["reason"]), (0, ""))

    def test_marker_only_image_and_turn_end_with_other_error(self):
        """Grok Build copy rules: `[Image]` without `<image_files>` becomes the fixed attached-image text; `turn_ended`
        with another error does not become a message and closes Grok's message; an interruption by the user becomes 1
        Event message (R24)."""
        self.write(
            {
                "role": "user",
                "message": {"content": [{"type": "text", "text": "[Image]\n<user_query>\nVeja\n</user_query>"}]},
            },
            {"role": "assistant", "message": {"content": [{"type": "text", "text": "Um"}]}},
            {"type": "turn_ended", "status": "error", "error": "outro_erro"},
            {
                "role": "assistant",
                "message": {"content": [{"type": "tool_use", "name": "Glob", "input": {"glob_pattern": "*"}}]},
            },
            {"type": "turn_ended", "status": "error", "error": "composer_abort_controller_aborted"},
            {"type": "turn_ended", "status": "success"},
        )
        ctx = Ctx("grok-build-editor", self.jsonl)
        messages = GROK.copy_messages_list(GROK.copy_records(ctx), ctx)
        self.assertEqual(
            [(m["author"], m["text"], m["first"], m["last"]) for m in messages],
            [
                (N.T["authors"]["user"], "Veja\n\n" + N.T["image"], "L1", "L1"),
                ("Grok", "Um", "L2", "L2"),
                ("Grok", N.T["tool"] + "Glob", "L4", "L4"),
                (N.T["authors"]["event"], N.T["interruption"], "L5", "L5"),
            ],
        )

    def test_format_changed_mid_conversation(self):
        """C13: a 1st new record without the editor fields stops the read."""
        self.write({"role": "user", "message": {"content": []}})
        position = GROK.read(self.ident(), 0, {})["position"]
        self.write({"x_role": "assistant"}, mode="a")
        with self.assertRaises(N.UnrecognizedFormat):
            GROK.read(self.ident(), position, {})


class Time(unittest.TestCase):
    def test_read_times_in_state(self):
        """R28 and C06: each check with new lines keeps how far it read and its time; a read from the start restarts the
        list; a reader with a time per line writes nothing."""
        first = N.read_times({}, {"lines": 3, "time_from": 0, "time_to": 100}, "h1")
        self.assertEqual(first, [[100, "h1"]])
        state = {"read_times": first}
        self.assertEqual(
            N.read_times(state, {"lines": 1, "time_from": 100, "time_to": 150}, "h2"), [[100, "h1"], [150, "h2"]]
        )
        self.assertEqual(N.read_times(state, {"lines": 2, "time_from": 0, "time_to": 60}, "h3"), [[60, "h3"]])
        self.assertIsNone(N.read_times(state, {"lines": 0, "time_from": 100, "time_to": 100}, "h4"))
        self.assertIsNone(N.read_times(state, {"lines": 5}, "h5"))
        self.assertEqual(
            N.read_changes(state, {"lines": 1, "time_from": 100, "time_to": 120, "extra": {"x": 1}}, "h6"),
            {"x": 1, "read_times": [[100, "h1"], [120, "h6"]]},
        )

    def test_each_line_time_from_the_check_that_read_it(self):
        """R28: a line gets the time of the 1st check that read it; a line no check read gets the copy time."""
        folder = Path(tempfile.mkdtemp(prefix="grok-hora-"))
        self.addCleanup(shutil.rmtree, str(folder), True)
        jsonl = folder / "c.jsonl"
        lines = [
            json.dumps({"role": "user", "message": {"content": [{"type": "text", "text": t}]}}) + "\n"
            for t in ("um", "dois", "tres")
        ]
        jsonl.write_text("".join(lines), encoding="utf-8")
        end1 = len(lines[0].encode("utf-8"))
        end2 = end1 + len(lines[1].encode("utf-8"))
        ctx = Ctx(
            "grok-build-editor",
            jsonl,
            {"read_times": [[end1, "2026-01-01T10:00:00+00:00"], [end2, "2026-01-01T11:00:00+00:00"]]},
        )
        records = GROK.copy_records(ctx)
        self.assertEqual([(r["_id"], r["_hora"]) for r in records], [("L1", None), ("L2", None), ("L3", None)])
        self.assertEqual(
            [r["_hora_lida"] for r in records][:2], ["2026-01-01T10:00:00+00:00", "2026-01-01T11:00:00+00:00"]
        )
        self.assertTrue(records[2]["_hora_lida"].startswith(N.iso(N.now())[:10]))
        self.assertEqual(ctx.observations, [N.T["reason_copy_time"]], "R28: copy time without recording the fact")
        all_ones = Ctx("grok-build-editor", jsonl, {"read_times": [[end2 + 100, "2026-01-01T10:00:00+00:00"]]})
        GROK.copy_records(all_ones)
        self.assertEqual(all_ones.observations, [], "R28: fact recorded with all lines read")
        sqlite = database(
            folder / "session.sqlite", user("<user_query>\nA\n</user_query>"), assistant({"type": "text", "text": "B"})
        )
        terminal = Ctx("grok-build-terminal", sqlite, {"read_times": [[1, "2026-01-01T10:00:00+00:00"]]})
        times = [r["_hora_lida"] for r in GROK.copy_records(terminal)]
        self.assertEqual(times[0], "2026-01-01T10:00:00+00:00")
        self.assertTrue(times[1].startswith(N.iso(N.now())[:10]))
        self.assertEqual(terminal.observations, [N.T["reason_copy_time"]], "R28: terminal without recording the fact")


class Writer(unittest.TestCase):
    def test_command_environment_and_input(self):
        """C10: the options and the 2 lists of `p2d-final`, the 6 variables and the input with the instruction, the
        schema and the final sentence."""
        argv = GROK.writer_command("/bin/grok", "grok-4.6", "high", "instruction", {"type": "object"}, "/a", "/t")
        self.assertEqual(
            argv[:12],
            [
                "/bin/grok",
                "-p",
                "-m",
                "grok-4.6",
                "--effort",
                "high",
                "--disable-web-search",
                "--no-subagents",
                "--output-format",
                "json",
                "--tools",
                "",
            ],
        )
        self.assertEqual(argv[-2:], ["--permission-mode", "dontAsk"])
        self.assertIn("SendToCall", argv[argv.index("--disallowed-tools") + 1].split(","))
        self.assertEqual(len(argv[argv.index("--disallowed-tools") + 3].split(",")), 15)
        environment = GROK.writer_environment({"PATH": "/bin", "GROK_VOICE_MODE": "1"})
        self.assertEqual([environment[v] for v in GROK.DISABLED_VARIABLES], ["0"] * 6)
        hook_input = GROK.full_input("<new_segment>x</new_segment>", "instruction", {"type": "object"})
        self.assertTrue(
            hook_input.startswith('<instruction>instruction</instruction>\n\n<schema>{"type": "object"}</schema>')
        )
        self.assertTrue(hook_input.endswith("\n\n" + N.T["respond"]))

    def test_grok_output(self):
        """R30: the object that opens `result` counts, with stray closing braces or brackets after it; prose, other
        text, an error in the envelope or a nonzero exit code fail with the reason; the models come from
        `modelUsage`, and the attempts are empty."""

        def envelope(text, **extra):
            return json.dumps(
                dict(
                    {
                        "type": "result",
                        "is_error": False,
                        "result": text,
                        "modelUsage": {"grok-4.6": {"outputTokens": 7}},
                    },
                    **extra,
                )
            )

        response, models, attempts = GROK.parse_output(0, envelope('  {"a": 1}\n}\n] '), "", "", "grok-4.6")
        self.assertEqual((response, models, attempts), ({"a": 1}, {"grok-4.6": 7}, ""))
        for text in ('Here is {"a": 1}', '{"a": 1}\nPronto.', "[1]", "", '{"a": '):
            with self.assertRaises(N.Failure):
                GROK.parse_output(0, envelope(text), "", "", "grok-4.6")
        # A raw U+2028 inside a JSON string does not split the envelope, even with another line before it.
        raw_text = "aviso\n" + json.dumps(
            {"type": "result", "result": '{"a": "x\u2028y"}', "modelUsage": {"grok-4.6": {"outputTokens": 7}}},
            ensure_ascii=False,
        )
        self.assertEqual(GROK.parse_output(0, raw_text, "", "", "grok-4.6")[0], {"a": "x\u2028y"})
        unused = json.dumps({"type": "result", "result": '{"a": 1}'})
        self.assertEqual(GROK.parse_output(0, unused, "", "", "grok-4.6")[1], {"grok-4.6": N.T["not_reported"]})
        without_tokens = json.dumps({"type": "result", "result": '{"a": 1}', "modelUsage": {"grok-4.6": {}}})
        self.assertEqual(GROK.parse_output(0, without_tokens, "", "", "grok-4.6")[1], {"grok-4.6": None})
        error = json.dumps({"type": "error", "message": "Not signed in."})
        for code in (0, 1):
            with self.assertRaises(N.Failure) as failure:
                GROK.parse_output(code, error, "Error: Not signed in.", "", "grok-4.6")
            self.assertIn("Not signed in", str(failure.exception.args[0]))


# Simulated Grok writer: on the 1st call, it writes 1 new message to the history with another request from the same
# conversation, like an answer that arrives during the run (R17).
WRITER = r"""#!/usr/bin/env python3
import json, os, sqlite3, sys, time
sys.stdin.read()
calls = os.environ["WRITER_CALLS"]
n = len(open(calls).read().splitlines()) if os.path.exists(calls) else 0
open(calls, "a").write("call\n")
if n == 0:
    time.sleep(1.1)
    con = sqlite3.connect(os.environ["WRITER_DATABASE"])
    value = {"role": "assistant", "content": [{"type": "tool-call", "toolName": "Shell",
             "args": {"command": os.environ["WRITER_REQUEST"]}}]}
    con.execute("INSERT INTO cursorDiskKV (key, value) VALUES ('new', ?)", (json.dumps(value),))
    con.commit()
    con.close()
ref = "(M1-%s)" % os.environ["WRITER_CODE"]
handoff = {k: "No change. " + ref for k in ("goal", "topics_and_state", "next_step", "decisions_and_authorizations",
                                            "constraints", "findings", "pending_items", "gaps", "how_to_resume")}
response = {"nothing_relevant": True, "summary": "No new content", "simplified_conversation": "", "new_items": [],
            "changes": [], "handoff": handoff}
print(json.dumps({"type": "result", "is_error": False, "result": json.dumps(response),
                  "modelUsage": {"grok-4.6": {"outputTokens": 3}}}))
"""


class NewReadDuring(unittest.TestCase):
    def test_request_written_during_run_keeps_new_read_time(self):
        """R17 and R28: lines read again after the run enter the state with the position and time of that new read,
        which is not earlier than the start of the check, and their request triggers the 2nd run."""
        root = Path(tempfile.mkdtemp(prefix="grok-seguinte-"))
        self.addCleanup(shutil.rmtree, str(root), True)
        data, project, home, bin_ = root / "data", root / "project", root / "home", root / "bin"
        for folder in (data, project, home, bin_):
            folder.mkdir()
        (data / "config.json").write_text(json.dumps({"language": LANGUAGE}), encoding="utf-8")
        history = home / ".grok" / "agent-host" / "sessions" / CONVERSATION / "session.sqlite"
        history.parent.mkdir(parents=True)
        database(
            history,
            user("<user_query>\nRun the request\n</user_query>"),
            assistant({"type": "tool-call", "toolName": "Shell", "args": {"command": REQUEST}}),
            assistant({"type": "text", "text": "Request recorded."}),
        )
        writer = bin_ / "grok"
        writer.write_text(WRITER, encoding="utf-8")
        writer.chmod(0o755)
        hook_input = json.loads((CASES / "hook-inputs" / "grok-build-terminal.json").read_text(encoding="utf-8"))
        hook_input = {
            k: (
                v.replace("{conversation}", CONVERSATION)
                .replace("{project}", str(project))
                .replace("{home}", str(home))
                if isinstance(v, str)
                else v
            )
            for k, v in hook_input.items()
        }
        file = root / "input.json"
        file.write_text(json.dumps(hook_input), encoding="utf-8")
        env = {
            "PATH": str(bin_) + os.pathsep + "/usr/bin:/bin",
            "HOME": str(home),
            "TZ": "UTC",
            "HOPPER_DOCUMENTATION_DATA": str(data),
            "HOPPER_DOCUMENTATION_TIME_SCALE": "0",
            "HOPPER_DOCUMENTATION_PACKAGE": str(PACKAGE),
            "PYTHONDONTWRITEBYTECODE": "1",
            "WRITER_CALLS": str(root / "calls.txt"),
            "WRITER_DATABASE": str(history),
            "WRITER_REQUEST": REQUEST,
            "WRITER_CODE": CONVERSATION[:8],
        }
        r = subprocess.run(
            [sys.executable, str(HARNESS), "check", "--input", str(file)],
            text=True,
            capture_output=True,
            env=env,
            cwd=str(project),
            timeout=120,
        )
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(len((root / "calls.txt").read_text().splitlines()), 2, "R17: 2nd run from the new request")
        line = [json.loads(l) for l in (data / "checks.jsonl").read_text(encoding="utf-8").splitlines()][-1]
        state = json.loads(
            (data / "conversations" / ("grok-build-terminal-%s.json" % CONVERSATION)).read_text(encoding="utf-8")
        )
        self.assertEqual(state["position"], 4)
        self.assertEqual([h[0] for h in state["read_times"]], [3, 4])
        self.assertEqual(state["read_times"][0][1], line["date"])
        self.assertGreater(
            N.parse_date(state["read_times"][1][1]),
            N.parse_date(line["date"]),
            "R28: the line written during the run got the time of the start of the check",
        )


if __name__ == "__main__":
    unittest.main()
