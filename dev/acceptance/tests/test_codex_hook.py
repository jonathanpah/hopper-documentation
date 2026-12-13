"""Acceptance tests for the Codex hook in the account's hooks.json.

Codex trusts a plugin hook by the contents of the plugin folder, which change with every version, and an account hook by
the text of its command. The `codex-hook` command puts the group of `hooks/codex.json` in the account's hooks.json. Its
command runs the program through the fixed `current` link, so an update of the plugin does not ask for a new approval.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from support import LANGUAGE, PACKAGE, AcceptanceCase, case_hook_input, json_of, reads

LINKED_PROGRAM = Path(
    ".local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/"
    "scripts/hopper_documentation.py"
)
COMMAND = (
    'python3 "$HOME/.local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/'
    'scripts/hopper_documentation.py" hook'
)
GROUP = {"hooks": [{"type": "command", "command": COMMAND, "timeout": 10}]}
# The group that version 3.3.7 installed, through the `atual` link and the old name of the `hook` command.
LEGACY_COMMAND = (
    'python3 "$HOME/.local/share/hopper-documentation/atual/hopper-documentation/skills/'
    'hopper-documentation/scripts/hopper_documentation.py" gatilho'
)
LEGACY_GROUP = {"hooks": [{"type": "command", "command": LEGACY_COMMAND, "timeout": 10}]}
COPY = "hooks.json.before-hopper-documentation"
OTHER = {"hooks": [{"type": "command", "command": "python3 /opt/outro/gatilho.py", "timeout": 5}]}
THIRD = {"matcher": "x", "hooks": [{"type": "command", "command": "echo fim"}]}
TEXTS = {
    "pt-br": {
        "added": "Gatilho do Codex incluído em {file}. Abra o Codex, entre em /hooks e aprove o gatilho 1 vez. "
        "As próximas versões usam o mesmo gatilho e não pedem nova aprovação.",
        "present": "O gatilho do Codex já está em {file}. Nada mudou.",
        "legacy": "O gatilho do Codex em {file} usa o comando da versão 3.3.7, que continua funcionando pelo link "
        "`atual`. Nada mudou.",
        "removed": "Gatilho do Codex removido de {file}.",
        "missing": "O gatilho do Codex não está em {file}. Nada mudou.",
        "copy": "Cópia anterior: {backup}",
        "invalid": " não tem um JSON de gatilhos válido (",
        "nothing_changed": "Nada mudou.",
        "no_program": "O programa não está em {path}. Instale pela pasta fixa do README e rode de novo. Nada mudou.",
    },
    "en": {
        "added": "Codex hook added to {file}. Open Codex, go to /hooks and approve the hook once. "
        "Later versions use the same hook and do not ask for approval again.",
        "present": "The Codex hook is already in {file}. Nothing changed.",
        "legacy": "The Codex hook in {file} uses the command of version 3.3.7, which keeps working through the "
        "`atual` link. Nothing changed.",
        "removed": "Codex hook removed from {file}.",
        "missing": "The Codex hook is not in {file}. Nothing changed.",
        "copy": "Previous copy: {backup}",
        "invalid": " does not hold valid hooks JSON (",
        "nothing_changed": "Nothing changed.",
        "no_program": "The program is not at {path}. Install from the fixed folder in the README and run again. "
        "Nothing changed.",
    },
}
TX = TEXTS[LANGUAGE]


class CodexHook(AcceptanceCase):
    def setUp(self):
        super().setUp()
        self.codex = self.sandbox.home / ".codex"
        self.file = self.codex / "hooks.json"

    def link_current(self, folder=None, name="current"):
        """The `current` link of the fixed install folder points at the folder that holds the package under test."""
        base = self.sandbox.home / ".local" / "share" / "hopper-documentation"
        base.mkdir(parents=True, exist_ok=True)
        link = base / name
        if link.is_symlink():
            link.unlink()
        link.symlink_to(folder or self.sandbox.package.parent)
        return link

    def write(self, value, mode=0o644):
        self.codex.mkdir(parents=True, exist_ok=True)
        text = json.dumps(value, ensure_ascii=False, indent=4) + "\n" if not isinstance(value, str) else value
        self.file.write_text(text, encoding="utf-8")
        self.file.chmod(mode)
        return text

    def invoke(self, *args, extra=None):
        return self.sandbox.invoke("codex-hook", *args, extra=extra)

    def test_R63_appends_at_end_preserves_and_does_not_duplicate(self):
        """The group goes to the end of the Stop list, the other entries and their positions stay the same, the backup
        keeps the previous file and the file mode stays the same. Running it again changes nothing."""
        self.link_current()
        original = {"other_key": 1, "hooks": {"PreToolUse": [THIRD], "Stop": [OTHER, THIRD]}}
        text = self.write(original)
        r = self.invoke()
        self.success(r, "R63")
        self.assertEqual(
            r.stdout,
            "\n".join([TX["added"].format(file=self.file), TX["copy"].format(backup=self.codex / COPY)]) + "\n",
            "R63",
        )
        value = json_of(self.file)
        self.assertEqual(
            value, {"other_key": 1, "hooks": {"PreToolUse": [THIRD], "Stop": [OTHER, THIRD, GROUP]}}, "R63"
        )
        self.assertEqual(
            GROUP,
            json_of(self.sandbox.package / "hooks" / "codex.json")["hooks"]["Stop"][0],
            "R63: the group comes from hooks/codex.json",
        )
        self.assertEqual(reads(self.codex / COPY), text, "R63: the backup keeps the previous file")
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o644, "R63: the file mode stays the same")
        after = reads(self.file)
        r = self.invoke()
        self.success(r, "R63")
        self.assertEqual(r.stdout, TX["present"].format(file=self.file) + "\n", "R63")
        self.assertEqual(reads(self.file), after, "R63: the 2nd run does not change the file")

    def test_R63_remove_takes_out_only_the_plugin_command(self):
        """`--remove` takes out only this plugin's command, keeps the rest and, when the command is not there, changes
        nothing."""
        self.link_current()
        original = {"hooks": {"Stop": [OTHER, GROUP, THIRD], "SessionStart": [THIRD]}}
        self.write(original)
        r = self.invoke("--remove")
        self.success(r, "R63")
        self.assertEqual(
            r.stdout,
            "\n".join([TX["removed"].format(file=self.file), TX["copy"].format(backup=self.codex / COPY)]) + "\n",
            "R63",
        )
        self.assertEqual(json_of(self.file), {"hooks": {"Stop": [OTHER, THIRD], "SessionStart": [THIRD]}}, "R63")
        after = reads(self.file)
        r = self.invoke("--remove")
        self.success(r, "R63")
        self.assertEqual(r.stdout, TX["missing"].format(file=self.file) + "\n", "R63")
        self.assertEqual(reads(self.file), after, "R63")
        # With the command next to another one in the same group, only it goes.
        mixed = {"hooks": [OTHER["hooks"][0], GROUP["hooks"][0]]}
        self.write({"hooks": {"Stop": [mixed]}})
        self.success(self.invoke("--remove"), "R63")
        self.assertEqual(json_of(self.file), {"hooks": {"Stop": [OTHER]}}, "R63")

    def test_R63_creates_missing_file_and_honors_codex_home(self):
        """Without hooks.json, the command creates the file with only the group, without a backup. `CODEX_HOME` changes
        the folder."""
        self.link_current()
        folder = self.sandbox.root / "other-codex-home"
        r = self.invoke(extra={"CODEX_HOME": folder})
        self.success(r, "R63")
        file = folder / "hooks.json"
        self.assertEqual(r.stdout, TX["added"].format(file=file) + "\n", "R63")
        self.assertEqual(json_of(file), {"hooks": {"Stop": [GROUP]}}, "R63")
        self.assertFalse((folder / COPY).exists(), "R63: no previous file, no backup")
        self.assertFalse(self.file.exists(), "R63: with CODEX_HOME, nothing goes to ~/.codex")

    def test_R63_keeps_the_3_3_7_group_while_its_link_works(self):
        """An account updated from 3.3.7 keeps the approved group: with the `atual` link in place, adding reports it
        and changes nothing, so Codex does not ask for a new approval. Removing takes out the old command as well."""
        self.link_current()
        self.link_current(name="atual")
        text = self.write({"hooks": {"Stop": [OTHER, LEGACY_GROUP, THIRD]}})
        r = self.invoke()
        self.success(r, "R63")
        self.assertEqual(r.stdout, TX["legacy"].format(file=self.file) + "\n", "R63")
        self.assertEqual(reads(self.file), text, "R63: the approved group stays as it was")
        self.assertFalse((self.codex / COPY).exists(), "R63: nothing written, no copy")
        environment = {
            "HOME": str(self.sandbox.home),
            "PATH": str(self.sandbox.bin) + os.pathsep + "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOPPER_DOCUMENTATION_RUN": "1",
            "HOPPER_DOCUMENTATION_DATA": str(self.sandbox.data),
        }
        hook_input = json.dumps(
            case_hook_input(
                "codex.json",
                self.sandbox,
                conversation="cccc0000-0000-4000-8000-0000000000c5",
                history=self.sandbox.root / "rollout.jsonl",
            )
        )
        r = subprocess.run(
            ["/bin/sh", "-c", LEGACY_COMMAND],
            input=hook_input,
            capture_output=True,
            text=True,
            timeout=60,
            env=environment,
        )
        self.assertEqual(
            (r.returncode, r.stdout), (0, "{}\n"), "R63: the 3.3.7 command still runs the hook " + r.stderr
        )
        r = self.invoke("--remove")
        self.success(r, "R63")
        self.assertEqual(json_of(self.file), {"hooks": {"Stop": [OTHER, THIRD]}}, "R63")

    def test_R63_replaces_the_3_3_7_group_in_place_without_its_link(self):
        """Without the `atual` link the old command no longer runs: adding swaps it for the new group in the same
        position."""
        self.link_current()
        self.write({"hooks": {"Stop": [OTHER, LEGACY_GROUP, THIRD]}})
        self.success(self.invoke(), "R63")
        self.assertEqual(json_of(self.file), {"hooks": {"Stop": [OTHER, GROUP, THIRD]}}, "R63")

    def test_R63_replaces_old_group_in_place(self):
        """A group with only this plugin's command and another timeout is replaced in the same position, so the approval
        key of the following hooks does not change."""
        self.link_current()
        old_one = {"hooks": [{"type": "command", "command": COMMAND, "timeout": 3}]}
        self.write({"hooks": {"Stop": [OTHER, old_one, THIRD]}})
        self.success(self.invoke(), "R63")
        self.assertEqual(json_of(self.file), {"hooks": {"Stop": [OTHER, GROUP, THIRD]}}, "R63")

    def test_R63_refuses_invalid_file_and_missing_program(self):
        """A file that is not JSON, `hooks` that is not an object, `hooks.Stop` that is not a list and a program missing
        from the fixed path are refused with code 1, without writing."""
        self.link_current()
        for text in ("{not json", "[]", json.dumps({"hooks": []}), json.dumps({"hooks": {"Stop": {}}})):
            self.write(text)
            r = self.invoke()
            self.assertEqual(r.returncode, 1, "R63: " + text)
            self.assertIn(str(self.file) + TX["invalid"], r.stdout, "R63: " + text)
            self.assertTrue(r.stdout.rstrip().endswith(TX["nothing_changed"]), "R63: " + text)
            self.assertEqual(reads(self.file), text, "R63: " + text)
            self.assertFalse((self.codex / COPY).exists(), "R63: " + text)
        self.file.unlink()
        (self.sandbox.home / ".local" / "share" / "hopper-documentation" / "current").unlink()
        r = self.invoke()
        self.assertEqual(r.returncode, 1, "R63")
        self.assertEqual(r.stdout, TX["no_program"].format(path=self.sandbox.home / LINKED_PROGRAM) + "\n", "R63")
        self.assertFalse(self.file.exists(), "R63: without the program in the fixed path, nothing is written")

    def test_R63_command_runs_linked_program_and_survives_updates(self):
        """The group's command, run by the shell the way Codex runs it, reaches the program through the `current` link
        and answers as the Codex hook. After the link is switched to another version of the package, the new
        version's command finds the same group and does not change the file, so the Codex approval stays valid."""
        self.link_current()
        self.success(self.invoke(), "R63")
        after = reads(self.file)
        hook_input = json.dumps(
            case_hook_input(
                "codex.json",
                self.sandbox,
                conversation="cccc0000-0000-4000-8000-0000000000c5",
                history=self.sandbox.root / "rollout.jsonl",
            )
        )
        environment = {
            "HOME": str(self.sandbox.home),
            "PATH": str(self.sandbox.bin) + os.pathsep + "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOPPER_DOCUMENTATION_RUN": "1",
            "HOPPER_DOCUMENTATION_DATA": str(self.sandbox.data),
        }
        r = subprocess.run(
            ["/bin/sh", "-c", COMMAND], input=hook_input, capture_output=True, text=True, timeout=60, env=environment
        )
        self.assertEqual(r.returncode, 0, "R63: " + r.stderr)
        self.assertEqual(r.stdout, "{}\n", "R63: the Codex hook answer (C03)")
        new = self.sandbox.root / "new-version"
        shutil.copytree(str(self.sandbox.package), str(new / PACKAGE.name))
        manifest = new / PACKAGE.name / ".codex-plugin" / "plugin.json"
        value = json_of(manifest)
        value["version"] = "99.0.0"
        manifest.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.link_current(new)
        r = self.sandbox.invoke("codex-hook", extra={"HOPPER_DOCUMENTATION_PACKAGE": new / PACKAGE.name})
        self.success(r, "R63")
        self.assertEqual(r.stdout, TX["present"].format(file=self.file) + "\n", "R63")
        self.assertEqual(reads(self.file), after, "R63: the update does not change the approved hook")
