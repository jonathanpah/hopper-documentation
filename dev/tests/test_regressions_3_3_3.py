"""Regression tests for the fixes in 3.3.3. Each test repeats the reproduction of the defect it covers. Standard library
only, Python 3.9."""

import hashlib
import json
import unittest
from unittest import mock

from load import LANGUAGE, N
from test_regressions import CODE, CONVERSATION, INFO, PROGRAM, Scene, neutral, request, writer, record
from test_regressions_3_3_1 import completions, relevant
from test_regressions_3_3_2 import pending_item, last

CODEX = N.load_adapter("codex")
CLAUDE = N.load_adapter("claude-code")


def fingerprint(raw):
    """The expected fingerprint of a call id, computed here, without the program's function."""
    return "h:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class Requests(unittest.TestCase):
    def test_quote_after_full_redirect_is_not_a_request(self):
        """C09: `&>file` redirects both outputs and does not separate commands. An `echo` after it that quotes the
        request triggers neither this conversation's run nor the quoted conversation's, and a real request with `&>`
        counts."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1", command='echo &>arq python3 "%s" request --conversation deadbeef' % PROGRAM))
        with mock.patch.object(N, "do_run") as run, mock.patch.object(N, "request_run") as another:
            line = scene.check()
        self.assertEqual((run.call_count, another.call_count, scene.state()["requests_pending"]), (0, 0, []))
        self.assertFalse(line.get("request"))
        self.assertEqual(N.request_code('python3 "%s" request &>arq --conversation deadbeef' % PROGRAM), "deadbeef")
        self.assertIsNone(N.request_code('echo >$(printf arq) python3 "%s" request' % PROGRAM))

    def test_grouped_shell_options(self):
        """In `bash -eo pipefail -c`, each `o` in the group takes 1 of the following arguments, and the `-c` text is the
        command."""
        call = 'python3 "%s" request' % PROGRAM
        self.assertEqual(N.request_code("bash -eo pipefail -c '%s'" % call), "")
        self.assertEqual(N.request_code(["bash", "-eo", "pipefail", "-c", call]), "")
        self.assertEqual(N.request_code("bash -eoO pipefail extglob -c '%s'" % call), "")
        self.assertEqual(N.request_code("bash -oo pipefail nounset -c '%s'" % call), "")
        self.assertIsNone(N.request_code("bash -eo pipefail '%s'" % call))
        self.assertEqual(N.request_code('python3 -W ignore "%s" request' % PROGRAM), "")

    def test_request_arguments_as_the_program_reads_them(self):
        """C09: the `request` arguments count the way the program reads them. The last `--conversation` counts, also
        abbreviated, and an argument the program does not know makes it exit with an error, without a request.
        `$'...'` quotes have bash escapes, and the program name can be split by quotes."""
        base = 'python3 "%s" request' % PROGRAM
        for rest, expected in (
            (" --conversation deadbeef --conversation abcd1111", "abcd1111"),
            (" --conv abc12345", "abc12345"),
            (" --conversation=abc12345", "abc12345"),
            (" extra", None),
            (" --conversa", None),
            (" -h", None),
            (" --conversation abc12345 --force", None),
            (" --conversation $'dead\\142eef'", "deadbeef"),
        ):
            self.assertEqual(N.request_code(base + rest), expected, rest)
        self.assertEqual(N.request_code("python3 '%s' $'req\\x75est'" % PROGRAM), "")
        split = PROGRAM.replace("hopper_documentation.py", 'hopper_"documentation".py')
        self.assertEqual(N.request_code("python3 %s request" % split.replace(" ", "\\ ")), "")

    def test_identifier_shaped_like_fingerprint(self):
        """A call id from the history always becomes a fingerprint, even when it already looks like one. A call whose id
        equals the fingerprint of another call, already served, is another request and gets its own run. The expected
        fingerprint is computed in the test."""
        scene = Scene(self)
        scene.check()
        scene.append(request("p1"))
        with writer():
            scene.check()
        self.assertEqual(scene.state()["requests_done"], [fingerprint("t-p1")])
        scene.append(record("n1", "One more message."))
        second = request("p2")
        second["message"]["content"][0]["id"] = fingerprint("t-p1")
        scene.append(second)
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)) as call:
            scene.check()
        self.assertEqual(call.call_count, 1)
        self.assertEqual(scene.state()["requests_done"], [fingerprint("t-p1"), fingerprint(fingerprint("t-p1"))])
        # State written by 3.3.1 has the id without a fingerprint, and the current state has the fingerprint.
        self.assertEqual(
            N.calls_made({"requests_done": ["t-p1", fingerprint("t-p2")]}), [fingerprint("t-p1"), fingerprint("t-p2")]
        )

    def test_request_without_identifier_arriving_later_stays(self):
        """C03: in the Grok Build editor and in Antigravity the request has no id. An identical request that arrives
        during the run is queued again, and settling the run removes only what it measured."""
        queue = N.merge_requests({"requests_pending": [[None, ""]]}, {"requests": [""]})
        self.assertEqual(queue, [[None, ""], [None, ""]])
        after = N.settle_requests({"requests_pending": queue}, [[None, ""]], [[None, ""]])
        self.assertEqual(after["requests_pending"], [[None, ""]])
        # With an id, the same call read twice is included only once.
        with_id = N.merge_requests({"requests_pending": [[fingerprint("a"), ""]]}, {"calls": [[fingerprint("a"), ""]]})
        self.assertEqual(with_id, [[fingerprint("a"), ""]])

    def test_dequeued_request_is_not_dispatched(self):
        """C09: another run read the refusal of another conversation's request after this check's read. A request with
        an id that has already left the queue is not dispatched; one still in the queue is."""
        scene = Scene(self)
        scene.check()
        pair = [fingerprint("t-x"), "deadbeef"]
        line = N.new_check_line()
        line["limit"] = 10**9
        with mock.patch.object(N, "request_run", return_value="") as another:
            N.decide_and_run(scene.state(), [pair], scene.config, line)
            self.assertEqual(another.call_count, 0)
            N.write_state(CONVERSATION, {"requests_pending": [pair]}, "claude-code")
            N.decide_and_run(scene.state(), [pair], scene.config, line)
            self.assertEqual(another.call_count, 1)

    def test_copy_without_writer_stops_at_verified_position(self):
        """C05: a copy without the writer checks the new part and stops at the checked position. A message that arrives
        between the check and the copy waits for the next check."""
        scene = Scene(self)
        original, arrived = N.copy_messages, []

        def backup(ctx):
            if not arrived:
                arrived.append(1)
                scene.append(record("d9", "MESSAGE THAT ARRIVED LATER"))
            return original(ctx)

        with mock.patch.object(N, "copy_messages", side_effect=backup):
            scene.check()
        document = scene.folder() / N.T["d2"]
        self.assertNotIn("MESSAGE THAT ARRIVED LATER", document.read_text(encoding="utf-8"))
        with writer():
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        self.assertIn("MESSAGE THAT ARRIVED LATER", document.read_text(encoding="utf-8"))


class Recovery(unittest.TestCase):
    def test_3_3_0_journal_of_another_range_stays(self):
        """R47: a 3.3.0 journal does not keep the source. It only applies when this folder's document 2 has both
        messages of its range. A journal for a range this conversation does not have, which may come from another
        project with the same id, stays where it is and does not reach the documents."""
        scene = Scene(self)
        scene.check()
        n = last(scene)
        response = relevant(n, items=[pending_item()])
        old_one = N.subfolder("journals") / ("%s-M1-M%d.json" % (N.safe_name(CONVERSATION), n + 5))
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

    def test_2_changes_to_same_item_apply_on_first_write(self):
        """R36: the response carries 2 changes to the same item. On the 1st write both apply, in order: both sources
        stay, and a closing followed by a reopening leaves the item open."""
        scene = Scene(self)
        scene.check()
        open_one, closed = N.T["statuses"]["PD"][0], N.T["statuses"]["PD"][1]
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        scene.append(record("n1", "Pode encerrar."), record("n2", "Melhor reabrir."))
        a = last(scene) + 1
        target, m1, m2 = "PD1-" + CODE, "M%d-%s" % (a, CODE), "M%d-%s" % (a + 1, CODE)
        changes = [
            {"id": target, "status": closed + m1, "source": [m1]},
            {"id": target, "status": open_one, "source": [m2]},
        ]
        with writer(relevant(a, a + 1, changes=changes)):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        block = dict(N.item_blocks((scene.doc / N.T["d6"]).read_text(encoding="utf-8")))[target]
        self.assertEqual(N.block_status(block), open_one)
        self.assertIn(m1, block)
        self.assertIn(m2, block)

    def test_item_changed_later_is_kept_on_recovery(self):
        """R47: the run closes PD1 and stops before marking the journal. Another run reopens PD1, which goes back to its
        previous status but with another source. The recovery compares the item's whole block, not only its status,
        and does not close it again."""
        scene = Scene(self)
        scene.check()
        open_one, closed = N.T["statuses"]["PD"][0], N.T["statuses"]["PD"][1]
        with writer(relevant(1, items=[pending_item()])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        scene.append(record("n1", "You can close the pending item."))
        n = last(scene) + 1
        target, source = "PD1-" + CODE, "M%d-%s" % (n, CODE)
        change = {"id": target, "status": closed + source, "source": [source]}
        with (
            mock.patch.object(N, "mark_journal", side_effect=KeyboardInterrupt),
            writer(relevant(n, changes=[change])),
            self.assertRaises(KeyboardInterrupt),
        ):
            N.do_run(scene.state(), "request", scene.config)
        d6 = scene.doc / N.T["d6"]
        self.assertIn(change["status"], d6.read_text(encoding="utf-8"))
        with N.folder_lock(scene.doc):
            N.apply_changes(scene.doc, {"changes": [{"id": target, "status": open_one, "source": ["M1-" + CODE]}]}, {})
        with mock.patch.object(N, "call_writer", return_value=(neutral(), INFO)):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        block = dict(N.item_blocks(d6.read_text(encoding="utf-8")))[target]
        self.assertEqual(N.block_status(block), open_one)

    def test_completion_from_another_project_does_not_count(self):
        """R47: the completion that spares another line during recovery is the one from this tool and this project. A
        line from another project, with the same id, the same code and the same range, does not count."""
        scene = Scene(self)
        scene.check()
        ctx = N.Context(scene.state(), "request", scene.config)
        N.use_language(LANGUAGE)
        line = {
            "date": N.iso(N.now()),
            "conversation": CONVERSATION,
            "tool": ctx.tool,
            "stage": "writing",
            "project_folder": str(scene.project) + "-other",
            "result": N.T["res_done"],
            "range": N.range_of(CODE, 1, 6),
        }
        N.append_log("runs.jsonl", line)
        self.assertFalse(N.logged_completion(ctx, 1, 6))
        N.append_log("runs.jsonl", dict(line, tool="Another tool", project_folder=str(scene.project)))
        self.assertFalse(N.logged_completion(ctx, 1, 6))
        N.append_log("runs.jsonl", dict(line, project_folder=str(scene.project)))
        self.assertTrue(N.logged_completion(ctx, 1, 6))
        self.assertEqual(len(completions(scene)), 3)

    def test_source_that_becomes_the_item_itself_is_dropped(self):
        """R35: 2 new decisions with the same text keep only 1 id. A source that was the other decision would become the
        decision itself and is removed, and the source message stays."""
        scene = Scene(self)
        scene.check()
        current_one = N.T["statuses"]["D"][0]

        def decision(ref, source):
            return {
                "ref": ref,
                "kind": "D",
                "text": "Usar a cor azul no painel.",
                "source": source,
                "status": current_one,
                "recommendation": "",
                "depends_on": "",
            }

        m1 = "M1-" + CODE
        with writer(relevant(1, items=[decision("N1", [m1, "N2"]), decision("N2", [m1])])):
            self.assertEqual(N.do_run(scene.state(), "request", scene.config), "")
        blocks = dict(N.item_blocks((scene.doc / N.T["d4"]).read_text(encoding="utf-8")))
        self.assertEqual(list(blocks), ["D1-" + CODE])
        source = [line for line in blocks["D1-" + CODE].splitlines() if line.startswith("- %s:" % N.T["source"])]
        self.assertEqual(source, ["- %s: %s" % (N.T["source"], m1)])


class Redaction(unittest.TestCase):
    def setUp(self):
        N.use_language(LANGUAGE)

    def test_backtick_after_closed_label_opens_value(self):
        """R23: after the separator, only what closes the label's opening, with the same characters, is a marker. A
        backtick after an already closed label opens the value, which is removed whole. A label with the name in
        quotes inside the bold and a tab written as an escape in the raw output also count."""
        field, m = "sen" + "ha", "**"
        for text in (
            m + field + m + ": `primeira SEGUNDA` resto",
            m + field + ":" + m + "`primeira SEGUNDA` resto",
            "__" + field + ":__`primeira SEGUNDA` resto",
            "__" + field + "__: `primeira SEGUNDA` resto",
            "`" + field + "`: `primeira SEGUNDA` resto",
            m + '"' + field + '":' + m + ' "primeira SEGUNDA" resto',
            json.dumps({"text": m + field + ":" + m + '\t"primeira SEGUNDA" resto'}),
            json.dumps({"text": "__" + field + ':__ "primeira SEGUNDA" resto'}),
        ):
            hidden = N.redact(text)
            self.assertNotIn("SEGUNDA", hidden, text)
            self.assertNotIn("primeira", hidden, text)
            self.assertIn("resto", hidden, text)

    def test_escaped_quotes_inside_value(self):
        """In raw output, an escaped quote inside a value becomes escaped quotes, not quotes that close the value early:
        the value is removed whole. An address's password with escaped slashes is also removed."""
        value = "S3nh4" + "Fict1c1a"
        address = json.dumps({"text": "redis://:" + value + "@cache.example.com/0"}).replace("/", "\\/")
        self.assertNotIn(value, N.redact(N.readable_json(address)))
        field = "pass" + "word"
        self.assertNotIn("SEGUNDA", N.redact(N.readable_json('{"%s":"PRIMEIRA\\u0022SEGUNDA"}' % field)))
        self.assertEqual(N.readable_json("a\\u0041b \\u0022"), 'aAb \\"')


if __name__ == "__main__":
    unittest.main()
