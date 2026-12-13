"""Acceptance tests for the installer, `hopper-documentation/install.sh` (R64).

Each test runs the script with `/bin/sh` in a temporary home folder, with a closed `PATH` that holds only fake
`git`, `claude`, `codex`, `agy`, `grok` and `pgrep` executables, the Python running the tests and the system folders.
The fakes record their arguments in a log. The fake `git` lists the tags each test gives and "clones" by copying the
package under test, so the Codex step runs the real `codex-hook` command against the temporary home. Like git 2.49 and
newer with an annotated tag, its clone warns that the tag "is not a commit". No test reaches the network or a real
tool.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import PACKAGE

SCRIPT = PACKAGE / "install.sh"
PLUGIN = "hopper-documentation"
TAGS = ["v0.1.1", "v3.9.0", "v3.10.0", "v3.10.0-rc1", "criterios-v3.0.0-1"]
# 1 script plays every fake tool, by the name it is called with. A call whose "name arguments" line matches the
# FAKE_FAIL pattern fails. Every fake reads its standard input, as a real tool may, to show the installer never hands
# it the rest of a piped script.
FAKE = r"""#!/bin/sh
name=${0##*/}
line="$name $*"
printf '%s\n' "$line" >>"$FAKE_LOG"
cat >/dev/null
case "$line" in
${FAKE_FAIL:-no-failure}) echo "simulated failure of $name" >&2; exit 1 ;;
esac
case "$name" in
git)
    case "$line" in
    *" ls-remote "*) cat "$FAKE_TAGS" ;;
    *" clone "*)
        for last; do :; done
        mkdir -p "$last" && cp -R "$FAKE_SOURCE/." "$last/"
        echo "warning: refs/tags/v0.0.0 0000000000000000000000000000000000000000 is not a commit!" >&2
        ;;
    esac
    ;;
pgrep)
    n=$(cat "$FAKE_RUNNING" 2>/dev/null || echo 0)
    [ "$n" -gt 0 ] || exit 1
    echo $((n - 1)) >"$FAKE_RUNNING"
    ;;
esac
exit 0
"""


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="hd-install-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.log = self.tmp / "calls.log"
        self.tags = self.tmp / "tags.txt"
        self.tags.write_text("".join("%040d\trefs/tags/%s\n" % (i, t) for i, t in enumerate(TAGS)), encoding="utf-8")
        self.source = self.tmp / "source"
        shutil.copytree(str(PACKAGE), str(self.source / PLUGIN), ignore=shutil.ignore_patterns("__pycache__"))
        self.running = self.tmp / "running"
        (self.bin / "python3").symlink_to(sys.executable)
        self.base = self.home / ".local" / "share" / PLUGIN
        self.package = self.base / "current" / PLUGIN
        self.add_tools("git", "pgrep", "claude", "codex", "agy", "grok")

    def add_tools(self, *names):
        for name in names:
            path = self.bin / name
            path.write_text(FAKE, encoding="utf-8")
            path.chmod(0o755)

    def remove_tools(self, *names):
        for name in names:
            (self.bin / name).unlink()

    def install(self, *arguments, fail=None, piped=False):
        env = {
            "HOME": str(self.home),
            "PATH": os.pathsep.join([str(self.bin), "/usr/bin", "/bin"]),
            "TMPDIR": str(self.tmp),
            "LC_ALL": "C",
            "FAKE_LOG": str(self.log),
            "FAKE_TAGS": str(self.tags),
            "FAKE_SOURCE": str(self.source),
            "FAKE_RUNNING": str(self.running),
        }
        if fail:
            env["FAKE_FAIL"] = fail
        if piped:
            # As in `curl -fsSL .../install.sh | sh -s -- <arguments>`.
            command = ["/bin/sh", "-s", "--", *arguments]
            text = SCRIPT.read_text(encoding="utf-8")
        else:
            command = ["/bin/sh", str(SCRIPT), *arguments]
            text = ""
        result = subprocess.run(command, input=text, env=env, cwd=str(self.tmp), capture_output=True, text=True)
        return result

    def calls(self, tool=None):
        lines = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        return [l for l in lines if tool is None or l.split(" ", 1)[0] == tool]

    def hooks_file(self):
        return self.home / ".codex" / "hooks.json"

    def assert_tools_installed(self):
        package = str(self.package)
        name = PLUGIN + "@" + PLUGIN
        claude = self.calls("claude")
        self.assertEqual(
            claude[-2:], ["claude plugin marketplace add " + package, "claude plugin install " + name], "R64"
        )
        codex = self.calls("codex")
        self.assertEqual(codex[-2:], ["codex plugin marketplace add " + package, "codex plugin add " + name], "R64")
        self.assertEqual(
            self.calls("agy")[-2:], ["agy plugin validate " + package, "agy plugin install " + package], "R64"
        )
        stop = json.loads(self.hooks_file().read_text(encoding="utf-8"))["hooks"]["Stop"]
        commands = [h["command"] for g in stop for h in g["hooks"]]
        self.assertEqual(len(commands), 1, "R64: the Codex hook goes to the account's hooks.json once")
        self.assertIn("/hopper-documentation/current/", commands[0], "R64")

    def test_R64_latest_release_in_every_tool(self):
        """Run through a pipe, as in the README, without a version: the highest vX.Y.Z tag by number is cloned,
        `current` points at it and the plugin goes to Claude Code, Codex and Antigravity."""
        result = self.install(piped=True)
        self.assertEqual(result.returncode, 0, "R64: " + result.stdout + result.stderr)
        destination = self.base / "v3.10.0"
        self.assertTrue((destination / PLUGIN / "skills" / PLUGIN / "scripts" / "hopper_documentation.py").is_file())
        self.assertEqual(os.readlink(str(self.base / "current")), str(destination), "R64")
        self.assertFalse((self.base / "atual").exists(), "R64: no `atual` link on a new installation")
        self.assertEqual(len([c for c in self.calls("git") if " clone " in c]), 1, "R64")
        self.assertIn("--branch v3.10.0", self.calls("git")[-1], "R64")
        self.assert_tools_installed()
        self.assertIn("Grok Build: uses the Claude Code plugin", result.stdout, "R64")
        self.assertNotIn("is not a commit", result.stdout + result.stderr, "R64: git's messages only on a failure")
        self.assertEqual([p.name for p in self.base.iterdir() if p.name.startswith(".")], [], "R64: no leftovers")

    def test_R64_upgrade_keeps_the_codex_hook(self):
        """A second run with a newer version keeps the old folder, moves `current` and an existing `atual` link, and
        leaves the account's hooks.json as it was, so Codex asks for no new approval. A run with the same version
        again downloads nothing."""
        first = self.install("v3.9.0")
        self.assertEqual(first.returncode, 0, "R64: " + first.stdout + first.stderr)
        (self.base / "atual").symlink_to(self.base / "v3.9.0")
        hooks = self.hooks_file().read_bytes()
        second = self.install("v3.10.0")
        self.assertEqual(second.returncode, 0, "R64: " + second.stdout + second.stderr)
        for link in ("current", "atual"):
            self.assertEqual(os.readlink(str(self.base / link)), str(self.base / "v3.10.0"), "R64: " + link)
        self.assertTrue((self.base / "v3.9.0").is_dir(), "R64: the previous version stays")
        self.assertEqual(self.hooks_file().read_bytes(), hooks, "R64: hooks.json does not change on an upgrade")
        self.assertIn("claude plugin uninstall " + PLUGIN + "@" + PLUGIN, self.calls("claude"), "R64")
        self.assert_tools_installed()
        clones = len([c for c in self.calls("git") if " clone " in c])
        third = self.install("v3.10.0")
        self.assertEqual(third.returncode, 0, "R64: " + third.stdout + third.stderr)
        self.assertEqual(len([c for c in self.calls("git") if " clone " in c]), clones, "R64: no new download")

    def test_R64_only_the_tools_found(self):
        """Only the tools on PATH are touched. Grok Build without Claude Code gets a note, because it loads the
        plugins installed in Claude Code."""
        self.remove_tools("claude", "codex")
        result = self.install("v3.9.0")
        self.assertEqual(result.returncode, 0, "R64: " + result.stdout + result.stderr)
        self.assertEqual(self.calls("claude") + self.calls("codex"), [], "R64")
        self.assertEqual(len(self.calls("agy")), 2, "R64")
        self.assertFalse(self.hooks_file().exists(), "R64")
        self.assertIn("Grok Build: needs Claude Code", result.stdout, "R64")

    def test_R64_no_supported_tool(self):
        """Without claude, codex or agy, the script stops before downloading anything."""
        self.remove_tools("claude", "codex", "agy")
        result = self.install()
        self.assertEqual(result.returncode, 1, "R64")
        self.assertIn("none of claude", result.stderr, "R64")
        self.assertEqual(self.calls("git"), [], "R64")
        self.assertFalse(self.base.exists(), "R64")

    def test_R64_failure_in_one_tool(self):
        """A failing command stops only its tool. The others are installed, the output shows the command and its
        error, and the script exits with code 1."""
        result = self.install("v3.9.0", fail="codex plugin add*")
        self.assertEqual(result.returncode, 1, "R64")
        self.assertIn("Codex: failed", result.stdout, "R64")
        self.assertIn("Command failed: codex plugin add " + PLUGIN + "@" + PLUGIN, result.stdout, "R64")
        self.assertIn("simulated failure of codex", result.stdout, "R64")
        self.assertIn("Claude Code: installed", result.stdout, "R64")
        self.assertIn("Antigravity: installed", result.stdout, "R64")
        self.assertIn("failed in Codex", result.stderr, "R64")
        self.assertFalse(self.hooks_file().exists(), "R64: no Codex hook without the Codex plugin")

    def test_R64_download_failure(self):
        """When the clone fails, the script shows git's messages and stops before touching any tool, and leaves no
        partial download."""
        result = self.install("v3.9.0", fail="git *clone*")
        self.assertEqual(result.returncode, 1, "R64")
        self.assertIn("simulated failure of git", result.stderr, "R64")
        self.assertIn("could not download v3.9.0", result.stderr, "R64")
        self.assertEqual(self.calls("claude") + self.calls("codex") + self.calls("agy"), [], "R64")
        self.assertEqual(list(self.base.iterdir()), [], "R64: no leftovers")

    def test_R64_invalid_argument(self):
        for argument in ("3.9.0", "--version"):
            with self.subTest(argument=argument):
                result = self.install(argument)
                self.assertEqual(result.returncode, 1, "R64")
                self.assertIn("unknown argument", result.stderr, "R64")
        self.assertEqual(self.calls("git"), [], "R64")

    def test_R64_folder_that_is_not_a_release(self):
        """An existing version folder without the program, or a `current` that is not a link, is left alone."""
        (self.base / "v3.9.0").mkdir(parents=True)
        result = self.install("v3.9.0")
        self.assertEqual(result.returncode, 1, "R64")
        self.assertIn("does not hold", result.stderr, "R64")
        self.assertFalse((self.base / "current").exists(), "R64")
        (self.base / "current").mkdir()
        result = self.install("v3.10.0")
        self.assertEqual(result.returncode, 1, "R64")
        self.assertIn("is not a link", result.stderr, "R64")
        self.assertEqual(self.calls("claude"), [], "R64")

    def test_R64_waits_for_a_run_in_progress(self):
        """While a process of the program runs, the script waits before it moves `current`."""
        self.running.write_text("2", encoding="utf-8")
        result = self.install("v3.9.0")
        self.assertEqual(result.returncode, 0, "R64: " + result.stdout + result.stderr)
        self.assertIn("Waiting for a documentation run in progress to end", result.stdout, "R64")
        self.assertEqual(self.running.read_text(encoding="utf-8").strip(), "0", "R64")
        self.assertEqual(os.readlink(str(self.base / "current")), str(self.base / "v3.9.0"), "R64")


if __name__ == "__main__":
    unittest.main()
