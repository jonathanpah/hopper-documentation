"""Acceptance tests for the `resume` command (R61 and C34).

The synthetic folder `dev/acceptance/cases/resume/project/` is in Portuguese, so the output about it follows the
Portuguese texts in both test languages (R48). Only the folder without conversations uses the configured language."""

import json
import statistics
import time

from support import CASES, CEILING_SECONDS, TEXT, TEXTS, AcceptanceCase, copy_folder, write_json, inventory, reads

PT = TEXTS["pt-br"]
FOLDER = CASES / "resume" / "project"
CONVERSATIONS = PT["doc_folder"] + "/" + PT["conversations"] + "/"
DELAYS = "c41e7a92"
DONATIONS = "5b80d3f1"
WORKSHOP = "e2f9a6b4"
SUBJECTS = {
    DELAYS: "Relatório de atrasos de novembro da Biblioteca Exemplo, com 2 bases de acervo",
    DONATIONS: "Migração da planilha de doações da biblioteca para um banco DuckDB",
    WORKSHOP: "Roteiro do workshop de voluntários de janeiro",
}
DELAY_STATE = (
    "O script calcular_atrasos.py e as seções 1 a 3 do relatório estão prontos. Com o acervo total, o atraso de "
    "novembro fica em 6,8%. Com o acervo circulante, fica em 7,4%. A seção 4, de comentários, está em rascunho."
)
NEXT_DELAY = (
    "O próximo passo é o usuário escolher a base da taxa de atraso, acervo total (6,8%) ou acervo circulante (7,4%). "
    "Isso responde a PD1-c41e7a92 (escolher a base da taxa de atraso). Depois, Claude refaz a tabela 2 e fecha a "
    "seção 4."
)
DEFAULT_OUTPUT = (
    "\n".join(
        [
            PT["resume_most_recent"].format(code=DELAYS, tool="Claude Code", timestamp="2026-12-10 11:12 -03:00"),
            PT["resume_subject"] + SUBJECTS[DELAYS],
            PT["resume_state"] + DELAY_STATE,
            PT["resume_next"] + NEXT_DELAY,
            PT["resume_up_to_date"].format(last="M8-c41e7a92"),
            PT["resume_handoff"].format(path=CONVERSATIONS + "2026-12-10-c41e7a92/7-handoff.md"),
            PT["resume_others"],
            "- 5b80d3f1 (Codex), 2026-12-08: " + SUBJECTS[DONATIONS],
            "- e2f9a6b4 (Antigravity), 2026-12-04: " + SUBJECTS[WORKSHOP],
            PT["resume_how"],
        ]
    )
    + "\n"
)


class Resume(AcceptanceCase):
    def install_docs(self, sandbox=None):
        sandbox = sandbox or self.sandbox
        copy_folder(FOLDER, sandbox.project)
        return sandbox.project / PT["doc_folder"]

    def resume(self, *arguments, sandbox=None, extra=None):
        """Runs the command in the project folder and checks the exit code, files and AI calls, and the duration against
        the ceiling (R61, C37)."""
        return self.timed_resume(*arguments, sandbox=sandbox, extra=extra)[0]

    def timed_resume(self, *arguments, sandbox=None, extra=None):
        """Like `resume`, and also returns the duration in seconds."""
        sandbox = sandbox or self.sandbox
        before = inventory(sandbox.root)
        start = time.monotonic()
        r = sandbox.invoke("resume", *arguments, cwd=sandbox.project, extra=extra)
        duration = time.monotonic() - start
        self.success(r, "R61")
        self.assertLessEqual(duration, CEILING_SECONDS, "R61: duration in seconds")
        self.assertEqual(inventory(sandbox.root), before, "R61: the command wrote files")
        self.assertEqual(sandbox.calls(), [], "R61: the command called a model")
        return r.stdout, duration

    def test_R61_most_recent_conversation(self):
        """Without `--conversation`, the output is the one for the conversation with the newest last message, with the
        sections of document 7 without their sources, the documentation up to date and the other conversations in
        order."""
        self.install_docs()
        self.assertEqual(self.resume(), DEFAULT_OUTPUT, "R61")

    def test_R61_named_conversation(self):
        """With `--conversation`, the 1st line is the requested conversation's, and the other conversations list the
        rest."""
        self.install_docs()
        output = self.resume("--conversation", DONATIONS).splitlines()
        self.assertEqual(
            output[0],
            PT["resume_named"].format(code=DONATIONS, tool="Codex", timestamp="2026-12-08 16:35 -03:00"),
            "R61",
        )
        self.assertEqual(output[1], PT["resume_subject"] + SUBJECTS[DONATIONS], "R61")
        following = [l for l in output if l.startswith(PT["resume_next"])]
        self.assertTrue(following and "R$ 12.408,77" in following[0], "R61: next step of the requested conversation")
        self.assertIn(PT["resume_up_to_date"].format(last="M8-5b80d3f1"), output, "R61")
        self.assertEqual(
            output[-4:],
            [
                PT["resume_others"],
                "- c41e7a92 (Claude Code), 2026-12-10: " + SUBJECTS[DELAYS],
                "- e2f9a6b4 (Antigravity), 2026-12-04: " + SUBJECTS[WORKSHOP],
                PT["resume_how"],
            ],
            "R61",
        )

    def test_R61_code_not_in_folder(self):
        """Edge case: the `--conversation` code is not in the folder. The 1st line is the search reason, and the
        remaining lines list every conversation in the folder."""
        self.install_docs()
        reason = PT["search_none"].format(code="00000000")
        output = self.resume("--conversation", "00000000").splitlines()
        self.assertEqual(
            output,
            [
                reason[0].upper() + reason[1:] + ".",
                PT["resume_others"],
                "- c41e7a92 (Claude Code), 2026-12-10: " + SUBJECTS[DELAYS],
                "- 5b80d3f1 (Codex), 2026-12-08: " + SUBJECTS[DONATIONS],
                "- e2f9a6b4 (Antigravity), 2026-12-04: " + SUBJECTS[WORKSHOP],
                PT["resume_how"],
            ],
            "R61",
        )

    def test_R61_folder_without_conversations(self):
        """Edge case: without a documentation folder, or with one that has no conversations, the command prints only the
        fixed line for a folder without conversations, in the configured language."""
        self.assertEqual(self.resume(), TEXT["resume_none"] + "\n", "R61: no documentation folder")
        (self.sandbox.project / TEXT["doc_folder"] / TEXT["conversations"]).mkdir(parents=True)
        self.assertEqual(self.resume(), TEXT["resume_none"] + "\n", "R61: folder without conversations")

    def test_R61_conversation_without_handoff(self):
        """Edge case: the conversation only has the copy, without document 7. The current state, next step and handoff
        lines are missing, and the status says the conversation has no handoff yet."""
        doc = self.install_docs()
        (doc / PT["conversations"] / "2026-12-04-e2f9a6b4" / PT["d7"]).unlink()
        output = self.resume("--conversation", WORKSHOP).splitlines()
        self.assertTrue(output[0].startswith(PT["resume_named"].split("{")[0] + WORKSHOP + " ("), "R61")
        self.assertIn(PT["resume_no_handoff"].format(code=WORKSHOP), output, "R61")
        for label in (PT["resume_state"], PT["resume_next"], PT["resume_handoff"].split("{")[0]):
            self.assertFalse(
                [l for l in output if l.startswith(label)], "R61: line the conversation does not have: " + label
            )

    def test_R61_document_2_ahead_of_handoff(self):
        """Edge case: document 2 has a message after the "Last covered message". The status says the documentation is
        behind and tells the AI to run the request with the conversation code."""
        doc = self.install_docs()
        d2 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d2"]
        d2.write_text(
            reads(d2) + "\n## M9-c41e7a92 · 2026-12-10 15:30 -03:00 · Usuário\n"
            "<!-- registros: c41e7a92-r09 c41e7a92-r09 -->\n\nVamos usar o acervo total.\n",
            encoding="utf-8",
        )
        output = self.resume().splitlines()
        self.assertEqual(
            output[0],
            PT["resume_most_recent"].format(code=DELAYS, tool="Claude Code", timestamp="2026-12-10 15:30 -03:00"),
            "R61",
        )
        self.assertIn(PT["resume_behind"].format(covered="M8-c41e7a92", code=DELAYS), output, "R61")

    def test_R61_state_with_pending_volume(self):
        """Edge case: the conversation state in the data folder has pending volume. The documentation is behind, even
        with document 7 covering the last message of document 2."""
        self.install_docs()
        write_json(
            self.sandbox.data / "conversations" / ("claude-code-" + DELAYS + ".json"),
            {
                "conversation": "c41e7a92-3f6d-4b1e-9a52-7d0e8c1b2f40",
                "code": DELAYS,
                "surface": "claude-code",
                "project": str(self.sandbox.project),
                "pending_tokens": 1200,
            },
        )
        output = self.resume().splitlines()
        self.assertIn(PT["resume_behind"].format(covered="M8-c41e7a92", code=DELAYS), output, "R61")

    def test_R61_without_data_folder(self):
        """Edge case: the data folder does not exist. The status uses only documents 2 and 7, and the command does not
        create the data folder."""
        self.install_docs()
        missing = self.sandbox.root / "dados-ausentes"
        output = self.resume(extra={"HOPPER_DOCUMENTATION_DATA": missing})
        self.assertEqual(output, DEFAULT_OUTPUT, "R61")
        self.assertFalse(missing.exists(), "R61: the command created the data folder")

    def test_R61_truncated_texts_and_more_conversations(self):
        """The current state is over 700 characters and the next step is over 500. Each ends at a whole word followed by
        "…", within the limit. With more than 5 other conversations, the list shows 5 and a line with how many are
        left."""
        doc = self.install_docs()
        d7 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d7"]
        long_one = " ".join(["O livro %d da ala norte segue atrasado desde agosto." % n for n in range(1, 31)])
        following = " ".join(
            ["Conferir o empréstimo do livro %d antes de fechar a tabela 2." % n for n in range(1, 21)]
        )
        text = reads(d7).replace(DELAY_STATE, long_one).replace(NEXT_DELAY, following)
        self.assertNotIn(DELAY_STATE, text)
        self.assertNotIn(NEXT_DELAY, text)
        d7.write_text(text, encoding="utf-8")
        source = doc / PT["conversations"] / "2026-12-04-e2f9a6b4"
        for n in range(1, 6):
            code = "%08x" % (0xA0000000 + n)
            destination = doc / PT["conversations"] / ("2026-11-%02d-%s" % (n, code))
            destination.mkdir()
            for file in source.iterdir():
                content = reads(file).replace(WORKSHOP, code).replace("2026-12-04", "2026-11-%02d" % n)
                (destination / file.name).write_text(content, encoding="utf-8")
        output = self.resume().splitlines()
        for label, original, limit in ((PT["resume_state"], long_one, 700), (PT["resume_next"], following, 500)):
            line = [l for l in output if l.startswith(label)]
            self.assertTrue(line, "R61: missing line " + label)
            body = line[0][len(label) :]
            self.assertTrue(
                body.endswith("…") and len(body) <= limit,
                "R61: %s cut at %d at most: %s" % (label, limit, json.dumps(body)),
            )
            self.assertTrue(
                original.startswith(body[:-1]) and original[len(body) - 1] == " ",
                "R61: corte fora de palavra em " + label,
            )
        others = output[output.index(PT["resume_others"]) + 1 :]
        self.assertEqual(len([l for l in others if l.startswith("- ")]), 5, "R61: other conversations")
        self.assertIn(PT["resume_more"].format(n=2), others, "R61")
        self.assertEqual(others[-1], PT["resume_how"], "R61")

    def test_R61_large_document_2(self):
        """Edge case: document 2 is tens of megabytes, with a part that is not UTF-8 in the middle. Over 5 runs, the
        median finishes within 1 second, and each run finds the last message."""
        doc = self.install_docs()
        d2 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d2"]
        text = reads(d2).encode("utf-8")
        middle = text.index("## M7-c41e7a92".encode("utf-8"))
        block = (
            "Linha de planilha colada na conversa, com o acervo de cada estante da ala norte.\n".encode("utf-8")
            * 140000
        )
        d2.write_bytes(text[:middle] + block + b"\xff\xfe\n" + block + b"\n" + text[middle:])
        self.assertGreater(d2.stat().st_size, 20 * 1024 * 1024)
        durations = []
        for _ in range(5):
            output, duration = self.timed_resume()
            self.assertEqual(output, DEFAULT_OUTPUT, "R61")
            durations.append(duration)
        self.assertLessEqual(statistics.median(durations), 1.0, "R61: durations in seconds: %r" % durations)

    def new_message(self, doc, folder, n, timestamp, text, code=DELAYS):
        """Appends 1 message to the conversation's document 2, in the document 2 format."""
        d2 = doc / PT["conversations"] / folder / PT["d2"]
        d2.write_text(
            reads(d2)
            + "\n## M%d-%s · %s · Usuário\n<!-- registros: %s-r%02d %s-r%02d -->\n\n%s\n"
            % (n, code, timestamp, code, n, code, n, text),
            encoding="utf-8",
        )

    def test_R61_order_by_last_message(self):
        """The most recent conversation is the one with the newest last message, not the one whose folder has the newest
        date. A conversation from 2026-12-08 that gets a message on 2026-12-11 moves to the top, with its
        documentation behind."""
        doc = self.install_docs()
        self.new_message(
            doc, "2026-12-08-5b80d3f1", 9, "2026-12-11 09:05 -03:00", "Rodei o conferir_novembro.sql.", code=DONATIONS
        )
        output = self.resume().splitlines()
        self.assertEqual(
            output[0],
            PT["resume_most_recent"].format(code=DONATIONS, tool="Codex", timestamp="2026-12-11 09:05 -03:00"),
            "R61",
        )
        self.assertIn(PT["resume_behind"].format(covered="M8-5b80d3f1", code=DONATIONS), output, "R61")
        self.assertEqual(
            output[-4:-1],
            [
                PT["resume_others"],
                "- c41e7a92 (Claude Code), 2026-12-10: " + SUBJECTS[DELAYS],
                "- e2f9a6b4 (Antigravity), 2026-12-04: " + SUBJECTS[WORKSHOP],
            ],
            "R61",
        )

    def test_R61_quoted_header_and_long_last_message(self):
        """Edge case: a message that quotes the headers of other messages, in sequence or not, does not change the last
        message, even when it is long."""
        doc = self.install_docs()
        d2 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d2"]
        blocks = reads(d2).split("\n## M")
        quoted = "Copiei os blocos antigos:\n\n## M" + "\n## M".join(blocks[1:5] + [blocks[8]])
        self.new_message(doc, "2026-12-10-c41e7a92", 9, "2026-12-10 15:30 -03:00", quoted)
        output = self.resume().splitlines()
        self.assertEqual(
            output[0],
            PT["resume_most_recent"].format(code=DELAYS, tool="Claude Code", timestamp="2026-12-10 15:30 -03:00"),
            "R61: quote",
        )
        self.assertIn(PT["resume_behind"].format(covered="M8-c41e7a92", code=DELAYS), output, "R61: quote")
        long_text = "Tabela colada pelo usuário, com o acervo de cada estante. " * 3000 + quoted
        self.new_message(doc, "2026-12-10-c41e7a92", 10, "2026-12-10 16:00 -03:00", long_text)
        output = self.resume().splitlines()
        self.assertEqual(
            output[0],
            PT["resume_most_recent"].format(code=DELAYS, tool="Claude Code", timestamp="2026-12-10 16:00 -03:00"),
            "R61: longa",
        )

    def test_R61_sources_at_paragraph_end(self):
        """The sources are removed from the end of each paragraph, also with a period after them, with a range written
        in English or with items in the list."""
        doc = self.install_docs()
        d7 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d7"]
        text = reads(d7).replace(
            "fecha a seção 4. (M6-c41e7a92 a M8-c41e7a92)",
            "fecha a seção 4 (M6-c41e7a92 to M8-c41e7a92).\n\nO livro 12 segue em reparo. (M3-c41e7a92, PD1-c41e7a92)",
        )
        self.assertNotEqual(text, reads(d7))
        d7.write_text(text, encoding="utf-8")
        output = self.resume().splitlines()
        self.assertIn(PT["resume_next"] + NEXT_DELAY + " O livro 12 segue em reparo.", output, "R61")

    def test_R61_unreadable_document(self):
        """Edge case: a document in the folder is not UTF-8 text, or document 2 does not exist. The command shows what
        it can read and does not exit with an error. Without the messages of document 2, the documentation does not
        count as up to date."""
        doc = self.install_docs()
        (doc / PT["conversations"] / "2026-12-08-5b80d3f1" / PT["d2"]).unlink()
        output = self.resume("--conversation", DONATIONS).splitlines()
        self.assertEqual(
            output[0], PT["resume_named"].format(code=DONATIONS, tool="Codex", timestamp="2026-12-08"), "R61"
        )
        self.assertIn(PT["resume_behind"].format(covered="M8-5b80d3f1", code=DONATIONS), output, "R61")
        for name in (PT["d7"], PT["d3"]):
            path = doc / PT["conversations"] / "2026-12-04-e2f9a6b4" / name
            path.write_bytes(path.read_bytes() + b"\xff\xfe")
        output = self.resume().splitlines()
        self.assertEqual(output[:6], DEFAULT_OUTPUT.splitlines()[:6], "R61")
        self.assertTrue([l for l in output if l.startswith("- e2f9a6b4 (Antigravity), 2026-12-04")], "R61")

    def test_R61_document_2_with_windows_line_endings(self):
        """Edge case: document 2 was converted to `\r\n` line endings. The last message is the same one the document 2
        reader finds."""
        doc = self.install_docs()
        d2 = doc / PT["conversations"] / "2026-12-10-c41e7a92" / PT["d2"]
        d2.write_bytes(d2.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.resume(), DEFAULT_OUTPUT, "R61")
