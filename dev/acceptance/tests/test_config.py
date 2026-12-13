"""Acceptance tests for executables and the `config` command (R56 and R57, C23).

R56 checks the executable search order through the `config` command and the run log. Items 4 to 6 of the order are
system paths the tests do not create: when the machine has one of them, the test expects that path instead of `not
found`. R57 checks the lines of the `config` command, 1 per line, in the documented order, including each tool's
writer and the reasons for invalid `writers` values (C23). In English, with the fixed text translated, the tests
check the values in the same order."""

import datetime
import json
import unittest

from support import (
    CASES,
    EFFORT,
    EXECUTABLES,
    MODELS,
    TEXT,
    AcceptanceCase,
    system_paths,
    case,
    copy_cases,
    case_hook_input,
    wait,
    json_of,
)

# Order of the `surface` values in the check log table.
LOG_SURFACES = ["claude-code", "codex", "grok-build-terminal", "grok-build-editor", "antigravity"]
DEFAULT_LIMIT = 150000
# Fixed values of the `config` output in Portuguese documents.
PT_VALUES = {"not found": "não encontrado", "never": "nunca"}
EXECUTABLE_VENDOR = {"claude": "anthropic", "codex": "openai", "grok": "xai", "agy": "google"}
# Data folder, language and limit come before the executables.
BEFORE_EXECUTABLES = 3
FIXED_LINES = BEFORE_EXECUTABLES + 2 * len(EXECUTABLES) + len(LOG_SURFACES)


def default_writer(name, model=None, effort=EFFORT):
    """Writer line: `<model>, effort <effort>`, or only the model for `agy`."""
    model = model or MODELS[EXECUTABLE_VENDOR[name]]
    return model if name == "agy" else TEXT["writer_line"].format(model=model, effort=effort)


def lines_of(r):
    return [l.rstrip() for l in (r.stdout or "").splitlines() if l.strip()]


def number(text):
    """Number on the limit line, accepting a thousands separator."""
    return int(text.replace(".", "").replace(",", "").replace(" ", "").replace(" ", ""))


class Config(AcceptanceCase):
    def config(self, sandbox, folder=None, cwd=None, path=None):
        args = ["config"] + (["--folder", str(folder)] if folder is not None else [])
        r = sandbox.invoke(*args, cwd=cwd, extra={"PATH": path} if path is not None else None)
        self.success(r, "R57")
        return lines_of(r)

    def value(self, lines, prefix, requirement, index=None):
        """Value of the line that starts with the given prefix. In English, the value of the line at `index`."""
        if TEXT["config"]:
            found_items = [l[len(prefix) :] for l in lines if l.startswith(prefix)]
            self.assertEqual(len(found_items), 1, "%s: line '%s' in %r" % (requirement, prefix, lines))
            return found_items[0]
        self.assertGreater(len(lines), index, "%s: lines %r" % (requirement, lines))
        self.assertIn(": ", lines[index], requirement)
        return lines[index].split(": ", 1)[1]

    def fixed_one(self, value):
        return PT_VALUES.get(value, value) if TEXT["config"] else value

    def limit(self, lines, folder, requirement):
        c = TEXT["config"]
        if c:
            prefix = c["limit"].format(folder=folder, n="").rsplit(" ", 2)[0]
            text = self.value(lines, prefix + " ", requirement)
            self.assertTrue(text.endswith(" tokens"), requirement + ": " + text)
            return number(text[: -len(" tokens")])
        text = self.value(lines, None, requirement, 2)
        self.assertIn(str(folder), lines[2], requirement)
        return number(text.split(" ")[0])

    def executable(self, lines, name, requirement):
        c = TEXT["config"]
        return self.value(
            lines,
            c["executable"].format(name=name) if c else None,
            requirement,
            BEFORE_EXECUTABLES + EXECUTABLES.index(name),
        )

    def writer(self, lines, name, requirement):
        c = TEXT["config"]
        return self.value(
            lines,
            c["writer"].format(name=name) if c else None,
            requirement,
            BEFORE_EXECUTABLES + len(EXECUTABLES) + EXECUTABLES.index(name),
        )

    def last_hook(self, lines, surface, requirement):
        c = TEXT["config"]
        return self.value(
            lines,
            c["hook"].format(surface=surface) if c else None,
            requirement,
            BEFORE_EXECUTABLES + 2 * len(EXECUTABLES) + LOG_SURFACES.index(surface),
        )

    # --- R57 ----------------------------------------------------------------------------------------------------------
    def test_R57_config_command_lines(self):
        """Without a limit setting and without a log, `config --folder` prints the data folder, the default limit, the 4
        executables, the 4 default writers and `never` for the 5 surfaces, 1 per line and in that order."""
        sandbox = self.sandbox
        lines = self.config(sandbox, folder=sandbox.project)
        self.assertEqual(len(lines), FIXED_LINES, "R57: %r" % lines)
        c = TEXT["config"]
        if c:
            self.assertEqual(lines[0], c["data"] + str(sandbox.data), "R57")
            self.assertEqual(lines[1], c["language"] + "pt-br", "R57")
            self.assertTrue(
                lines[2].startswith(c["limit"].format(folder=sandbox.project, n="").rsplit(" ", 2)[0]), "R57"
            )
            before = BEFORE_EXECUTABLES
            for i, name in enumerate(EXECUTABLES):
                self.assertTrue(
                    lines[before + i].startswith(c["executable"].format(name=name)), "R57: ordem %r" % lines
                )
                self.assertTrue(
                    lines[before + len(EXECUTABLES) + i].startswith(c["writer"].format(name=name)),
                    "R57: ordem %r" % lines,
                )
            for i, s in enumerate(LOG_SURFACES):
                self.assertTrue(
                    lines[before + 2 * len(EXECUTABLES) + i].startswith(c["hook"].format(surface=s)),
                    "R57: ordem %r" % lines,
                )
        else:
            self.assertTrue(lines[0].endswith(": " + str(sandbox.data)), "R57")
            self.assertEqual(lines[1], "Language: en", "R57")
        self.assertEqual(self.limit(lines, sandbox.project, "R57"), DEFAULT_LIMIT, "R57")
        for name in EXECUTABLES:
            self.assertEqual(self.executable(lines, name, "R57"), str(sandbox.bin / name), "R57")
            self.assertEqual(self.writer(lines, name, "R57"), default_writer(name), "R57: default writer of " + name)
        for s in LOG_SURFACES:
            self.assertEqual(self.last_hook(lines, s, "R57"), self.fixed_one("never"), "R57")

    def test_R57_writer_swapped_in_config(self):
        """`writers` overrides each tool's model and effort; a missing field keeps the default; `agy` only accepts
        `model`; each invalid value keeps the default and shows up at the end, in 1 line that names the field."""
        sandbox = self.sandbox
        sandbox.configure(
            writers={
                "claude": {"model": "claude-opus-5-5", "effort": "medium"},
                "grok": {"effort": "xhigh"},
                "codex": {"model": "name with space"},
                "agy": {"model": "gemini-5-modelo-sintetico", "effort": "high"},
                "other": {"model": "x"},
            }
        )
        lines = self.config(sandbox, folder=sandbox.project)
        self.assertEqual(
            self.writer(lines, "claude", "C23"),
            default_writer("claude", "claude-opus-5-5", "medium"),
            "C23: model and effort overridden",
        )
        self.assertEqual(
            self.writer(lines, "grok", "C23"), default_writer("grok", effort="xhigh"), "C23: only the effort overridden"
        )
        self.assertEqual(self.writer(lines, "codex", "C23"), default_writer("codex"), "C23: invalid model")
        self.assertEqual(self.writer(lines, "agy", "C23"), "gemini-5-modelo-sintetico", "C23: agy without effort")
        reasons = lines[FIXED_LINES:]
        c = TEXT["config"]
        for field in ("writers.codex.model", "writers.agy.effort", "writers.other"):
            found_items = [l for l in reasons if field in l]
            self.assertEqual(len(found_items), 1, "R57: reason for %s in %r" % (field, lines))
            if c:
                self.assertTrue(found_items[0].startswith(c["reason"]), "R57: " + found_items[0])
        self.assertEqual(len(reasons), 3, "R57: %r" % lines)

    def test_R57_effective_folder_limit(self):
        """The limit of the longest folder in `folder_limits` that contains the project folder applies; outside them,
        `token_limit`; without `--folder`, the current folder; an invalid value uses the default."""
        sandbox = self.sandbox
        internal = sandbox.project / "sub" / "internal"
        sibling = sandbox.root / (sandbox.project.name + "-vizinha")
        another = sandbox.root / "other"
        for p in (internal, sibling, another):
            p.mkdir(parents=True)
        sandbox.configure(
            token_limit=200000, folder_limits={str(sandbox.project): 1000, str(sandbox.project / "sub"): 500}
        )
        cases = [
            (sandbox.project, 1000),
            (sandbox.project / "sub", 500),
            (internal, 500),
            (sibling, 200000),
            (another, 200000),
        ]
        for folder, expected in cases:
            with self.subTest(folder=folder.name):
                self.assertEqual(self.limit(self.config(sandbox, folder=folder), folder, "R57"), expected, "R57")
        with self.subTest(folder="current"):
            self.assertEqual(
                self.limit(self.config(sandbox, cwd=internal), internal, "R57"), 500, "R57: without --folder"
            )
        with self.subTest(folder="invalid value"):
            sandbox.configure(token_limit="muito", folder_limits={})
            self.assertEqual(self.limit(self.config(sandbox, folder=another), another, "R57"), DEFAULT_LIMIT, "C23")

    def test_R57_last_hook_of_each_surface(self):
        """The date of each surface's last hook comes from the `hook` lines of the check log; a surface without a line
        shows `never`."""
        sandbox = self.sandbox
        model = {
            "kind": "hook",
            "conversation": "",
            "duration_ms": 10,
            "characters": 0,
            "images": 0,
            "estimated_tokens": 0,
            "pending_volume": 0,
            "limit": DEFAULT_LIMIT,
            "request": False,
            "run": "",
        }
        lines = [
            ("2026-03-14T10:00:00+00:00", "hook", "claude-code"),
            ("2026-03-15T08:30:00+00:00", "hook", "claude-code"),
            ("2026-03-14T11:45:00+00:00", "hook", "codex"),
            ("2026-03-16T09:15:00+00:00", "hook", ""),
        ]
        with (sandbox.data / "checks.jsonl").open("w", encoding="utf-8") as f:
            for date, kind, surface in lines:
                f.write(json.dumps(dict(model, date=date, kind=kind, surface=surface)) + "\n")
        output = self.config(sandbox, folder=sandbox.project)
        claude = self.last_hook(output, "claude-code", "R57")
        self.assertIn("2026-03-15", claude, "R57: last Claude Code hook")
        self.assertIn("08:30", claude, "R57")
        codex = self.last_hook(output, "codex", "R57")
        self.assertIn("2026-03-14", codex, "R57")
        self.assertIn("11:45", codex, "R57")
        for s in LOG_SURFACES[2:]:
            self.assertEqual(self.last_hook(output, s, "R57"), self.fixed_one("never"), "R57: " + s)

    def test_R57_real_hook_shows_in_config(self):
        """After 1 hook with each surface's hook input case, `config` shows its date."""
        sandbox = self.sandbox
        hook_cases = json_of(CASES / "hook-inputs" / "case.json")
        today = {
            datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
            (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)).date().isoformat(),
        }
        history = sandbox.root / "missing" / "history.jsonl"
        for name in hook_cases["valid"]:
            r = sandbox.hook(
                case_hook_input(name, sandbox, conversation="019c0000-0000-7000-8000-0000000000e1", history=history)
            )
            self.assertEqual(r.returncode, 0, "R57: hook " + name)
        wait(lambda: len([l for l in sandbox.checks() if l.get("kind") == "check"]) >= len(hook_cases["valid"]), 20)
        output = self.config(sandbox, folder=sandbox.project)
        for name in hook_cases["valid"]:
            surface = name[: -len(".json")]
            value = self.last_hook(output, surface, "R57")
            self.assertTrue(any(d in value for d in today), "R57: %s mostra %r" % (surface, value))


class Executables(AcceptanceCase):
    def config(self, sandbox, path):
        r = sandbox.invoke("config", "--folder", str(sandbox.project), extra={"PATH": path})
        self.success(r, "R56")
        return lines_of(r)

    def selected_one(self, sandbox, name, path):
        lines = self.config(sandbox, path)
        c = TEXT["config"]
        if c:
            prefix = c["executable"].format(name=name)
            found_items = [l[len(prefix) :] for l in lines if l.startswith(prefix)]
            self.assertEqual(len(found_items), 1, "R56: %r" % lines)
            return found_items[0]
        index = BEFORE_EXECUTABLES + EXECUTABLES.index(name)
        self.assertGreater(len(lines), index, "R56: %r" % lines)
        self.assertIn(": ", lines[index], "R56")
        return lines[index].split(": ", 1)[1]

    def not_found(self):
        return TEXT["config"]["not_found"] if TEXT["config"] else "not found"

    def test_R56_executable_search_order(self):
        """Configuration, the `PATH` received, `~/.local/bin`, system paths and measured paths, in that order; a
        configured path that does not exist moves on to the next; without the terminal's `PATH`, the search goes on."""
        sandbox = self.sandbox
        from_path = sandbox.root / "do-path"
        without_tools = sandbox.root / "path-without-tools"
        without_tools.mkdir()
        for name in EXECUTABLES:
            with self.subTest(executable=name):
                from_config = sandbox.install_fake(sandbox.root / "do-config" / name)
                on_path = sandbox.install_fake(from_path / name)
                local = sandbox.install_fake(sandbox.home / ".local" / "bin" / name)
                sandbox.configure(executables={name: str(from_config)})
                self.assertEqual(self.selected_one(sandbox, name, str(from_path)), str(from_config), "R56: item 1")
                sandbox.configure(executables={name: str(sandbox.root / "missing" / name)})
                self.assertEqual(
                    self.selected_one(sandbox, name, str(from_path)), str(on_path), "R56: path that does not exist"
                )
                sandbox.configure(executables={})
                self.assertEqual(self.selected_one(sandbox, name, str(from_path)), str(on_path), "R56: item 2")
                self.assertEqual(self.selected_one(sandbox, name, str(without_tools)), str(local), "R56: item 3")
                local.unlink()
                system = [p for p in system_paths(name, sandbox.home) if p.exists()]
                if system:
                    expected = str(system[0])
                else:
                    from_home = [p for p in system_paths(name, sandbox.home) if sandbox.home in p.parents]
                    if from_home:
                        sandbox.install_fake(from_home[0], name)
                        expected = str(from_home[0])
                    else:
                        expected = self.not_found()
                self.assertEqual(self.selected_one(sandbox, name, str(without_tools)), expected, "R56: itens 4 a 6")

    def test_R56_run_log_has_the_executable_used(self):
        """The limit-triggered run finds the writer in `~/.local/bin` when neither `PATH` nor the configuration has it,
        and the path used goes to the run log."""
        done_ones = set()
        for name in copy_cases():
            c_caso = case(name)
            if not c_caso.get("response"):
                continue
            with self.subTest(case=name):
                sandbox = self.new_environment()
                c = sandbox.install(name)
                exe = c.surface_data["executable"]
                if exe in done_ones:
                    continue
                done_ones.add(exe)
                (sandbox.bin / exe).unlink()
                local = sandbox.install_fake(sandbox.home / ".local" / "bin" / exe)
                sandbox.configure(folder_limits={str(sandbox.project): 1}, executables={})
                r = sandbox.check(c.hook_input(), responses=[sandbox.response(c_caso["response"], conversation=c)])
                self.success(r, "R56")
                self.assertTrue(sandbox.calls(), "R56: the writer was not called")
                writes = [
                    l for l in sandbox.runs() if l.get("conversation") == c.conversation and l.get("stage") == "writing"
                ]
                self.assertTrue(writes, "R56: no writing line in the run log")
                self.assertEqual(writes[-1].get("executable"), str(local), "R56")


if __name__ == "__main__":
    unittest.main()
