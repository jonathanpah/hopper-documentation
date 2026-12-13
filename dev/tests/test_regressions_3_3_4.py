"""Regression tests for the fixes in 3.3.4. Each test repeats the reproduction of the defect it covers. Standard library
only, Python 3.9."""

import json
import types
import unittest
from unittest import mock

from load import LANGUAGE, N
from test_regressions import CODE, CONVERSATION, INFO, Scene, neutral, writer
from test_regressions_3_3_1 import relevant
from test_regressions_3_3_2 import pending_item, last

CODEX = N.load_adapter("codex")
GROK = N.load_adapter("grok-build-editor")


class Regressions(unittest.TestCase):
    def setUp(self):
        N.use_language(LANGUAGE)

    def test_division_before_comment_is_not_a_request(self):
        """In Codex code, the slash of a division does not open a regular expression. The example with `cmd` inside the
        comment after the division is not a request, and the real call after the division is."""
        call = "python3 /tmp/hopper_documentation.py request --conversation deadbeef"
        for start in (
            "const total={in:8}; const media=total.in / 2; ",
            "let i=1; i++ / 2; ",
            "const m = (a + b) / 2; ",
        ):
            comment = start + '// await tools.exec_command({cmd:"%s"});' % call
            self.assertEqual(CODEX.code_text(comment), "", comment)
            real = start + 'await tools.exec_command({cmd:"%s"});' % call
            self.assertEqual(CODEX.code_text(real), call, real)

    def test_json_escapes_in_raw_output_variants(self):
        """In raw output, quotes and tabs written as Unicode escapes count as quotes and as spaces for redaction. An
        address with only 1 of its slashes escaped, with the colon as a Unicode escape or with an escaped path has
        its credential redacted."""
        field, marker = "sen" + "ha", "MARCADOR" + "x9Z"
        for raw in (
            '{"text":"%s: \\u0022inicio %s\\u0022"}' % (field, marker),
            '{"text":"%s:\\u0009%s"}' % (field, marker),
            '{"text":"%s:\\u000a%s"}' % (field, marker),
            '{"text":"redis:/\\/:%s@cache"}' % marker,
            '{"text":"redis:\\//:%s@cache"}' % marker,
            '{"text":"redis\\u003a\\/\\/:%s@cache"}' % marker,
            '{"text":"https:\\/\\/hooks.slack.com\\/services\\/T0000\\/B0000\\/%s%s"}' % (marker, marker),
        ):
            self.assertNotIn(marker, N.redact(N.readable_json(raw)), raw)

    def test_copy_and_settle_from_same_read(self):
        """C06: another read moves the state forward between the run's read and its write. The run keeps the volume and
        requests in the state, and the copy follows what the state keeps, not what its own read measured. Without
        another read in between, what the run's read reported counts."""
        scene = Scene(self)
        scene.check()
        ctx = N.Context(scene.state(), "request", scene.config)
        N.use_language(LANGUAGE)
        position = scene.state()["position"]
        measure = {
            "position": position,
            "lines": 0,
            "characters": 0,
            "images": 0,
            "requests": [],
            "project": "",
            "extra": {"codex_reading": "app-server", "last_item": "t0/i0"},
        }

        def with_progress(*_):
            N.write_state(
                CONVERSATION,
                {"position": position + 7, "last_item": "t1/i1", "codex_reading": "app-server"},
                "claude-code",
            )
            return measure

        with mock.patch.object(N, "read_new_part", side_effect=with_progress):
            _, limit, _ = N.volume_before_run(ctx)
        self.assertEqual((limit, ctx.read_extra["last_item"]), (position + 7, "t1/i1"))
        with mock.patch.object(N, "read_new_part", return_value=dict(measure, position=position + 7)):
            N.volume_before_run(ctx)
        self.assertEqual(ctx.read_extra["last_item"], "t0/i0")

    def test_turn_end_without_items_is_copied(self):
        """R24: in Codex, a turn interrupted without any item only produces the end-of-turn record. The copy of a run
        that measured no item takes that record, and one that measured an item takes the end-of-turn records right
        after the measured item, but not the item that arrived later."""
        Scene(self)

        def copied(turns, last_one):
            ctx = types.SimpleNamespace(
                conversation="c-codex",
                surface="codex",
                config={},
                copy_limit=0,
                read_extra={"codex_reading": "app-server", "last_item": last_one},
            )
            with (
                mock.patch.object(CODEX, "AppServer"),
                mock.patch.object(CODEX, "codex_executable", return_value="codex"),
                mock.patch.object(CODEX, "anchor_turn", return_value=None),
                mock.patch.object(CODEX, "read_conversation", return_value=({}, turns)),
            ):
                return [r["_id"] for r in CODEX.copy_records(ctx)]

        empty_one = {"id": "t0", "startedAt": 1, "completedAt": 2, "status": "interrupted", "items": []}
        with_item = {"id": "t1", "startedAt": 3, "completedAt": 4, "status": "completed", "items": [{"id": "i1"}]}
        after = {"id": "t2", "startedAt": 5, "status": "inProgress", "items": [{"id": "i2"}]}
        self.assertEqual(copied([empty_one], ""), ["t0/status"])
        self.assertEqual(copied([empty_one, with_item], ""), ["t0/status"])
        self.assertEqual(copied([with_item, dict(empty_one, id="t9"), after], "t1/i1"), ["t1/i1", "t9/status"])


class Adjustments(unittest.TestCase):
    def test_3_3_0_journal_only_where_summary_was_written(self):
        """R47: a 3.3.0 journal does not keep the source. It only applies in the folder where document 3 already has the
        block for its range. In another conversation with the same id, even with the messages of the range, the
        journal stays where it is and does not reach the documents."""
        scene = Scene(self)
        scene.check()
        n = last(scene)
        response = relevant(n, items=[pending_item()])
        old_one = N.subfolder("journals") / ("%s-M1-M%d.json" % (N.safe_name(CONVERSATION), n))
        old_one.write_text(
            json.dumps(
                {
                    "response": response,
                    "map": {"N1": "PD1-" + CODE},
                    "models": {},
                    "executable": "simulated",
                    "attempts": "",
                }
            ),
            encoding="utf-8",
        )
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertEqual(call.call_count, 1)
        self.assertTrue(old_one.exists())
        self.assertNotIn("### PD1-" + CODE, N.read_if_possible(scene.doc / N.T["d6"]))

    def test_change_source_that_is_the_item_itself_is_dropped(self):
        """R35: a change to an item does not get the item itself as a source. A source that, after 2 new items with the
        same text are merged, becomes the changed item is removed, and the source message stays."""
        scene = Scene(self)
        scene.check()
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        target, m1 = "PD1-" + CODE, "M1-" + CODE
        closed = N.T["statuses"]["PD"][1] + m1
        with N.folder_lock(scene.doc):
            N.apply_changes(scene.doc, {"changes": [{"id": target, "status": closed, "source": [m1, target]}]}, {})
        block = dict(N.item_blocks((scene.doc / N.T["d6"]).read_text(encoding="utf-8")))[target]
        source = [line for line in block.splitlines() if line.startswith("- %s:" % N.T["source"])]
        self.assertEqual(source, ["- %s: %s" % (N.T["source"], m1)])
        self.assertEqual(N.block_status(block), closed)

    def test_3_3_2_journal_does_not_repeat_applied_change(self):
        """R47: a journal written by 3.3.2 keeps only the previous status. A change whose sources are already in the
        item's block has already been applied, and the recovery does not repeat it, even if another run put the item
        back in its previous status."""
        scene = Scene(self)
        scene.check()
        open_one, closed = N.T["statuses"]["PD"][0], N.T["statuses"]["PD"][1]
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        target, m1, m2 = "PD1-" + CODE, "M1-" + CODE, "M2-" + CODE
        change = {"id": target, "status": closed + m2, "source": [m2]}
        with N.folder_lock(scene.doc):
            N.apply_changes(scene.doc, {"changes": [change]}, {})
            N.apply_changes(scene.doc, {"changes": [{"id": target, "status": open_one, "source": [m1]}]}, {})
            N.apply_changes(scene.doc, {"changes": [change]}, {}, before={target: open_one})
        block = dict(N.item_blocks((scene.doc / N.T["d6"]).read_text(encoding="utf-8")))[target]
        self.assertEqual(N.block_status(block), open_one)
        # Control: the same change, not yet applied, counts with the 3.3.2 journal.
        another = {"id": target, "status": closed + "M3-" + CODE, "source": ["M3-" + CODE]}
        with N.folder_lock(scene.doc):
            N.apply_changes(scene.doc, {"changes": [another]}, {}, before={target: open_one})
        block = dict(N.item_blocks((scene.doc / N.T["d6"]).read_text(encoding="utf-8")))[target]
        self.assertEqual(N.block_status(block), another["status"])

    def test_3_3_2_position_without_counted_field(self):
        """C10 and C13: a Grok Build editor position written by 3.3.2 has no `counted` field. The database already
        counted what the JSONL had up to it, and that point counts as `counted` on the new version's 1st read, also
        when the database is locked on that read."""
        import sqlite3
        import test_grok_build as support

        case = support.Editor("test_database_locked_on_first_read_counts_on_next")
        case.setUp()
        self.addCleanup(case.doCleanups)
        message = {"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}}
        case.write(message)
        case.database.parent.mkdir(parents=True)
        support.database(case.database, support.user("abcd"))
        old = {k: v for k, v in GROK.read(case.ident(), 0, {})["position"].items() if k != "counted"}
        case.write(message, message, message, mode="a")
        support.database(case.database, support.user("abcd"), support.user("abcd"), support.user("abcd"))
        lock = sqlite3.connect(str(case.database), isolation_level=None)
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        locked = GROK.read(case.ident(), old, {})
        lock.close()
        case.database.unlink()
        missing = GROK.read(case.ident(), locked["position"], {})
        self.assertEqual((locked["characters"], missing["characters"]), (0, 12))


if __name__ == "__main__":
    unittest.main()
