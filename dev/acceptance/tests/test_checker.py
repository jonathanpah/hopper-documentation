"""Tests for the documentation checker and its cases, without running the program.

The `valid` folder passes F1 to F8 and F10, and so does `valid-en`, in English. Each `invalid-F<n>` folder fails
check F<n>; the other checks may only fail because the same object is missing, and each such exception is listed in
`SAME_OBJECT` with its reason. `valid-scenario` passes F1 to F10 with the scenario and the given conversation, and
the other conversation in the folder, which repeats the scenario messages without the items, fails F9."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import CASES, ROOT, reads

CHECKER = ROOT / "dev" / "acceptance" / "checker.py"
SCRIPT = ROOT / "dev" / "acceptance" / "scenario.json"
SCRIPT_CONVERSATION = "5e1a9c07"
SCRIPT_OTHER_CONVERSATION = "a1b2c3d4"
VALID_D7 = "conversas/2026-03-14-3f9c2a71/7-handoff.md"
# Extra failures accepted because the same object as the defect is missing.
SAME_OBJECT = {"invalid-F1": {"F5": "without the conversation's document 7, F5 finds no document 7"}}


def failed_ones(output):
    return set(re.findall(r"^(F\d+): failed\s*$", output, flags=re.M))


class Checker(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="conferidor-"))
        self.addCleanup(shutil.rmtree, str(self.root), True)

    def case(self, name):
        folder = self.root / name
        shutil.copytree(str(CASES / "checker" / name), str(folder))
        return folder

    def matches_expected(self, folder, language="pt-br", conversation=None):
        args = [sys.executable, str(CHECKER), str(folder), "--language", language]
        if conversation:
            args += ["--scenario", str(SCRIPT), "--conversation", conversation]
        return subprocess.run(args, capture_output=True, text=True, timeout=120)

    def test_valid_cases(self):
        """`valid` and `valid-en` pass F1 to F8 and F10, with F9 out of the total; `valid-scenario` passes F1 to F10."""
        for name, language, conversation, total in (
            ("valid", "pt-br", None, 9),
            ("valid-en", "en", None, 9),
            ("valid-scenario", "pt-br", SCRIPT_CONVERSATION, 10),
        ):
            with self.subTest(case=name):
                r = self.matches_expected(self.case(name), language, conversation)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(failed_ones(r.stdout), set(), r.stdout)
                self.assertRegex(r.stdout, r"\b%d\b.*\b%d\b.*\b0\b" % (total, total), "total of checks")

    def test_each_invalid_case_fails_its_own_rule(self):
        """Each `invalid-F<n>` exits with code 1 and fails F<n>; other failures only because of the same object."""
        names = sorted(p.name for p in (CASES / "checker").iterdir() if p.name.startswith("invalid-F"))
        self.assertEqual(
            sorted({re.match(r"invalid-(F\d+)", n).group(1) for n in names}, key=lambda f: int(f[1:])),
            ["F%d" % n for n in range(1, 11)],
            "one invalid case per check",
        )
        for name in names:
            with self.subTest(case=name):
                rule_id = re.match(r"invalid-(F\d+)", name).group(1)
                conversation = SCRIPT_CONVERSATION if rule_id == "F9" else None
                r = self.matches_expected(self.case(name), conversation=conversation)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual(failed_ones(r.stdout), {rule_id} | set(SAME_OBJECT.get(name, {})), r.stdout)

    def test_copy_only_folder_leaves_F3_and_F5_out_of_the_total(self):
        """R58 and R59: when no conversation in the folder went through the writer, each one only has document 2, and F3
        and F5 show as "not applicable". With 1 document 3 without document 7, F5 fails again."""
        folder = self.case("valid")
        conversation = folder / "conversas" / "2026-03-14-3f9c2a71"
        text3 = reads(conversation / "3-conversa-simplificada.md")
        for name in ("3-conversa-simplificada.md", "7-handoff.md"):
            (conversation / name).unlink()
        r = self.matches_expected(folder)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("F3: not applicable", r.stdout)
        self.assertIn("F5: not applicable", r.stdout)
        self.assertRegex(r.stdout, r"\b7\b.*\b7\b.*\b0\b", "total of checks")
        (conversation / "3-conversa-simplificada.md").write_text(text3, encoding="utf-8")
        self.assertIn("F5: failed", self.matches_expected(folder).stdout)

    def test_F2_header_without_comment_fails(self):
        r = self.matches_expected(self.case("invalid-F2-no-records"))
        self.assertIn("F2: failed", r.stdout)
        self.assertIn("M6 without the records comment", r.stdout)

    def test_F5_accepts_extra_heading_and_requires_order(self):
        folder = self.case("valid")
        d7 = folder / VALID_D7
        text = reads(d7).replace("## Próximo passo", "## Detalhe adicional\n\nTexto curto.\n\n## Próximo passo")
        d7.write_text(text, encoding="utf-8")
        self.assertEqual(self.matches_expected(folder).returncode, 0)
        d7.write_text(
            text.replace("## Objetivo", "## Lacunas").replace("## Como retomar", "## Objetivo"), encoding="utf-8"
        )
        self.assertIn("F5: failed", self.matches_expected(folder).stdout)

    def test_F7_counts_lists_and_document_totals(self):
        folder = self.case("valid")
        d4 = folder / "4-decisoes.md"
        d4.write_text(reads(d4) + "\n" + " ".join(["palavra"] * 26) + ".\n", encoding="utf-8")
        self.assertIn("F7: passed", self.matches_expected(folder).stdout)
        d7 = folder / VALID_D7
        d7.write_text(reads(d7) + "\n- " + " ".join(["palavra"] * 45) + ".\n", encoding="utf-8")
        self.assertIn("F7: failed", self.matches_expected(folder).stdout)

    def test_F9_named_conversation_and_substitution(self):
        """F9 checks the given conversation: the other conversation in the folder fails; "substituída por" a missing
        item fails F4."""
        folder = self.case("valid-scenario")
        r = self.matches_expected(folder, conversation=SCRIPT_OTHER_CONVERSATION)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(failed_ones(r.stdout), {"F9"}, r.stdout)
        r = self.matches_expected(folder, conversation="00000000")
        self.assertIn("F9: failed", r.stdout)
        d4 = folder / "4-decisoes.md"
        d4.write_text(
            reads(d4).replace("substituída por D1-5e1a9c07", "substituída por D99-5e1a9c07"), encoding="utf-8"
        )
        self.assertIn("F4: failed", self.matches_expected(folder, conversation=SCRIPT_CONVERSATION).stdout)

    def test_F9_inverted_decision_and_conversation_without_writer(self):
        """R41 and R53: with the scenario, the D item of message 1 must record the decision to use the color blue, not
        the opposite, and the scenario conversation needs documents 3 and 7, even when another conversation in the
        folder has them."""
        folder = self.case("valid-scenario")
        d4 = folder / "4-decisoes.md"
        original = reads(d4)
        d4.write_text(original.replace("Usar a cor azul", "Não usar a cor azul"), encoding="utf-8")
        r = self.matches_expected(folder, conversation=SCRIPT_CONVERSATION)
        self.assertEqual(failed_ones(r.stdout), {"F9"}, r.stdout)
        d4.write_text(original, encoding="utf-8")
        conversation = next((folder / "conversas").glob("*-" + SCRIPT_CONVERSATION))
        for name in ("3-conversa-simplificada.md", "7-handoff.md"):
            (conversation / name).unlink()
        r = self.matches_expected(folder, conversation=SCRIPT_CONVERSATION)
        self.assertIn("F9: failed", r.stdout)
        self.assertIn("7-handoff.md", r.stdout)

    def test_F9_inversion_before_and_after_the_color(self):
        """R41: an inversion of the decision fails F9 before or after the color, and a negation that protects the
        decision passes."""
        for n, (text, passes) in enumerate(
            (
                ("A cor azul não será usada no painel.", False),
                ("Evitar a cor azul no painel.", False),
                ("A cor do painel não será azul.", False),
                ("O painel será verde em vez de azul.", False),
                ("Usar azul e não usar vermelho no painel.", True),
                ("Não mudar a decisão de usar a cor azul no painel.", True),
            )
        ):
            with self.subTest(text=text):
                folder = self.root / ("roteiro-%d" % n)
                shutil.copytree(str(CASES / "checker" / "valid-scenario"), str(folder))
                d4 = folder / "4-decisoes.md"
                d4.write_text(reads(d4).replace("Usar a cor azul no painel.", text, 1), encoding="utf-8")
                r = self.matches_expected(folder, conversation=SCRIPT_CONVERSATION)
                self.assertEqual(failed_ones(r.stdout), set() if passes else {"F9"}, r.stdout)

    def test_F9_script_inversions_in_both_languages(self):
        """R41: the scenario inversions in both languages, in both directions of the negation, with the decision read by
        sentences and clauses."""
        sys.path.insert(0, str(ROOT / "dev" / "acceptance"))
        import checker

        rule = json.loads(reads(SCRIPT))["assertions"]["document_4"]
        cases = {
            "pt-br": (
                ("Decidimos usar a cor azul no painel.", True),
                ("Não mudar a decisão de usar azul.", True),
                ("Sem mudar o padrão, usar azul.", True),
                ("Usar azul; não usar vermelho.", True),
                ("Usar azul e não usar vermelho no painel.", True),
                ("Não usar vermelho, usar azul.", True),
                ("A cor azul não será usada.", False),
                ("A cor do painel não será azul.", False),
                ("Decidimos não usar azul.", False),
                ("Deixar de usar azul.", False),
                ("Painel sem azul.", False),
                ("Azul descartado.", False),
                ("O painel será verde em vez de azul.", False),
                ("Não usar vermelho e azul.", False),
                ("Azul (rejeitado).", False),
                ("Não usar vermelho. Azul.", True),
                ("O painel será verde, não azul.", False),
                ("Vermelho descartado. Usar azul.", True),
                ("Azul: descartado.", False),
            ),
            "en": (
                ("Use blue in the panel.", True),
                ("Do not change the decision to use blue.", True),
                ("Without changing the default, use blue.", True),
                ("Use blue and do not use red.", True),
                ("Do not use red, use blue.", True),
                ("Blue will not be used.", False),
                ("The panel will not be blue.", False),
                ("We decided not to use blue.", False),
                ("Avoid blue.", False),
                ("No blue in the panel.", False),
                ("Blue was rejected.", False),
                ("The panel will be blue no longer.", False),
                ("The panel will be green instead of blue.", False),
                ("Do not use red and blue.", False),
                ("Blue (rejected).", False),
                ("Do not use red. Blue.", True),
                ("The panel will be green, not blue.", False),
                ("Red was rejected. Use blue.", True),
                ("Blue: rejected.", False),
            ),
        }
        for language, listing in cases.items():
            verification = checker.Verification.__new__(checker.Verification)
            verification.language = language
            for text, passes in listing:
                with self.subTest(language=language, text=text):
                    self.assertIs(verification.expected_meaning(text, rule), passes)

    def test_F4_whole_source_and_status(self):
        """R35, R40 and the item format: a source without a message, with an inverted range, with 2 codes or with the
        item itself, a range out of form, a status without the identifier its prefix requires and a replacement by
        the item itself fail F4."""
        for n, swap in enumerate(
            (
                ("vigente", "revogada em ontem"),
                ("Origem: M1-3f9c2a71", "Origem: xyz"),
                ("Origem: M1-3f9c2a71", "Origem: D1-3f9c2a71"),
                ("Origem: M1-3f9c2a71", "Origem: M6-3f9c2a71 a M1-3f9c2a71"),
                ("Origem: M1-3f9c2a71", "Origem: M1-3f9c2a71 a M2-00000000"),
                ("Origem: M1-3f9c2a71", "Origem: M1-3f9c2a71, D1-3f9c2a71"),
                ("rodada: M1-3f9c2a71 a M6-3f9c2a71", "rodada: ontem"),
                ("rodada: M1-3f9c2a71 a M6-3f9c2a71", "rodada: M6-3f9c2a71 a M1-3f9c2a71"),
                ("vigente", "substituída por D1-3f9c2a71"),
            )
        ):
            with self.subTest(swap=swap):
                folder = self.root / ("valida-%d" % n)
                shutil.copytree(str(CASES / "checker" / "valid"), str(folder))
                d4 = folder / "4-decisoes.md"
                self.assertIn(swap[0], reads(d4))
                d4.write_text(reads(d4).replace(swap[0], swap[1], 1), encoding="utf-8")
                self.assertIn("F4: failed", self.matches_expected(folder).stdout)


if __name__ == "__main__":
    unittest.main()
