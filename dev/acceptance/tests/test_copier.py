"""Acceptance tests for the full conversation, document 2 (R20 to R28 and R58).

The Claude Code tests come from the acceptance tests of the 2.1.0 Claude Code plugin and the Codex ones from the
2.1.0 Codex plugin, with the copy made by a limit-triggered run (C31) instead of the 2.x copy command."""

import copy
import hashlib
import json
import re
import sqlite3
import threading
import time
import unittest

from support import (
    CASES,
    LANGUAGE,
    TEXT,
    AcceptanceCase,
    assistant,
    case,
    copy_cases,
    document_2_body,
    case_hook_input,
    json_of,
    reads,
    messages,
    records_of,
    thread_rollout,
    without_history_time,
    swap_code,
    user,
)
from test_hook import change_format


def user_item(ident, text):
    return {"id": ident, "type": "userMessage", "content": [{"type": "text", "text": text}]}


def turn(ident, items, start, status="completed", **extra):
    return dict({"id": ident, "startedAt": start, "status": status, "items": items}, **extra)


class Copier(AcceptanceCase):
    def expected(self, c, key="expected"):
        return reads(c.case["folder"] / c.case[key].format(language=LANGUAGE))

    def d2(self, c, requirement):
        self.assertTrue(c.d(2).is_file(), requirement + ": document 2 missing")
        return reads(c.d(2))

    def append_turn(self, sandbox, c, t):
        sandbox.append_codex_turn(c.conversation, t)
        sandbox.append_rollout(c.rollout, thread_rollout({"turns": [t]}))

    # --- R20 ----------------------------------------------------------------------------------------------------------
    def test_R20_two_runs_append_only_new_messages(self):
        """2 runs with each copy case. The 2nd only appends message 6 of the case, and the earlier bytes stay the same.
        A check without new lines does not change the document."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                self.success(sandbox.run(c), "R20")
                before = self.d2(c, "R20").encode("utf-8")
                sandbox.append_second_run(c)
                self.success(sandbox.run(c), "R20")
                after = c.d(2).read_bytes()
                self.assertEqual(
                    sha256_bytes(after[: len(before)]), sha256_bytes(before), "R20: bytes anteriores mudaram"
                )
                self.assertEqual(
                    without_history_time(after[len(before) :].decode("utf-8").strip() + "\n", c.case),
                    self.expected(c, "expected_second_run").lstrip("\n"),
                    "R20",
                )
                sandbox.run(c)
                self.assertEqual(c.d(2).read_bytes(), after, "R20: a check without new lines changed the document")

    def test_R20_waits_for_the_history_to_stop_growing(self):
        """C12: records written right after the check starts go into the same copy."""
        c = self.sandbox.install("claude-code")
        new_one = records_of(CASES / "copy" / "claude-code" / "second-run.jsonl")

        def adds():
            for n in range(12):
                time.sleep(0.05)
                record = dict(
                    new_one[0], uuid="crescimento-%d" % n, message={"role": "user", "content": "addition %d" % n}
                )
                self.sandbox.append_claude(c.conversation, [record])

        t = threading.Thread(target=adds)
        t.start()
        r = self.sandbox.run(c, scale="0.5")
        t.join()
        self.success(r, "R20")
        self.assertIn("addition 11", self.d2(c, "R20"), "R20: the check did not wait for the file to stop growing")

    def test_R20_missing_anchor_continues_by_time(self):
        """Edge case: without the anchor record, the copier continues from the records after the last copied message and
        notes it in `notes`. The rewritten history is shorter than the saved position, so the check starts over (R09
        edge case) and the run happens."""
        session = "aaaa5555-0000-4000-8000-000000000005"
        previous = "Anterior. " + "Text of the message copied before the history was rewritten. " * 8
        c = self.sandbox.claude_conversation(session, [user("before", previous, "2026-03-14T15:00:00.000Z")])
        self.sandbox.run(c)
        before = self.d2(c, "R20").encode("utf-8")
        size = c.history.stat().st_size
        self.sandbox.write_claude(session, [user("after", "Posterior", "2026-03-14T15:01:01.000Z")])
        self.assertLess(c.history.stat().st_size, size, "test case: the rewritten history must be shorter")
        self.sandbox.run(c)
        text = reads(c.d(2))
        self.assertTrue(text.encode("utf-8").startswith(before), "R20")
        self.assertIn("## M2-aaaa5555 · ", text, "R20")
        self.assertEqual(text.count("Posterior"), 1, "R20")
        self.assertTrue(
            any(l.get("conversation") == session and l.get("notes") for l in self.sandbox.runs()),
            "R20: missing anchor without a note",
        )

    def test_R20_missing_anchor_without_time_fails(self):
        """Edge case: in a history without a time per line (the Grok Build editor case), without the anchor record, the
        run fails with the reason `anchor not found`, and document 2 stays as it was."""
        sandbox = self.new_environment()
        c = sandbox.install("grok-build-terminal")
        self.success(sandbox.run(c), "R20")
        self.d2(c, "R20")
        before = c.d(2).read_bytes()
        conn = sqlite3.connect(str(c.history))
        try:
            last_one = conn.execute("SELECT max(rowid) FROM cursorDiskKV").fetchone()[0]
        finally:
            conn.close()
        sandbox.append_second_run(c)
        conn = sqlite3.connect(str(c.history))
        try:
            conn.execute("DELETE FROM cursorDiskKV WHERE rowid <= ?", (last_one,))
            conn.commit()
        finally:
            conn.close()
        sandbox.run(c)
        self.assertEqual(c.d(2).read_bytes(), before, "R20: document 2 changed without the anchor")
        failures = [
            l
            for l in sandbox.runs()
            if l.get("conversation") == c.conversation and l.get("result") == TEXT["res_failed"]
        ]
        reason = failures[-1].get("reason", "") if failures else ""
        self.assertTrue(
            "âncora não encontrada" in reason or "anchor not found" in reason,
            "R20: failure without the `anchor not found` reason: " + reason,
        )

    # --- R21 ----------------------------------------------------------------------------------------------------------
    def test_R21_header_and_literal_body_of_each_copy_case(self):
        """Document 2 has the expected header and a body equal to the expected literal output of each copy case."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                self.success(sandbox.run(c), "R21")
                text = self.d2(c, "R21")
                header = "# %s · %s\n\n- %s: %s\n- %s: %s\n- %s: %s\n- %s: +00:00\n\n" % (
                    TEXT["title_d2"],
                    c.code,
                    TEXT["conversation"],
                    c.conversation,
                    TEXT["tool_label"],
                    c.tool,
                    TEXT["project_folder"],
                    sandbox.project,
                    TEXT["timezone"],
                )
                self.assertTrue(text.startswith(header), "R21: header\n" + text[:400])
                self.assertEqual(without_history_time(document_2_body(text), c.case), self.expected(c), "R21: corpo")

    def test_R21_heading_inside_text_is_not_a_header(self):
        """An answer with "## " lines breaks neither the numbering nor the resume."""
        session = "aaaa6666-0000-4000-8000-000000000006"
        with_titles = (
            "Skill summary.\n\n## What the skill produces\n\nThe 7 documents.\n\n## How the skill runs\n\nAt the end."
        )
        c = self.sandbox.claude_conversation(
            session,
            [
                user("u1", "Explique a skill.", "2026-03-14T15:00:00.000Z"),
                assistant("a1", with_titles, "2026-03-14T15:00:05.000Z"),
            ],
        )
        self.sandbox.run(c)
        before = self.d2(c, "R21").encode("utf-8")
        self.assertIn(with_titles, before.decode("utf-8"), "R21")
        self.sandbox.append_claude(session, [user("u2", "Obrigado.", "2026-03-14T15:01:00.000Z")])
        self.sandbox.run(c)
        after = reads(c.d(2))
        self.assertTrue(after.encode("utf-8").startswith(before), "R21")
        self.assertEqual(after.count("## M3-aaaa6666 · "), 1, "R21")
        self.assertEqual(after.count("Obrigado."), 1, "R21")
        self.assertEqual([m[0] for m in messages(after)], ["M1-aaaa6666", "M2-aaaa6666", "M3-aaaa6666"], "R21")

    def test_R21_empty_user_message_after_reminders(self):
        """Edge case: a user record that is empty after the reminders are removed does not become a message."""
        session = "aaaa7777-0000-4000-8000-000000000007"
        c = self.sandbox.claude_conversation(
            session,
            [
                user("vazio", "<system-reminder>interno</system-reminder>", "2026-03-14T15:00:00.000Z"),
                user("real", "Pedido real", "2026-03-14T15:00:01.000Z"),
            ],
        )
        self.sandbox.run(c)
        text = self.d2(c, "R21")
        self.assertEqual(len(messages(text)), 1, "R21")
        self.assertIn("<!-- %s: real real -->" % TEXT["records_keyword"], text, "R21")

    # --- R22 ----------------------------------------------------------------------------------------------------------
    def test_R22_one_line_per_tool_without_result(self):
        """A `Tool: <name> · <target>` line, with the target cut at 120 characters and without the result; without a
        target, only the name. The target goes through R23 redaction, with the synthetic value case."""
        session = "aaaa8888-0000-4000-8000-000000000008"
        long_one = "x" * 200
        redaction_case = next(
            c
            for c in json_of(CASES / "redaction" / "cases.json")["cases"]
            if c["text"].startswith("a senha do servidor") and c["hidden_values"]
        )
        command = "echo " + redaction_case["text"]
        c = self.sandbox.claude_conversation(
            session,
            [
                user("u1", "oi", "2026-03-14T15:00:00.000Z"),
                assistant(
                    "a1",
                    [
                        {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": long_one}},
                        {"type": "tool_use", "id": "t2", "name": "Read", "input": {"file_path": "/tmp/a.txt"}},
                        {"type": "tool_use", "id": "t3", "name": "Glob", "input": {"pattern": "**/*.py"}},
                        {
                            "type": "tool_use",
                            "id": "t4",
                            "name": "WebFetch",
                            "input": {"url": "https://exemplo.test/p"},
                        },
                        {"type": "tool_use", "id": "t5", "name": "Skill", "input": {"skill": "hopper-documentation"}},
                        {"type": "tool_use", "id": "t6", "name": "Semalvo", "input": {}},
                        {
                            "type": "tool_use",
                            "id": "t7",
                            "name": "Bash",
                            "input": {"command": command, "description": redaction_case["text"]},
                        },
                    ],
                    "2026-03-14T15:00:01.000Z",
                ),
                {
                    "type": "user",
                    "uuid": "u2",
                    "timestamp": "2026-03-14T15:00:02.000Z",
                    "message": {
                        "role": "user",
                        "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "RESULT-THAT-STAYS-OUT"}],
                    },
                },
            ],
        )
        self.sandbox.run(c)
        text = self.d2(c, "R22")
        f = TEXT["tool"]
        for line in (
            f + "Bash · " + "x" * 120 + "\n",
            f + "Read · /tmp/a.txt\n",
            f + "Glob · **/*.py\n",
            f + "WebFetch · https://exemplo.test/p\n",
            f + "Skill · hopper-documentation\n",
            f + "Semalvo\n",
            f + "Bash · " + redaction_case["text"].replace(redaction_case["hidden_values"][0], TEXT["hidden"]) + "\n",
        ):
            self.assertIn(line, text, "R22")
        self.assertNotIn("x" * 121, text, "R22")
        self.assertNotIn("RESULT-THAT-STAYS-OUT", text, "R22")
        self.assertNotIn(redaction_case["hidden_values"][0], text, "R22")

    # --- R23 ----------------------------------------------------------------------------------------------------------
    def test_R23_redacts_passwords_tokens_and_keys(self):
        """All redaction cases (the 0.1.1 Masking class and the 3 cases of the spec), through the copy."""
        cases = json_of(CASES / "redaction" / "cases.json")
        records, expected_ones = [], []
        n = 0
        for kind, listing in (
            ("case", cases["cases"]),
            ("nested", cases["nested_json"]),
            ("whole", cases["whole_tokens"]),
            ("spec", cases["spec_cases"]),
        ):
            for c in listing:
                n += 1
                text = c if kind == "whole" else c["text"]
                records.append(
                    user("u%d" % n, text, "2026-03-14T%02d:%02d:%02d.000Z" % (15 + n // 3600, n // 60 % 60, n % 60))
                )
                expected_ones.append((kind, c))
        session = "aaaa9999-0000-4000-8000-000000000009"
        conversation = self.sandbox.claude_conversation(session, records)
        self.sandbox.run(conversation)
        parts = messages(self.d2(conversation, "R23"))
        self.assertEqual(len(parts), len(expected_ones), "R23")
        for (_, _, _, body), (kind, c) in zip(parts, expected_ones):
            body = body.strip()
            if kind == "case":
                for hidden in c["hidden_values"]:
                    self.assertNotIn(hidden, body, "R23: " + c["text"])
                for kept in c["kept"]:
                    self.assertIn(kept, body, "R23: " + c["text"])
            elif kind == "nested":
                for hidden in c["hidden_values"]:
                    self.assertNotIn(hidden, body, "R23")
                decoded = body
                for _ in range(c["depth"]):
                    decoded = json.loads(decoded)
                self.assertEqual(decoded["note"], "visible", "R23")
            elif kind == "whole":
                self.assertEqual(body, TEXT["hidden"], "R23: %r" % c)
            else:
                self.assertEqual(body, c["expected_" + LANGUAGE], "R23")

    def test_R23_raw_output_without_secrets(self):
        """The writer's raw output goes through redaction, because the tool can write a secret to standard output or
        standard error."""
        redaction_case = json_of(CASES / "redaction" / "cases.json")["spec_cases"][0]
        secrets = [p for p in redaction_case["text"].split() if p not in redaction_case["expected_pt-br"].split()]
        self.assertTrue(secrets, "R23: redaction case without a redacted value")
        c = self.sandbox.install("claude-code")
        response = json_of(CASES / "writer" / c.case["response"])
        if isinstance(response.get("response"), str):
            response = json_of(CASES / "writer" / response["response"])
        from_text = re.search(r"M\d+-([0-9a-f]{8,12})", json.dumps(response)).group(1)
        response = swap_code(response, from_text, c.code)
        response["summary"] = redaction_case["text"][:80]
        r = self.sandbox.run(
            c, responses=[self.sandbox.object_response({"response": response, "stderr": redaction_case["text"]})]
        )
        self.success(r, "R23")
        outputs = sorted((self.sandbox.data / "outputs").glob("*.log"))
        self.assertTrue(outputs, "R23: raw output of the run")
        for path in outputs:
            for secret in secrets:
                self.assertNotIn(secret, reads(path), "R23: secret in the raw output")

    def test_R23_redaction_in_linear_time(self):
        """The 8 long texts of the Masking class, each run in under 2 seconds."""
        texts = (
            "A" * 200000,
            "token" * 40000,
            "\\" * 100000 + '"',
            ("n" * 50 + "=") * 4000,
            "password" * 25000 + "=v",
            "a." * 100000,
            "eyJhIjoxfQ." * 20000,
            "-----BEGIN A PRIVATE KEY-----\n" * 7000,
        )
        for n, text in enumerate(texts):
            session = "cccc%04d-0000-4000-8000-000000000001" % n
            c = self.sandbox.claude_conversation(session, [user("tempo-%d" % n, text, "2026-03-14T15:00:00.000Z")])
            start = time.monotonic()
            r = self.sandbox.run(c)
            self.assertLess(time.monotonic() - start, 2, "R23: " + text[:20])
            self.success(r, "R23")
            self.assertTrue(c.d(2).is_file(), "R23")

    # --- R24 ----------------------------------------------------------------------------------------------------------
    def test_R24_includes_messages_answers_plans_reports_interruptions_and_attachments_claude_code(self):
        """Claude Code: the inherited copy case and the inherited cases of answers to questions, approved plan, queued
        messages and attached file."""
        c = self.sandbox.install("claude-code")
        self.sandbox.run(c)
        text = self.d2(c, "R24")
        a = TEXT["authors"]
        for author in (a["user"], "Claude", a["agent"]):
            self.assertIn(" · " + author + "\n", text, "R24: autor " + author)
        self.assertIn(
            " · %s\n<!-- %s: u6 u6 -->\n\n%s\n" % (a["event"], TEXT["records_keyword"], TEXT["interruption"]),
            text,
            "R24",
        )
        self.assertIn(TEXT["image"], text, "R24")
        self.assertIn("Fica pendente escolher o formato do gráfico.", text, "R24")
        session = "aaaa2222-0000-4000-8000-000000000002"
        c = self.sandbox.claude_conversation(
            session,
            [
                user("u1", "start", "2026-09-28T10:00:00.000Z"),
                {
                    "type": "user",
                    "uuid": "r1",
                    "timestamp": "2026-09-28T10:00:10.000Z",
                    "message": {
                        "role": "user",
                        "content": [{"type": "tool_result", "tool_use_id": "q1", "content": "answered"}],
                    },
                    "toolUseResult": {
                        "questions": [],
                        "answers": {"Which model?": "Luna"},
                        "annotations": {"Which model?": {"notes": "only for now"}},
                    },
                },
                {
                    "type": "user",
                    "uuid": "p1",
                    "timestamp": "2026-09-28T10:00:11.000Z",
                    "message": {
                        "role": "user",
                        "content": [{"type": "tool_result", "tool_use_id": "p1", "content": "approved"}],
                    },
                    "toolUseResult": {"plan": "# Plan\nStep one.", "filePath": "/p.md"},
                },
                {
                    "type": "user",
                    "uuid": "p2",
                    "timestamp": "2026-09-28T10:00:12.000Z",
                    "message": {
                        "role": "user",
                        "content": [{"type": "tool_result", "tool_use_id": "p2", "is_error": True, "content": "no"}],
                    },
                    "toolUseResult": {"plan": "# Rejected plan"},
                },
                {
                    "type": "attachment",
                    "uuid": "f1",
                    "timestamp": "2026-09-28T10:00:13.000Z",
                    "attachment": {
                        "type": "queued_command",
                        "prompt": "Also send it on Tuesdays.",
                        "commandMode": "prompt",
                        "origin": {"kind": "human"},
                    },
                },
                {
                    "type": "attachment",
                    "uuid": "f2",
                    "timestamp": "2026-09-28T10:00:14.000Z",
                    "attachment": {
                        "type": "queued_command",
                        "prompt": [{"type": "text", "text": "And keep it short."}],
                        "commandMode": "prompt",
                    },
                },
                {
                    "type": "attachment",
                    "uuid": "f3",
                    "timestamp": "2026-09-28T10:00:15.000Z",
                    "attachment": {
                        "type": "queued_command",
                        "prompt": "<task-notification>done</task-notification>",
                        "commandMode": "task-notification",
                    },
                },
                user(
                    "u9",
                    [
                        {"type": "text", "text": "veja o arquivo"},
                        {
                            "type": "document",
                            "source": {"type": "base64", "media_type": "application/pdf", "data": "JVBER"},
                            "title": "relatorio.pdf",
                        },
                    ],
                    "2026-09-28T10:00:16.000Z",
                ),
            ],
            date="2026-09-28",
        )
        self.sandbox.run(c)
        text = self.d2(c, "R24")
        self.assertIn(
            " · %s\n<!-- %s: r1 r1 -->\n\n- Which model? → Luna (only for now)\n"
            % (a["response"], TEXT["records_keyword"]),
            text,
            "R24: resposta a pergunta estruturada",
        )
        self.assertIn(
            " · %s\n<!-- %s: p1 p1 -->\n\n# Plan\nStep one.\n" % (a["approved_plan"], TEXT["records_keyword"]),
            text,
            "R24: plano aprovado",
        )
        self.assertNotIn("Rejected plan", text, "R24")
        self.assertIn("Also send it on Tuesdays.", text, "R24")
        self.assertIn("And keep it short.", text, "R24")
        self.assertNotIn("task-notification", text, "R24")
        self.assertIn(TEXT["file"] + "relatorio.pdf]", text, "R24")

    def test_R24_includes_messages_plans_events_and_attachments_codex(self):
        """Codex: the inherited copy case, with a user message during the work, plans, interruption, turn failure and
        every kind of attachment."""
        c = self.sandbox.install("codex")
        self.sandbox.run(c)
        text = self.d2(c, "R24")
        a = TEXT["authors"]
        for author in (a["user"], "Codex", a["plan"], a["event"]):
            self.assertIn(" · " + author + "\n", text, "R24: autor " + author)
        self.assertIn("1. Listar formatos.\n2. Comparar.", text, "R24")
        attachment = user_item("anexos", "Confira os anexos.")
        attachment["content"] += [
            {"type": "image", "url": "data:image/png;base64,U0lOVEVUSUNP"},
            {"type": "localImage", "path": "/tmp/foto.png"},
            {"type": "audio", "url": "audio-sintetico"},
            {"type": "localAudio", "path": "/tmp/voz.wav"},
            {"type": "mention", "name": "relatorio.pdf", "path": "/tmp/relatorio.pdf"},
            {"type": "skill", "name": "skill-sintetica", "path": "/tmp/skill-sintetica/SKILL.md"},
        ]
        self.append_turn(
            self.sandbox, c, turn("t6", [attachment], 1773501000, "failed", error={"message": "synthetic turn error"})
        )
        self.sandbox.run(c)
        text = reads(c.d(2))
        new_one = text[text.index("## M15-") :]
        self.assertEqual(new_one.count(TEXT["image"]), 2, "R24: imagens anexadas")
        self.assertEqual(new_one.count(TEXT["audio"]), 2, "R24: attached audio")
        self.assertIn(TEXT["file"] + "relatorio.pdf]", new_one, "R24")
        self.assertIn(TEXT["skill"] + "skill-sintetica]", new_one, "R24")
        self.assertNotIn("U0lOVEVUSUNP", new_one, "R24")
        self.assertIn(TEXT["turn_failure"] + "synthetic turn error", new_one, "R24")

    def test_R24_includes_the_kinds_of_each_copy_case(self):
        """In each copy case, document 2 has the user message, the AI answer with the tool's author, the attached image
        and the tool line with nota.txt."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                sandbox.run(c)
                text = self.d2(c, "R24")
                self.assertIn(" · " + c.author + "\n", text, "R24")
                self.assertIn("sitema", text, "R24")
                self.assertIn(TEXT["image"], text, "R24")
                self.assertRegex(text, r"(?m)^" + re.escape(TEXT["tool"]) + r".*nota\.txt", "R24")

    # --- R25 ----------------------------------------------------------------------------------------------------------
    def test_R25_excludes_what_is_not_conversation_claude_code(self):
        """Claude Code: reminders, hook output, notifications, command echoes, compaction summaries, subagents,
        reasoning and tool results stay out."""
        c = self.sandbox.install("claude-code")
        self.sandbox.run(c)
        text = self.d2(c, "R25")
        for forbidden in (
            "lembrete interno",
            "system-reminder",
            "task-notification",
            "tarefa concluída",
            "Resumo da compactação",
            "texto de subagente",
            "raciocínio interno",
            "File created",
        ):
            self.assertNotIn(forbidden, text, "R25: " + forbidden)
        session = "aaaa3333-0000-4000-8000-000000000003"
        c = self.sandbox.claude_conversation(
            session,
            [
                user(
                    "h1",
                    [{"type": "text", "text": "<user-prompt-submit-hook>hook output</user-prompt-submit-hook>"}],
                    "2026-03-14T15:00:00.000Z",
                ),
                user(
                    "c1",
                    [
                        {
                            "type": "text",
                            "text": "<command-name>/clear</command-name><command-message>clear</command-message>",
                        }
                    ],
                    "2026-03-14T15:00:01.000Z",
                ),
                user(
                    "c2",
                    [{"type": "text", "text": "<local-command-stdout>eco do comando</local-command-stdout>"}],
                    "2026-03-14T15:00:02.000Z",
                ),
                user("u2", "mensagem real", "2026-03-14T15:00:03.000Z"),
            ],
        )
        self.sandbox.run(c)
        text = self.d2(c, "R25")
        for forbidden in ("hook output", "command-name", "eco do comando"):
            self.assertNotIn(forbidden, text, "R25: " + forbidden)
        self.assertIn("mensagem real", text, "R25")
        self.assertEqual(len(messages(text)), 1, "R25")

    def test_R25_excludes_what_is_not_conversation_codex(self):
        """Codex: context markers, excluded types and tool results stay out."""
        c = self.sandbox.install("codex")
        markers = [
            "# AGENTS.md instructions",
            "<environment_context>",
            "<user_instructions>",
            "<external_codex_apps_open_page>",
            "<turn_aborted>",
            "<subagent_notification>",
        ]
        excluded = [
            "reasoning",
            "functionCallOutput",
            "hookPrompt",
            "contextCompaction",
            "subAgentActivity",
            "sleep",
            "enteredReviewMode",
            "exitedReviewMode",
        ]
        items = [user_item("ctx%d" % n, "  " + m + " EXCLUIR-MARCADOR-%d" % n) for n, m in enumerate(markers)]
        items += [
            {"id": "ex%d" % n, "type": kind, "text": "EXCLUIR-TIPO-%d" % n, "output": "EXCLUIR-TIPO-%d" % n}
            for n, kind in enumerate(excluded)
        ]
        items.append(user_item("preservar", "Mensagem real preservada."))
        self.append_turn(self.sandbox, c, turn("t6", items, 1773501000))
        self.sandbox.run(c)
        text = self.d2(c, "R25")
        self.assertIn("Mensagem real preservada.", text, "R25")
        for s in ("EXCLUIR-MARCADOR-", "EXCLUIR-TIPO-", "raciocínio interno", "regras do projeto"):
            self.assertNotIn(s, text, "R25: " + s)
        self.assertNotRegex(text, re.compile(r"^nota\.txt$", re.M), "R25: command output in the document")

    def test_R25_excludes_results_and_reasoning_of_each_copy_case(self):
        """In each copy case, the texts the case marks as excluded do not show up in document 2."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                sandbox.run(c)
                text = self.d2(c, "R25")
                for forbidden in c.case.get("excluded", []):
                    self.assertNotIn(forbidden, text, "R25: " + forbidden)

    # --- R26 ----------------------------------------------------------------------------------------------------------
    def test_R26_repeated_records_of_forked_conversation_claude_code(self):
        """Inherited from the 2.1.0 Claude Code plugin: a repeated record goes in once."""
        session = "aaaa4444-0000-4000-8000-000000000004"
        original = user("u-1", "Earlier decision: weekly report.", "2026-09-28T09:00:00.000Z")
        again = dict(original, timestamp="2026-09-28T09:00:01.000Z")
        own_one = user("u-2", "New request in the fork.", "2026-09-28T10:00:00.000Z")
        source = "origem00-0000-4000-8000-000000000000"
        c = self.sandbox.claude_conversation(
            session, [dict(original, sessionId=source), dict(again, sessionId=source), own_one], date="2026-09-28"
        )
        lines = c.history.read_text(encoding="utf-8").splitlines()
        lines = [
            json.dumps(dict(json.loads(l), sessionId=source) if n < 2 else json.loads(l)) for n, l in enumerate(lines)
        ]
        c.history.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.sandbox.run(c)
        text = self.d2(c, "R26")
        self.assertEqual(len(messages(text)), 2, "R26")
        self.assertEqual(text.count("Earlier decision: weekly report."), 1, "R26")
        self.assertIn("New request in the fork.", text, "R26")

    def test_R26_forked_conversation_codex(self):
        """Inherited from the 2.1.0 Codex plugin (fork.json): the forked conversation is identified by the file name in
        transcript_path, not by the session_id of the origin, and each inherited record goes in once."""
        original = case("codex")
        thread = json_of(original["folder"] / original["app_server"])
        new = "01a2b3c4-5d6e-7f80-9a1b-0c1d2e3f4a5b"
        fork = copy.deepcopy(thread)
        fork["thread"].update(id=new, sessionId=original["conversation"], forkedFromId=original["conversation"])
        fork["turns"].append(turn("t6", [user_item("r23", "The fork's own request.")], 1773501600))
        self.sandbox.write_codex_thread(thread)
        self.sandbox.write_codex_thread(fork)
        rollout = self.sandbox.codex_rollout(new)
        self.sandbox.write_rollout(rollout, new, thread_rollout(thread) + thread_rollout(fork))
        event = json_of(original["folder"] / original["fork"])
        hook_input = case_hook_input("codex.json", self.sandbox, conversation=event["session_id"], history=rollout)
        self.sandbox.low_limit(1)
        self.sandbox.check(
            hook_input, responses=[self.sandbox.neutral()], extra={"CODEX_THREAD_ID": original["conversation"]}
        )
        folder = self.sandbox.doc / TEXT["conversations"] / "2026-03-14-2e3f4a5b"
        self.assertTrue((folder / TEXT["d2"]).is_file(), "R26: document 2 of the forked conversation")
        text = reads(folder / TEXT["d2"])
        self.assertIn(new, text, "R26")
        self.assertEqual(text.count("Quero seguir o sitema"), 1, "R26")
        self.assertIn("M15-2e3f4a5b", text, "R26")
        self.assertIn("The fork's own request.", text, "R26")
        self.assertFalse(
            (self.sandbox.doc / TEXT["conversations"] / "2026-03-14-4e5f6a7b").exists(),
            "R26: the origin session_id was used for the forked conversation",
        )

    # --- R27 ----------------------------------------------------------------------------------------------------------
    def test_R27_reads_each_surface_and_checks_the_format(self):
        """The program reads the history of each copy case from the source in the input table. With the format changed,
        it does not copy."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                sandbox.run(c)
                self.assertEqual(
                    without_history_time(document_2_body(self.d2(c, "R27")), c.case), self.expected(c), "R27"
                )
                sandbox = self.new_environment()
                c = sandbox.install(name)
                change_format(sandbox, c)
                sandbox.run(c)
                self.assertFalse(sandbox.doc.exists(), "R27: copied a history in an unrecognized format")
                self.assertEqual(sandbox.calls(), [], "R27")

    # --- R28 ----------------------------------------------------------------------------------------------------------
    def test_R28_first_check_time_when_history_has_no_time(self):
        """Grok Build editor case: without a time per line, the header time is the time of the 1st check that read the
        line. When read after the turn, the lines carry that fact in the `reason` field of the check log. A check
        that reads only the turn that just ended leaves the field empty."""
        if "grok-build-editor" not in copy_cases():
            self.fail("R28: Grok Build editor copy case missing")
        c = self.sandbox.install("grok-build-editor")
        # The neutral response finishes the run for the request in the history (R17), so the `reason` field does not
        # carry a writer failure.
        self.success(self.sandbox.check(c.hook_input(), responses=[self.sandbox.neutral()]), "R28")
        first = [l for l in self.sandbox.checks() if l.get("kind") == "check"]
        self.assertTrue(first, "R28")
        # Edge case: the 1st check reads all 6 turns of the case at once, whose hooks did not run.
        self.assertTrue(first[0].get("reason"), "R28: lines read after the turn without the fact in the `reason` field")
        timestamp = first[0]["date"][:16].replace("T", " ")
        time.sleep(1.1)
        self.sandbox.run(c)
        headers = [m[1] for m in messages(self.d2(c, "R28"))]
        self.assertTrue(headers, "R28")
        for header_line in headers:
            self.assertTrue(
                header_line.startswith(timestamp),
                "R28: %r does not start with the time of the 1st check %r" % (header_line, timestamp),
            )
        # Control: the next check reads only the turn of the 2nd run, right after it ends.
        self.sandbox.append_second_run(c)
        self.success(self.sandbox.check(c.hook_input(), responses=[self.sandbox.neutral()]), "R28")
        next_one = [l for l in self.sandbox.checks() if l.get("kind") == "check"]
        self.assertGreater(len(next_one), len(first), "R28")
        self.assertFalse(next_one[-1].get("reason"), "R28: late read logged by the check of 1 new turn")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


class FirstTurnCopy(AcceptanceCase):
    def test_R58_copy_on_first_turn_without_writer(self):
        """The 1st check of a conversation without a folder, below the limit, copies the conversation to document 2 with
        the R21 body, creates documents 4, 5 and 6 and adds the conversation to document 1 without a run and without
        a result. It does not call the writer, keeps the pending volume and logs the copy as triggered by `start`.
        The next check, with a new message below the limit, does not copy again."""
        for name in ("claude-code", "codex"):
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                last = c.case["last_message"]
                self.success(sandbox.check(c.hook_input()), "R58")
                line = [l for l in sandbox.checks() if l.get("kind") == "check"][-1]
                self.assertEqual(line.get("run"), "start", "R58: run field of the check log")
                self.assertEqual(line.get("pending_volume"), line.get("estimated_tokens"), "R58: volume pendente")
                self.assertEqual(sandbox.calls(), [], "R58: the copy called the writer")
                text = reads(c.d(2))
                self.assertEqual([m[0] for m in messages(text)], [c.M(n) for n in range(1, last + 1)], "R58")
                expected = reads(c.case["folder"] / c.case["expected"].format(language=LANGUAGE))
                self.assertEqual(without_history_time(document_2_body(text), c.case), expected, "R58: corpo")
                for n in (3, 7):
                    self.assertFalse(c.d(n).exists(), "R58: document %d without the writer" % n)
                for n in (4, 5, 6):
                    self.assertTrue(sandbox.d(n).is_file(), "R58: document %d" % n)
                lines = [l for l in reads(sandbox.d(1)).splitlines() if l.startswith("| [%s](" % c.code)]
                self.assertEqual(len(lines), 1, "R58: conversation missing from document 1")
                cells = [x.strip() for x in lines[0].strip().strip("|").split("|")]
                self.assertEqual(cells[1:6], [c.tool, c.date, c.M(last), "", ""], "R58: document 1 row")
                self.assertEqual(
                    [(l.get("triggering"), l.get("stage"), l.get("result")) for l in sandbox.runs()],
                    [("start", "copy", TEXT["res_done"])],
                    "R58: run log",
                )
                if name == "claude-code":
                    sandbox.append_claude(
                        c.conversation, records_of(CASES / "copy" / "claude-code" / "second-run.jsonl")
                    )
                    self.success(sandbox.check(c.hook_input()), "R58")
                    self.assertEqual(reads(c.d(2)), text, "R58: the 2nd check copied again")
                    self.assertEqual(len(sandbox.runs()), 1, "R58")
                    self.assertFalse(self.last_run(sandbox), "R58")

    def last_run(self, sandbox):
        return [l for l in sandbox.checks() if l.get("kind") == "check"][-1].get("run")


if __name__ == "__main__":
    unittest.main()
