"""Unit tests for the document format of each language, and for reading the English documents of 3.4.0 and older,
which used the Portuguese range word, the Portuguese records keyword and another name for document 5 (C36)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from load import LANGUAGE, N

CODE = "3f9c2a71"
OLD_DOCUMENT_5 = "# Implemented functions\n\n### F1-3f9c2a71\nExport button.\n\n- Source: M1-3f9c2a71\n"


class Language(unittest.TestCase):
    def setUp(self):
        self.addCleanup(N.use_language, LANGUAGE)
        self.folder = Path(tempfile.mkdtemp(prefix="hopper-unit-tests-format-"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def test_range_word_and_records_keyword(self):
        """R21, R33 and R35: English documents write `to` and `records`, Portuguese ones `a` and `registros`."""
        message = {"time": "2026-03-14T15:00:00Z", "author": "User", "text": "Hi.", "first": "u1", "last": "u1"}
        for language, word, keyword in (("en", "to", "records"), ("pt-br", "a", "registros")):
            with self.subTest(language=language):
                N.use_language(language)
                self.assertEqual(N.range_of(CODE, 3, 7), "M3-%s %s M7-%s" % (CODE, word, CODE))
                self.assertIn("\n<!-- %s: u1 u1 -->\n" % keyword, N.message_block(1, CODE, message))

    def test_document_2_with_both_keywords(self):
        """R20 and R21: a document 2 started with `registros` and continued with `records` keeps all its messages."""
        N.use_language("en")
        path = self.folder / N.T["d2"]
        path.write_text(
            "# Full conversation · %s\n\n"
            "## M1-%s · 2026-03-14 15:00 +00:00 · User\n<!-- registros: u1 u1 -->\n\nOld.\n\n"
            "## M2-%s · 2026-03-14 15:01 +00:00 · Claude\n<!-- records: a1 a2 -->\n\nNew.\n" % (CODE, CODE, CODE),
            encoding="utf-8",
        )
        messages = N.Document2(path).messages()
        self.assertEqual([(m["n"], m["first"], m["last"]) for m in messages], [(1, "u1", "u1"), (2, "a1", "a2")])
        self.assertEqual(N.last_document_2_message(path.read_text(encoding="utf-8"), CODE)[0], 2)

    def test_document_3_block_written_with_the_old_word(self):
        """R33: a range that document 3 already has with " a " is not written again with " to "."""
        N.use_language("en")
        path = self.folder / N.T["d3"]
        old = "# Simplified conversation · %s\n\n## M1-%s a M4-%s\n\n**Subject: export.**\n\nText. (M1-%s)\n\n" % (
            CODE,
            CODE,
            CODE,
            CODE,
        )
        path.write_text(old, encoding="utf-8")
        response = {"nothing_relevant": True, "simplified_conversation": ""}
        N.write_document_3(self.folder, CODE, response, 1, 4, {})
        self.assertEqual(path.read_text(encoding="utf-8"), old)
        self.assertEqual(N.last_covered(self.folder), 4)
        N.write_document_3(self.folder, CODE, response, 5, 6, {})
        self.assertIn("\n## M5-%s to M6-%s\n" % (CODE, CODE), path.read_text(encoding="utf-8"))
        self.assertEqual(N.last_covered(self.folder), 6)

    def test_old_document_5_is_read_and_then_renamed(self):
        """R34 and C36: an English folder with only `5-functions.md` reads it, and the next write renames it to
        `5-completed-work.md` with the current title, keeping the items."""
        N.use_language("en")
        (self.folder / "1-index.md").write_text("# Documentation index\n", encoding="utf-8")
        old = self.folder / "5-functions.md"
        old.write_text(OLD_DOCUMENT_5, encoding="utf-8")
        self.assertEqual(N.folder_documents(self.folder)["F"], old)
        self.assertEqual(N.next_number(self.folder, "F", CODE), 2)
        N.ensure_shared_documents(self.folder)
        new = self.folder / "5-completed-work.md"
        self.assertFalse(old.exists())
        self.assertEqual(N.folder_documents(self.folder)["F"], new)
        self.assertEqual(
            new.read_text(encoding="utf-8"), "# Completed work" + OLD_DOCUMENT_5[len("# Implemented functions") :]
        )
        self.assertEqual(N.next_number(self.folder, "F", CODE), 2)

    def test_old_document_5_alone_gives_the_language(self):
        """R48: a folder interrupted before the index, with only the old English document 5, is an English folder."""
        (self.folder / "5-functions.md").write_text(OLD_DOCUMENT_5, encoding="utf-8")
        self.assertEqual(N.folder_language(self.folder, {"language": "pt-br"}), "en")

    def test_both_names_keep_the_new_one(self):
        """C36: when both files exist, the new one is used and the old one stays untouched."""
        N.use_language("en")
        old, new = self.folder / "5-functions.md", self.folder / "5-completed-work.md"
        old.write_text(OLD_DOCUMENT_5, encoding="utf-8")
        new.write_text("# Completed work\n", encoding="utf-8")
        N.ensure_shared_documents(self.folder)
        self.assertEqual(old.read_text(encoding="utf-8"), OLD_DOCUMENT_5)
        self.assertEqual(new.read_text(encoding="utf-8"), "# Completed work\n")
        self.assertEqual(N.folder_documents(self.folder)["F"], new)

    def test_portuguese_folder_is_not_touched(self):
        """C36: the rename applies only to English folders; a Portuguese folder keeps `5-funcoes.md`."""
        N.use_language("pt-br")
        N.ensure_shared_documents(self.folder)
        self.assertTrue((self.folder / "5-funcoes.md").exists())
        self.assertFalse((self.folder / "5-completed-work.md").exists())


if __name__ == "__main__":
    unittest.main()
