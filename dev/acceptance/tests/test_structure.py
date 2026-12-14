"""Acceptance tests for structure, skill, language and package (R01 to R04, R19, R48 and R50)."""

import os
import re
import unittest

from support import (
    CASES,
    LANGUAGE,
    PACKAGE,
    ROOT,
    SKILL,
    TEXT,
    MEASURED_ENVIRONMENT,
    AcceptanceCase,
    case,
    copy_cases,
    copy_folder,
    write_json,
    inventory,
    items,
    json_of,
    reads,
    records_of,
    sha256,
    user,
)

SKILL_SECTIONS = ["What the skill produces", "How the skill runs"]
SKILL_DESCRIPTION = (
    "Documents the current conversation in 7 documents (index, full conversation, simplified conversation, "
    "decisions, completed work, pending items and handoff) in the project's docs-by-hopper-documentation "
    "folder, and shows where earlier work stopped. The plugin already copies every conversation and writes the "
    "other documents by itself when the conversation grows or stops, so use this skill only when the user "
    "explicitly asks, in any language, to document or record this conversation or session, save progress, write a"
    ' handoff or save what is needed to continue in a new session, as in "document this conversation", "documente'
    ' a conversa" or "faça o handoff", or asks to continue or resume work from an earlier conversation or '
    'session, as in "where did we stop?", "vamos continuar" or "onde paramos?". Do not use when the message only '
    "mentions, discusses or tests documentation, states a decision, asks to document code, asks to go on with a "
    "task already in progress in this conversation, or asks to explain, review or edit this skill. When in doubt,"
    " do not use it."
)
NAMES = {
    "pt-br": ("1-indice.md", "4-decisoes.md", "conversas"),
    "en": ("1-index.md", "4-decisions.md", "conversations"),
}
RUNNING_AS_ROOT = os.name == "posix" and os.geteuid() == 0


class Structure(AcceptanceCase):
    def tree(self, sandbox=None):
        sandbox = sandbox or self.sandbox
        return sorted(str(p.relative_to(sandbox.doc)) for p in sandbox.doc.rglob("*") if p.is_file())

    def test_R01_first_run_creates_the_documentation_folder(self):
        """In an empty folder, 1 run creates documents 1, 4, 5 and 6, the conversations subfolder and the conversation
        folder with documents 2, 3 and 7, in the documented tree."""
        c = self.sandbox.install("claude-code")
        self.success(self.sandbox.run(c, responses=[self.sandbox.response("responses/claude-code-run")]), "R01")
        conversation = TEXT["conversations"] + "/" + c.date + "-" + c.code + "/"
        self.assertEqual(
            self.tree(),
            sorted(
                [
                    TEXT["d1"],
                    TEXT["d4"],
                    TEXT["d5"],
                    TEXT["d6"],
                    conversation + TEXT["d2"],
                    conversation + TEXT["d3"],
                    conversation + TEXT["d7"],
                ]
            ),
            "R01",
        )
        for n in (1, 4, 5, 6):
            self.assertTrue(
                reads(self.sandbox.d(n)).startswith("# " + TEXT["title_d" + str(n)] + "\n"), "R01: title " + str(n)
            )

    @unittest.skipIf(RUNNING_AS_ROOT, "the root user can write to a folder without write permission")
    def test_R01_read_only_project_folder(self):
        """Edge case: the run fails with a reason, nothing is written to the project folder, and the failure goes only
        to the run log."""
        c = self.sandbox.install("claude-code")
        self.sandbox.project.chmod(0o555)
        try:
            r = self.sandbox.run(c)
        finally:
            self.sandbox.project.chmod(0o755)
        self.assertNotEqual(r.returncode, 2, "R01")
        self.assertEqual(sorted(os.listdir(str(self.sandbox.project))), [], "R01: the run wrote to the project folder")
        failures = [x for x in self.sandbox.runs() if x.get("result") == TEXT["res_failed"]]
        self.assertTrue(
            failures and all(x.get("reason") for x in failures), "R01: failure without a reason in the run log"
        )

    def test_R02_conversation_folder_and_documents_3_and_7(self):
        """The conversation folder has the date of the 1st message and document 2. Documents 3 and 7 only come with a
        run with a new segment written by the writer."""
        c = self.sandbox.install("claude-code")
        r = self.sandbox.run(c, responses=[self.sandbox.response("failure")])
        self.assertNotEqual(r.returncode, 2, "R02")
        self.assertTrue(c.folder().is_dir(), "R02: " + repr(self.tree()))
        self.assertTrue(c.d(2).is_file(), "R02: document 2 missing after the copy")
        self.assertFalse(c.d(3).exists(), "R02: document 3 without a writing run")
        self.assertFalse(c.d(7).exists(), "R02: document 7 without a writing run")
        sandbox = self.new_environment()
        c = sandbox.install("claude-code")
        self.success(sandbox.run(c, responses=[sandbox.response("responses/claude-code-run")]), "R02")
        for n in (2, 3, 7):
            self.assertTrue(c.d(n).is_file(), "R02: document %d missing" % n)

    def test_R02_first_message_date_near_midnight_uses_local_timezone(self):
        """Edge cases: the folder date is the date of the 1st message, in the machine's time zone, not the date of the
        run."""
        session = "aaaa1111-0000-4000-8000-000000000001"
        c = self.sandbox.claude_conversation(
            session,
            [
                user("n1", "Message close to midnight.", "2026-03-14T23:59:30.000Z"),
                user("n2", "Mensagem do dia seguinte.", "2026-03-15T00:00:30.000Z"),
            ],
        )
        self.sandbox.run(c)
        self.assertTrue(
            (self.sandbox.doc / TEXT["conversations"] / "2026-03-14-aaaa1111" / TEXT["d2"]).is_file(),
            "R02: " + repr(self.tree()),
        )
        self.assertFalse((self.sandbox.doc / TEXT["conversations"] / "2026-03-15-aaaa1111").exists(), "R02")
        sandbox = self.new_environment()
        session = "aaaa2222-0000-4000-8000-000000000002"
        c = sandbox.claude_conversation(session, [user("tz1", "Conversa no fuso local.", "2026-03-15T01:00:00.000Z")])
        sandbox.run(c, extra={"TZ": "America/Sao_Paulo"})
        folder = sandbox.doc / TEXT["conversations"] / "2026-03-14-aaaa2222"
        self.assertTrue((folder / TEXT["d2"]).is_file(), "R02: " + repr(self.tree(sandbox)))
        self.assertIn("2026-03-14 22:00 -03:00", reads(folder / TEXT["d2"]), "R02: time in the machine's time zone")

    def test_R02_code_collision_uses_12_characters(self):
        """Edge case: 2 conversations in the same folder with the same 8-character code. The newer one uses 12
        hexadecimal characters (C05), and the fact goes to `notes` in the run log."""
        c = self.sandbox.install("claude-code")
        self.sandbox.run(c)
        self.assertTrue(c.d(2).is_file(), "R02")
        another = "3f9c2a71-abcd-4000-8000-000000000001"
        new = self.sandbox.claude_conversation(
            another,
            [user("col1", "Another conversation with the same start.", "2026-03-15T10:00:00.000Z")],
            date="2026-03-15",
        )
        self.sandbox.run(new)
        folder = self.sandbox.doc / TEXT["conversations"] / "2026-03-15-3f9c2a71abcd"
        self.assertTrue((folder / TEXT["d2"]).is_file(), "R02: " + repr(self.tree()))
        self.assertIn("M1-3f9c2a71abcd", reads(folder / TEXT["d2"]), "R02: message identifier with 12 characters")
        self.assertTrue(
            any(x.get("conversation") == another and x.get("notes") for x in self.sandbox.runs()),
            "R02: collision without a note",
        )

    def test_R03_writes_only_to_documentation_and_data_folders(self):
        """1 full run of each adapter, with the fake writer. No file is created or changed outside the documentation
        folder and the data folder. The fake writer's log stands in for the tool's configuration folder."""
        for name in copy_cases():
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                (sandbox.project / "fonte.txt").write_text("project content\n", encoding="utf-8")
                outside = [sandbox.doc, sandbox.data, sandbox.fake_record, sandbox.responses]
                sandbox.low_limit(1)
                neutral = sandbox.neutral()
                before = inventory(sandbox.root, outside)
                r = sandbox.check(c.hook_input(), responses=[neutral])
                self.success(r, "R03")
                self.run_finished("R03", sandbox, c)
                after = inventory(sandbox.root, outside)
                changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
                self.assertEqual(changed, [], "R03: files created or changed outside the 2 folders")

    def test_R04_version_2_folder(self):
        """Upgrade from a 2.x folder: the run continues document 2 from the anchor, numbers the new decision D2, keeps
        the files of the old format and the Codex plugin's folder, and document 1 lists both conversations."""
        upgrade_case = json_of(CASES / "structure" / "case.json")
        copy_folder(CASES / "structure" / LANGUAGE / "project", self.sandbox.project)
        protected_ones = [self.sandbox.project / a for a in upgrade_case["old"]]
        openai = self.sandbox.project / upgrade_case["openai_folder"]
        protected_before = {str(p): sha256(p) for p in protected_ones}
        before_openai = inventory(openai)
        c = self.sandbox.install("claude-code")
        self.sandbox.append_claude(
            c.conversation, records_of(CASES / "copy" / "claude-code" / case("claude-code")["second_run"])
        )
        d2_before = c.d(2).read_bytes()
        self.success(self.sandbox.run(c, responses=[self.sandbox.response(upgrade_case["response"])]), "R04")
        d2 = c.d(2).read_bytes()
        self.assertTrue(d2.startswith(d2_before), "R04: the 2.x document 2 changed")
        new_one = d2[len(d2_before) :].decode("utf-8")
        self.assertEqual(
            new_one.strip() + "\n",
            reads(CASES / "copy" / "claude-code" / ("expected-m7-" + LANGUAGE + ".md")).lstrip("\n"),
            "R04: document 2 must only get the messages after the anchor",
        )
        decisions = [i["id"] for i in items(reads(self.sandbox.d(4)))]
        self.assertIn("D2-" + c.code, decisions, "R04: the new decision continues the numbering")
        self.assertEqual(decisions.count("D1-" + c.code), 1, "R04")
        self.assertIn("D1-" + upgrade_case["codex_code"], decisions, "R04: items of the other conversation")
        self.assertEqual({str(p): sha256(p) for p in protected_ones}, protected_before, "R04: formato antigo alterado")
        self.assertEqual(inventory(openai), before_openai, "R04: docs-by-hopper-documentation-openai alterada")
        index = reads(self.sandbox.d(1))
        for file in upgrade_case["old"]:
            self.assertNotIn(os.path.basename(file), index, "R04: document 1 mentions the old format")
        self.assertNotIn(upgrade_case["openai_folder"], index, "R04")
        lines = {
            code: line
            for line in index.splitlines()
            for code in (c.code, upgrade_case["codex_code"])
            if line.startswith("| [" + code + "]")
        }
        self.assertEqual(
            sorted(lines), sorted([c.code, upgrade_case["codex_code"]]), "R04: conversations of document 1"
        )
        columns = [x.strip() for x in lines[upgrade_case["codex_code"]].strip("|").split("|")]
        self.assertEqual(columns[1], TEXT["not_reported_f"], "R04: Tool column of the conversation without the line")
        self.assertEqual(
            columns[6].rstrip(".").lower(),
            upgrade_case["codex_subject"][LANGUAGE].lower(),
            "R04: subject from the last block of document 3",
        )
        self.assertEqual([x.strip() for x in lines[c.code].strip("|").split("|")][1], c.tool, "R04")
        if LANGUAGE == "en":
            self.english_folder_of_3_4_0(c, d2_before.decode("utf-8"), new_one)

    def english_folder_of_3_4_0(self, c, d2_before, d2_new):
        """C36: up to 3.4.0, English folders named document 5 `5-functions.md`, wrote ranges with "a" and the records
        comment with `registros`, as this case does. The run renames document 5 and gives it the current title,
        keeps the old content and writes the new content in the current form."""
        old = self.sandbox.doc / "5-functions.md"
        self.assertFalse(old.exists(), "C36: 5-functions.md was not renamed")
        d5 = reads(self.sandbox.d(5))
        self.assertTrue(d5.startswith("# %s\n" % TEXT["title_d5"]), "C36: title of document 5")
        self.assertIn("### F1-%s\n" % c.code, d5, "C36: items of the old document 5")
        self.assertIn("\n<!-- registros: ", d2_before, "C36: the case must start with the old keyword")
        self.assertNotIn("<!-- registros: ", d2_new, "C36: new messages use the current keyword")
        d3 = reads(c.d(3))
        self.assertIn("\n## M1-%s a M6-%s\n" % (c.code, c.code), d3, "C36: the old block stays")
        self.assertIn("\n## M7-%s to M7-%s\n" % (c.code, c.code), d3, "C36: the new block uses to")
        self.assertIn("- %s: %s to %s\n" % (TEXT["range"], c.M(7), c.M(7)), reads(self.sandbox.d(4)), "C36: run range")

    def test_R04_codex_conversation_documented_by_version_2(self):
        """Edge case: a Codex conversation already documented in docs-by-hopper-documentation-openai/ gets a new folder
        in docs-by-hopper-documentation/, copied from the 1st message, and the old folder stays as it is."""
        upgrade_case = json_of(CASES / "structure" / "case.json")
        copy_folder(
            CASES / "structure" / LANGUAGE / "project" / upgrade_case["openai_folder"],
            self.sandbox.project / upgrade_case["openai_folder"],
        )
        before = inventory(self.sandbox.project / upgrade_case["openai_folder"])
        c = self.sandbox.install("codex")
        self.sandbox.run(c)
        self.assertTrue(c.d(2).is_file(), "R04")
        self.assertIn("## M1-" + c.code + " · ", reads(c.d(2)), "R04: copy from the 1st message")
        self.assertEqual(inventory(self.sandbox.project / upgrade_case["openai_folder"]), before, "R04")


def yaml_description(header):
    """Value of `description` in the YAML header, as a plain line, quoted or as a block (`>`, `>-`, `|`)."""
    lines = header.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"description:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1).strip()
        if value in ("", ">", ">-", "|", "|-"):
            parts = []
            for next_one in lines[i + 1 :]:
                if next_one[:1] not in (" ", "\t"):
                    break
                parts.append(next_one.strip())
            return " ".join(parts)
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        return value
    return None


class Skill(unittest.TestCase):
    def test_R19_skill_md_has_sections_and_under_500_lines(self):
        """The 2 sections required by R19, fewer than 500 lines, and the documented name and description (C15)."""
        text = reads(SKILL / "SKILL.md")
        self.assertLess(len(text.splitlines()), 500, "R19")
        for section in SKILL_SECTIONS:
            self.assertRegex(text, r"(?m)^#+ " + re.escape(section) + r"\s*$", "R19: section " + section)
        header = re.match(r"---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(header, "R19: SKILL.md without a header")
        self.assertRegex(header.group(1), r"(?m)^name: hopper-documentation\s*$", "R19")
        self.assertEqual(yaml_description(header.group(1)), SKILL_DESCRIPTION, "R19: description")


class Language(AcceptanceCase):
    def test_R48_language_from_config_and_existing_folder(self):
        """Without the `language` key, a new folder comes out in English; with `language`, in the chosen language. A
        folder that already has documents keeps their language when `language` changes, without creating documents in
        the other language."""
        for configured, expected in ((None, "en"), ("pt-br", "pt-br"), ("en", "en")):
            with self.subTest(language=configured):
                sandbox = self.new_environment()
                # The run rewrites config.json from default_config, with the low limit.
                sandbox.default_config.pop("language")
                if configured:
                    sandbox.default_config["language"] = configured
                neutral = sandbox.responses / ("neutra-" + expected + ".json")
                write_json(neutral, {"neutral": expected})
                c = sandbox.install("claude-code")
                self.success(sandbox.run(c, responses=[neutral]), "R48")
                other = "pt-br" if expected == "en" else "en"
                self.assertLessEqual(set(NAMES[expected]), set(os.listdir(str(sandbox.doc))), "R48: " + expected)
                self.assertFalse(
                    set(NAMES[other]) & set(os.listdir(str(sandbox.doc))), "R48: documents in both languages"
                )
                sandbox.default_config["language"] = other
                sandbox.append_second_run(c)
                self.success(sandbox.run(c, responses=[neutral]), "R48")
                self.assertLessEqual(set(NAMES[expected]), set(os.listdir(str(sandbox.doc))), "R48")
                self.assertFalse(
                    set(NAMES[other]) & set(os.listdir(str(sandbox.doc))), "R48: the folder changed language"
                )


class Package(unittest.TestCase):
    def test_R50_manifests_and_marketplaces(self):
        """The 4 package manifests with name and version, the hook files each one points to and the 3 marketplace
        catalogs."""
        editor_field = MEASURED_ENVIRONMENT.get("cursor_plugin_hook_field", "hooks")
        for package in (PACKAGE.name,):
            base = ROOT / package
            manifests = {}
            for name in (".claude-plugin", ".codex-plugin", ".cursor-plugin", ".antigravity-plugin"):
                self.assertTrue(
                    (base / name / "plugin.json").is_file(), "R50: " + package + "/" + name + "/plugin.json"
                )
                manifests[name] = json_of(base / name / "plugin.json")
            for name, m in manifests.items():
                self.assertEqual(m.get("name"), "hopper-documentation", "R50: " + package + "/" + name)
                self.assertEqual(m.get("version"), "3.6.2", "R50: " + package + "/" + name)
            self.assertEqual(manifests[".claude-plugin"].get("hooks"), "./hooks/claude-code.json", "R50")
            self.assertNotIn(
                "hooks",
                manifests[".codex-plugin"],
                "R50: the Codex hook lives in the account's hooks.json, not in the plugin (R63)",
            )
            self.assertEqual(manifests[".codex-plugin"].get("skills"), "./skills/", "R50")
            self.assertEqual(manifests[".cursor-plugin"].get(editor_field), "./hooks/grok-build-editor.json", "R50")
            self.assertNotIn("hooks", manifests[".antigravity-plugin"], "R50: Antigravity uses the root hooks.json")
            for file in ("hooks.json", "hooks/claude-code.json", "hooks/codex.json", "hooks/grok-build-editor.json"):
                self.assertTrue((base / file).is_file(), "R50: " + package + "/" + file)
            for marketplace, destination in (
                (".agents/plugins/marketplace.json", "./"),
                (".claude-plugin/marketplace.json", "./"),
            ):
                self.check_marketplace(base / marketplace, destination)
        self.check_marketplace(ROOT / ".agents" / "plugins" / "marketplace.json", "./hopper-documentation")

    def test_R50_codex_listing_fields_and_package_files(self):
        """The listing fields of the Codex manifest, the images they name, the Antigravity logo, and the README,
        security policy and .codexignore that plugin lists look for in the package (C38)."""
        base = ROOT / PACKAGE.name
        interface = json_of(base / ".codex-plugin" / "plugin.json").get("interface") or {}
        for field in ("displayName", "shortDescription"):
            value = interface.get(field) or ""
            self.assertTrue(0 < len(value) <= 30, "R50: interface." + field + " has 1 to 30 characters")
        for field in ("websiteURL", "privacyPolicyURL", "termsOfServiceURL"):
            self.assertRegex(interface.get(field) or "", r"^https://[^\s@]+$", "R50: interface." + field)
        images = [interface.get("composerIcon"), interface.get("logo")] + list(interface.get("screenshots") or [])
        self.assertEqual(len(images), 3, "R50: composerIcon, logo and 1 screenshot")
        for path in images:
            self.assertRegex(path or "", r"^\./assets/[a-z0-9-]+\.png$", "R50: image path " + str(path))
            data = (base / path).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", "R50: " + path + " is a PNG file")
            width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
            if path != interface["screenshots"][0]:
                self.assertEqual(width, height, "R50: " + path + " is square")
                self.assertGreaterEqual(width, 48, "R50: " + path + " is at least 48 pixels wide")
        logo = json_of(base / ".antigravity-plugin" / "plugin.json").get("logo")
        self.assertEqual("./" + str(logo), interface.get("logo"), "R50: the Antigravity logo is the Codex icon")
        for name in ("README.md", "SECURITY.md", ".codexignore", "LICENSE"):
            self.assertTrue((base / name).is_file(), "R50: " + PACKAGE.name + "/" + name)
        self.assertEqual(
            (base / "SECURITY.md").read_bytes(),
            (ROOT / ".github" / "SECURITY.md").read_bytes(),
            "R50: the package's SECURITY.md is a copy of .github/SECURITY.md",
        )

    def check_marketplace(self, path, destination):
        self.assertTrue(path.is_file(), "R50: " + str(path.relative_to(ROOT)))
        value = json_of(path)
        self.assertEqual(value.get("name"), "hopper-documentation", "R50: " + str(path.relative_to(ROOT)))
        plugins = value.get("plugins") or []
        self.assertTrue(any(p.get("name") == "hopper-documentation" for p in plugins), "R50")
        sources = [p.get("source") for p in plugins]
        paths = [f if isinstance(f, str) else (f or {}).get("path") for f in sources]
        normal = destination.rstrip("/") or "."
        self.assertIn(
            normal,
            [(x or "").rstrip("/") or "." for x in paths],
            "R50: " + str(path.relative_to(ROOT)) + " must point to " + destination,
        )


if __name__ == "__main__":
    unittest.main()
