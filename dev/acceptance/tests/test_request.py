"""Acceptance tests for the user's request (R16, R17 and R60)."""

import time
import unittest

from support import TEXT, AcceptanceCase, copy_cases, request_command, inventory, reads, request_records, user


class Request(AcceptanceCase):
    def runs_of(self, conversation, sandbox=None, stage="writing"):
        return [
            l
            for l in (sandbox or self.sandbox).runs()
            if l.get("conversation") == conversation and l.get("stage") == stage
        ]

    def test_R16_request_command(self):
        """The command prints 1 line with the fixed text, finishes within 1 second, writes no file and calls no AI. With
        `--conversation` and a code that matches no conversation, the line is the search reason (R60)."""
        before = inventory(self.sandbox.root)
        search = TEXT["search_none"].format(code="4e5f6a7b")
        for arguments, line in (
            (("request",), TEXT["request"]),
            (("request", "--conversation", "4e5f6a7b"), search[0].upper() + search[1:] + "."),
        ):
            start = time.monotonic()
            r = self.sandbox.invoke(*arguments)
            duration = time.monotonic() - start
            self.success(r, "R16")
            self.assertEqual(r.stdout, line + "\n", "R16")
            self.assertLessEqual(duration, 1.0, "R16: duration in seconds")
        self.assertEqual(inventory(self.sandbox.root), before, "R16: the command wrote files")
        self.assertEqual(self.sandbox.calls(), [], "R16")

    def with_request(self, sandbox, c, quotes, refused_one=False, ident="request"):
        """Appends 1 command call with the request to the conversation history (C09)."""
        records = request_records(c, ident, request_command(sandbox, quotes), refused_one)
        if c.surface == "claude-code":
            sandbox.append_claude(c.conversation, records)
        else:
            sandbox.append_rollout(c.rollout, records)
            sandbox.append_codex_turn(
                c.conversation,
                {
                    "id": "turno-" + ident,
                    "status": "completed",
                    "startedAt": 1773502200,
                    "items": [
                        {
                            "id": ident + "-c",
                            "type": "commandExecution",
                            "command": request_command(sandbox, quotes),
                            "aggregatedOutput": TEXT["request"],
                            "exitCode": 1 if refused_one else 0,
                            "status": "declined" if refused_one else "completed",
                        }
                    ],
                },
            )

    def test_R17_request_runs_without_waiting_for_the_limit(self):
        """With the Claude Code and Codex copy cases plus 1 request with the path quoted or unquoted, the check of the
        same turn runs the conversation with the default limit. In the captured cases of the other surfaces, message
        5 carries the quoted request, and `unquoted` has the same history without the quotes."""
        for name in copy_cases():
            for quotes in (True, False):
                with self.subTest(case=name, quotes=quotes):
                    sandbox = self.new_environment()
                    c = sandbox.install(name)
                    if c.surface in ("claude-code", "codex"):
                        self.with_request(sandbox, c, quotes)
                    elif not quotes:
                        if not c.case.get("unquoted"):
                            self.fail("R17: case %s without the unquoted variant" % name)
                        sandbox.write_text_file(c.history, reads(c.case["folder"] / c.case["unquoted"])) if not str(
                            c.history
                        ).endswith(".sqlite") else sandbox.write_binary(
                            c.history, (c.case["folder"] / c.case["unquoted"]).read_bytes()
                        )
                    self.success(sandbox.check(c.hook_input(), responses=[sandbox.neutral()]), "R17")
                    lines = [l for l in sandbox.checks() if l.get("kind") == "check"]
                    self.assertTrue(lines and lines[-1].get("request") is True, "R17: request not recognized")
                    self.assertEqual(lines[-1].get("run"), "request", "R17")
                    writing = self.runs_of(c.conversation, sandbox)
                    self.assertTrue(writing and writing[-1].get("triggering") == "request", "R17: run for the request")
                    self.assertEqual(writing[-1].get("result"), TEXT["res_done"], "R17")
                    self.assertEqual(writing[-1].get("tool"), c.tool, "R17")

    def test_R17_refused_request_does_not_count(self):
        """Edge case: a call the user refused, with the refusal in the history, does not count as a request. The refusal
        text is the one Claude Code writes; the other histories have no recorded refusal in the cases."""
        for name in ("claude-code",):
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                self.with_request(sandbox, c, True, refused_one=True)
                self.success(sandbox.check(c.hook_input(), responses=[sandbox.neutral()]), "R17")
                lines = [l for l in sandbox.checks() if l.get("kind") == "check"]
                self.assertTrue(lines, "R17: no check line")
                self.assertFalse(lines[-1].get("request"), "R17: the refused request counted")
                self.assertEqual(self.runs_of(c.conversation, sandbox), [], "R17")
                self.assertEqual(sandbox.calls(), [], "R17")

    def test_R17_request_for_another_conversation(self):
        """`--conversation <code>` runs the given conversation, from another tool, with that conversation's vendor
        writer. A code without a conversation and a code with 2 conversations write 1 `search` stage line with the
        `failed` result and the fixed reason, and nothing else."""
        codex = self.sandbox.install("codex")
        self.success(self.sandbox.check(codex.hook_input()), "R17")
        r, requester = self.sandbox.request_other_conversation(codex.code)
        self.success(r, "R17")
        writing = self.runs_of(codex.conversation)
        self.assertTrue(writing and writing[-1].get("triggering") == "request", "R17: run for the given conversation")
        self.assertEqual(writing[-1].get("tool"), "Codex", "R17")
        calls = self.sandbox.calls()
        self.assertTrue(calls and calls[-1]["tool"] == "codex", "R17: writer of the conversation's vendor")
        self.assertEqual(self.runs_of(requester.conversation), [], "R17: run for the requesting conversation")
        self.assertTrue(codex.d(2).is_file(), "R17")
        before = len(self.sandbox.runs())
        r, requester = self.sandbox.request_other_conversation("00000000")
        self.assertNotEqual(r.returncode, 2, "R17")
        # The requesting conversation gets its own R58 copy, which is left out of this check.
        new_ones = [l for l in self.sandbox.runs()[before:] if l.get("conversation") != requester.conversation]
        self.assertEqual(
            [(l.get("stage"), l.get("result"), l.get("reason"), l.get("conversation")) for l in new_ones],
            [("search", TEXT["res_failed"], TEXT["search_none"].format(code="00000000"), "00000000")],
            "R17: search without a conversation",
        )
        other = "3f9c2a71-abcd-4000-8000-000000000002"
        c1 = self.sandbox.install("claude-code")
        self.sandbox.check(c1.hook_input())
        c2 = self.sandbox.claude_conversation(
            other,
            [user("o1", "Another folder, same code.", "2026-03-15T10:00:00.000Z")],
            project_folder=self.sandbox.root / "terceiro-projeto",
        )
        self.sandbox.check(c2.hook_input())
        before = len(self.sandbox.runs())
        r, requester = self.sandbox.request_other_conversation("3f9c2a71")
        self.assertNotEqual(r.returncode, 2, "R17")
        new_ones = [l for l in self.sandbox.runs()[before:] if l.get("conversation") != requester.conversation]
        self.assertEqual(
            [(l.get("stage"), l.get("result"), l.get("reason")) for l in new_ones],
            [("search", TEXT["res_failed"], TEXT["search_multiple"].format(code="3f9c2a71"))],
            "R17: search with 2 conversations",
        )

    def test_R17_request_for_conversation_without_history_or_new_part(self):
        """Edge cases: the request for a conversation already documented and without a new segment logs `nothing new`,
        and the request for a conversation whose history no longer exists fails with `history not found`."""
        c = self.sandbox.install("claude-code")
        self.success(self.sandbox.run(c), "R17")
        self.sandbox.configure()
        documents = {n: c.d(n).read_bytes() for n in (2, 3, 7) if c.d(n).is_file()}
        r, _ = self.sandbox.request_other_conversation(c.code)
        self.assertNotEqual(r.returncode, 2, "R17")
        last = self.runs_of(c.conversation)
        self.assertTrue(
            last and last[-1].get("result") == TEXT["res_nothing_new"], "R17: request without a new segment"
        )
        self.assertEqual({n: c.d(n).read_bytes() for n in documents}, documents, "R17")
        c.history.unlink()
        r, _ = self.sandbox.request_other_conversation(c.code)
        self.assertNotEqual(r.returncode, 2, "R17")
        failures = [
            l
            for l in self.sandbox.runs()
            if l.get("conversation") == c.conversation and l.get("result") == TEXT["res_failed"]
        ]
        self.assertTrue(
            failures
            and (
                "history not found" in failures[-1].get("reason", "")
                or "histórico não encontrado" in failures[-1].get("reason", "")
            ),
            "R17: conversation without a history",
        )
        self.assertEqual({n: c.d(n).read_bytes() for n in documents}, documents, "R17")

    def test_R60_request_for_another_conversation_answers_after_the_run(self):
        """With the code of another conversation, from another tool, the `request` command runs it with that
        conversation's vendor writer and only answers at the end, with the path of document 7. The end-of-turn check
        repeats the request and logs `nothing new`, without calling the writer again."""
        codex = self.sandbox.install("codex")
        self.success(self.sandbox.check(codex.hook_input()), "R60")
        self.assertEqual(self.sandbox.calls(), [], "R60: the 1st check called the writer")
        r = self.sandbox.synchronous_request(codex.code)
        self.success(r, "R60")
        self.assertTrue(codex.d(7).is_file(), "R60: the command answered before document 7")
        self.assertEqual(
            r.stdout, TEXT["request_documented"].format(code=codex.code, path=codex.d(7)) + "\n", "R60: command line"
        )
        writing = self.runs_of(codex.conversation)
        self.assertEqual(
            [(l.get("triggering"), l.get("result")) for l in writing],
            [("request", TEXT["res_done"])],
            "R60: run for the command",
        )
        calls = self.sandbox.calls()
        self.assertEqual([c["tool"] for c in calls], ["codex"], "R60: writer of the conversation's vendor")
        documents = {n: codex.d(n).read_bytes() for n in (2, 3, 7)}
        r, _ = self.sandbox.request_other_conversation(codex.code)
        self.success(r, "R60")
        self.assertEqual(len(self.sandbox.calls()), 1, "R60: the end-of-turn check called the writer again")
        self.assertEqual(self.runs_of(codex.conversation)[-1].get("result"), TEXT["res_nothing_new"], "R60")
        self.assertEqual({n: codex.d(n).read_bytes() for n in documents}, documents, "R60: documents changed")

    def test_R60_failed_run_reports_reason_and_retries_at_turn_end(self):
        """When the command's run fails, the line carries the reason and says the documentation runs again at the end of
        the answer. The end-of-turn check performs the run (R17)."""
        c = self.sandbox.install("claude-code")
        self.success(self.sandbox.check(c.hook_input()), "R60")
        failure = self.sandbox.response("failure")
        r = self.sandbox.synchronous_request(c.code, responses=[failure, failure])
        self.success(r, "R60")
        failures = [
            l
            for l in self.sandbox.runs()
            if l.get("conversation") == c.conversation and l.get("result") == TEXT["res_failed"]
        ]
        self.assertTrue(failures, "R60: the failure did not reach the run log")
        self.assertEqual(
            r.stdout,
            TEXT["request_failed"].format(code=c.code, reason=failures[-1].get("reason")) + "\n",
            "R60: command line with a failure",
        )
        r, _ = self.sandbox.request_other_conversation(c.code)
        self.success(r, "R60")
        writing = self.runs_of(c.conversation)
        self.assertEqual(writing[-1].get("result"), TEXT["res_done"], "R60: the run did not come back")
        self.assertTrue(c.d(7).is_file(), "R60")


if __name__ == "__main__":
    unittest.main()
