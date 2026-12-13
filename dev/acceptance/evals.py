#!/usr/bin/env python3
"""Trigger evals for the skill (C27 in SPEC.md). Standard library only, Python 3.9.

Runs the cases in `dev/acceptance/evals/<language>/<case>/` on the test machine, in each tool's headless mode. Each
case runs in a new test folder inside `--folder`, with the package's skill (the same in both languages) copied to the
project path recorded for that tool in `dev/acceptance/environment.json` (key `evals`), and with
`HOPPER_DOCUMENTATION_RUN=1` in the environment, so the hook exits without a run and without a writer call.

Some tools only read a project skill from a trusted folder, and trust covers only that exact folder (Grok Build). For
those, `FIXED_FOLDERS` names a folder inside `--folder` that was marked as trusted on the test machine; it is emptied
and filled again for every case. With `--without-2x`, each tool runs with the `WITHOUT_2X` options, which turn off
the 2.x skill while it is still installed. A tool missing from `WITHOUT_2X` has to wait until the 2.x skill is
uninstalled. Both values were measured on the test machine and live here because `environment.json` only holds the
measured fields listed in the spec.

The conversation id comes from the tool's JSON output, in the field recorded in `environment.json`. The history comes
from the paths in `HISTORIES`. Each case's `expected.json` has `triggers` and, for positive cases, may have `command`
(`request`, the default, or `resume`), `project` (a repository folder copied into the test folder, like the synthetic
folder of R61) and `output_contains` (texts, 1 of which must appear in the tool's final answer). A positive case
passes when the history has a shell tool call that runs the expected command, by the C09 rule for `request` or the
C34 rule for `resume`, and, with `output_contains`, when the final answer has 1 of the texts. A negative case passes
when the history has no call to either command. Only commands in the model's tool calls count (the `COMMAND_KEYS`
values, and the `cmd` and `command` values in the code of Codex's `exec` and `js` tools). User records, tool results
and metadata are skipped, so the model reading SKILL.md, which quotes the commands, does not count as a call. A
command runs the program when one of the simple commands in the shell text, after quotes and escapes are resolved,
starts with the program; text that only quotes the command does not count. The final answer is the last one in the
output, without the output of the commands the model ran.

The fixed folder cannot be a symbolic link, so the cleanup cannot reach another folder. Each execution's output goes
to a folder with mode 0700, because it keeps the tool's raw output; `--output` must be inside `--folder`, outside
Git, so the cleanup removes it.

A failing case runs 2 more times and passes only if both retries pass; the output marks it as flaky. A tool passes
when all its cases pass. Each execution's result goes to `--output`, together with the tool's output.

Usage: python3 dev/acceptance/evals.py --folder <acceptance folder> --output <folder> [--tool claude|codex|grok|agy]...
!       [--language pt-br|en] [--case <name>]... [--without-2x]"""

import argparse
import datetime
import glob
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "dev" / "acceptance" / "evals"
MEASURED_ENVIRONMENT = ROOT / "dev" / "acceptance" / "environment.json"
# C09 and C34: the command text is read the way the shell reads it (`shell_commands`). A simple command runs the program
# when, after environment variables, `env` and Python with its options, the 1st word is the program's path and the 2nd
# is the command name. In Codex code, the `cmd` and `command` values count.
PROGRAM = "hopper_documentation.py"
SKILL_COMMANDS = ("request", "resume")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
BEFORE_COMMAND = {
    "{",
    "}",
    "!",
    "if",
    "then",
    "else",
    "elif",
    "do",
    "while",
    "until",
    "time",
    "exec",
    "command",
    "nohup",
}
ENVIRONMENT_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?")
# In Codex JavaScript code: an object's `cmd` or `command` key, unquoted, and the colon after a key.
COMMAND_KEY = re.compile(r"(?<![\w$.])(?:cmd|command)\s*:\s*")
OBJECT_KEY = re.compile(r"\s*:\s*")
# Model tool-call events in the histories of the 4 tools, and the keys that hold the call's input.
CALL_TYPES = {
    "tool_use",
    "tool-call",
    "function_call",
    "custom_tool_call",
    "local_shell_call",
    "commandexecution",
    "command_execution",
}
INPUT_KEYS = ("input", "args", "arguments", "action")
COMMAND_KEYS = {"command", "cmd", "commandline", "command_line"}
# Tool results, which repeat the command without being a model call.
RESULT_KEYS = {"tooluseresult", "output", "result", "aggregated_output", "aggregatedoutput", "stdout", "stderr"}
# Command output in the JSON events (`aggregated_output` in Codex), which does not count as the model's answer.
COMMAND_OUTPUT_KEYS = {"aggregated_output", "aggregatedoutput", "stdout", "stderr"}
# User records and metadata, which are not model calls.
USER_TYPES = {"user", "user_input", "usermessage", "user_message"}
METADATA_KEYS = {"metadata", "internal_chat_message_metadata_passthrough", "base_instructions"}
CODE_TOOLS = {"exec", "js"}
DEADLINE_SECONDS = 600
HISTORY_WAIT = 30
CASES_BY_LANGUAGE = 13
POSITIVES_BY_LANGUAGE = 6
# Headless mode of each tool (C27). `{prompt}` is the case text, `{folder}` the test folder and `{options}` the
# `WITHOUT_2X` options, at the position where they were tested.
COMMANDS = {
    "claude": ["claude", "-p", "{prompt}", "--output-format", "json", "--allowedTools", "Bash(python3:*)", "{options}"],
    "codex": ["codex", "exec", "--json", "--skip-git-repo-check", "-C", "{folder}", "{options}", "{prompt}"],
    "grok": ["grok", "-p", "{prompt}", "--output-format", "json", "{options}"],
    "agy": ["agy", "-p", "{prompt}", "--output-format", "json", "{options}"],
}
# Options that run the headless mode without the 2.x skill (C27), as measured on the test machine. Grok Build has no
# option to turn off a plugin and has to wait until the 2.x skill is uninstalled.
WITHOUT_2X = {
    "claude": ["--settings", '{"enabledPlugins":{"hopper-documentation-anth@hopper-documentation-anth":false}}'],
    "codex": ["-c", 'skills.config=[{name="hopper-documentation-openai:hopper-documentation-openai", enabled=false}]'],
    "agy": [],
}
# Fixed, trusted folder inside `--folder`, for the tool that only reads a project skill from a trusted folder. The name
# matches the folder already trusted on the test machine.
FIXED_FOLDERS = {"grok": "avaliacoes-grok"}
# Each tool's history by conversation id. For Antigravity only the end of the path is known (`.../brain/<id>/...`), so
# the search walks the account's `~/.gemini` folder.
HISTORIES = {
    "claude": ["~/.claude/projects/*/{conversation}.jsonl"],
    "codex": ["~/.codex/sessions/*/*/*/rollout-*-{conversation}.jsonl"],
    "grok": ["~/.grok/agent-host/sessions/{conversation}/session.sqlite"],
    "agy": [
        "~/.gemini/**/brain/{conversation}/.system_generated/logs/transcript_full.jsonl",
        "~/.gemini/**/brain/{conversation}/.system_generated/logs/transcript.jsonl",
    ],
}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def measured_values(tool, without_2x=False):
    """Project path of the skill, id field in the JSON output, fixed trusted folder and options without the 2.x skill,
    as measured on the test machine."""
    environment = json.loads(MEASURED_ENVIRONMENT.read_text(encoding="utf-8")) if MEASURED_ENVIRONMENT.is_file() else {}
    values = dict(environment.get("evals", {}).get(tool) or {})
    missing_items = [c for c in ("skill_folder", "conversation_field") if not values.get(c)]
    if missing_items:
        raise ValueError(
            "%s: missing measured values in dev/acceptance/environment.json: %s" % (tool, ", ".join(missing_items))
        )
    if without_2x and tool not in WITHOUT_2X:
        raise ValueError(
            "%s: the headless mode without the 2.x skill was not tested for this tool; its evals wait "
            "until the 2.x skill is uninstalled" % tool
        )
    values["options"] = list(WITHOUT_2X[tool]) if without_2x else []
    if tool in FIXED_FOLDERS:
        values["fixed_folder"] = FIXED_FOLDERS[tool]
    return values


def find_field(value, field):
    if isinstance(value, dict):
        if isinstance(value.get(field), str) and value[field]:
            return value[field]
        values = list(value.values())
    elif isinstance(value, list):
        values = value
    else:
        return None
    for v in values:
        match = find_field(v, field)
        if match:
            return match
    return None


def identifier(output, field):
    """Conversation id in the JSON output, as one document or as JSON lines."""
    try:
        documents = [json.loads(output)]
    except ValueError:
        documents = []
        for line in output.splitlines():
            try:
                documents.append(json.loads(line))
            except ValueError:
                continue
    for document in documents:
        match = find_field(document, field)
        if match:
            return match
    return None


def finds_history(tool, conversation):
    """Files of the 1st `HISTORIES` pattern that exists; for Antigravity, `transcript_full.jsonl` and, without it, the
    `transcript.jsonl` described in the tool's hook documentation."""
    patterns = [p.format(conversation=glob.escape(conversation)) for p in HISTORIES[tool]]
    limit = time.monotonic() + HISTORY_WAIT
    while True:
        for default in patterns:
            matches = sorted(glob.glob(os.path.expanduser(default), recursive=True))
            if matches:
                return matches
        if time.monotonic() > limit:
            return []
        time.sleep(1)


def from_user(value):
    """User record: role or type `user`, like Antigravity's `USER_INPUT` and Codex's `userMessage`."""
    return any(isinstance(value.get(c), str) and value[c].lower() in USER_TYPES for c in ("role", "type"))


def call_codes(value):
    """The JavaScript code of a Codex `exec` or `js` call: `input`, `code`, or `code` inside `arguments`."""
    for field in ("input", "code"):
        if isinstance(value.get(field), str):
            yield value[field]
    arguments = value.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            arguments = None
    if isinstance(arguments, dict) and isinstance(arguments.get("code"), str):
        yield arguments["code"]


def code_commands(code):
    """The `cmd` and `command` values in JavaScript code, without escapes. The code is read with its strings and
    comments, so a key inside a comment or another string does not count."""
    i, n, expects_value = 0, len(code), False
    while i < n:
        c = code[i]
        if code.startswith("//", i):
            end = code.find("\n", i)
            i = n if end < 0 else end
        elif code.startswith("/*", i):
            end = code.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif c in "'\"`":
            end = i + 1
            while end < n and code[end] != c:
                end += 2 if code[end] == "\\" else 1
            literal, i = code[i : end + 1], end + 1
            after = OBJECT_KEY.match(code, i)
            if expects_value:
                expects_value = False
                if literal[:1] == '"':
                    try:
                        yield json.loads(literal)
                        continue
                    except ValueError:
                        pass
                yield re.sub(r"\\(.)", r"\1", literal[1:-1])
            elif after and literal[1:-1] in ("cmd", "command"):
                expects_value, i = True, after.end()
        else:
            key = COMMAND_KEY.match(code, i)
            if key:
                expects_value, i = True, key.end()
            else:
                expects_value = expects_value and c.isspace()
                i += 1


def input_commands(value):
    """The commands in 1 tool call's input, as shell text or as an argument list: the values of the `COMMAND_KEYS` keys,
    also inside an input stored as JSON text."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return
    if isinstance(value, list):
        for item in value:
            yield from input_commands(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in COMMAND_KEYS and isinstance(item, str):
                yield item
            elif (
                key.lower() in COMMAND_KEYS
                and isinstance(item, list)
                and item
                and all(isinstance(v, str) for v in item)
            ):
                yield item
            elif isinstance(item, (dict, list)):
                yield from input_commands(item)


def call_commands(call):
    """The commands of 1 model tool-call event. For Codex `exec` and `js`, the `cmd` and `command` values in the code
    count; for other calls, the input (`input`, `args`, `arguments`, `action` or the event itself)."""
    if str(call.get("name") or "").lower() in CODE_TOOLS:
        for code in call_codes(call):
            yield from code_commands(code)
        return
    entries = [call[c] for c in INPUT_KEYS if c in call]
    for entry in entries or [{c: v for c, v in call.items() if c.lower() in COMMAND_KEYS}]:
        yield from input_commands(entry)


def result_line(value):
    """The event is a tool result, a comment, metadata or a message with role `tool`, `system` or `developer`: what it
    carries, even if shaped like a call, is not a model call."""
    kind = str(value.get("type") or "").lower().replace("-", "_")
    return (
        kind.endswith(("result", "output"))
        or kind == "comment"
        or "meta" in kind
        or str(value.get("role") or "").lower() in ("tool", "system", "developer")
    )


def commands_in(value):
    """Commands in the model's tool calls in 1 history document. Only call events count: the `tool_use` or `tool-call`
    block, the `function_call`, `custom_tool_call`, `local_shell_call` and `commandExecution` items, and each
    `tool_calls` item. User records, subagent chains (`isSidechain`), tool results and metadata are skipped, because
    they can repeat the command text."""
    if isinstance(value, list):
        for item in value:
            yield from commands_in(item)
        return
    if not isinstance(value, dict) or from_user(value) or value.get("isSidechain") is True or result_line(value):
        return
    if str(value.get("type") or "").lower() in CALL_TYPES:
        yield from call_commands(value)
        return
    for key, item in value.items():
        if key == "tool_calls" and isinstance(item, list):
            for call in item:
                if isinstance(call, dict):
                    yield from call_commands(call)
        elif key.lower() not in METADATA_KEYS and key.lower() not in RESULT_KEYS:
            yield from commands_in(item)


def shell_commands(text):
    """The words of each simple command in a shell text, as the shell reads them (C09). Quotes and backslashes remove a
    character's special meaning. Outside quotes, `;`, `&`, `|`, parentheses, backticks and line breaks separate
    commands, `#` at the start of a word opens a comment to the end of the line, and a backslash at the end of a line
    joins the 2 lines. A redirection target and a heredoc body are not command words, a command substitution inside
    double quotes is read as another shell text, and arithmetic is not a command. With unclosed quotes or a
    redirection without a target, only the commands on the previous lines count, because those are the ones the shell
    runs before the syntax error. The reader decides by syntax and assumes a valid command: it does not evaluate
    conditions or expand variables (C09)."""
    commands, words, heredocs = [], [], []
    word, raw_word, wait, invalid, line = None, True, None, False, 0
    i, n, dollar = 0, len(text), -2

    def close_word():
        nonlocal word, raw_word, wait
        if word is not None:
            if wait is None:
                words.append(word)
            elif wait != "target":
                heredocs.append((word, wait == "heredoc-"))
            wait = None
        word, raw_word = None, True

    def close_command():
        nonlocal wait, invalid
        close_word()
        # A redirection without a target is a syntax error: the shell runs nothing on this line.
        invalid, wait = invalid or wait is not None, None
        if words:
            commands.append(list(words))
            del words[:]

    while i < n:
        c = text[i]
        if c == "\\":
            if text[i + 1 : i + 2] == "\n":
                i += 2
                continue
            word, raw_word = (word or "") + (text[i + 1 : i + 2] or "\\"), False
            i += 2
        elif c == "'" and dollar == i - 1:
            # `$'...'` quotes: a backslash escapes the next character, and the dollar sign is not part of the word.
            j = i + 1
            while j < n and text[j] != "'":
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                return commands[:line]
            word, raw_word = word[:-1] + ansi_quotes(text[i + 1 : j]), False
            i = j + 1
        elif c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                return commands[:line]
            word, raw_word = (word or "") + text[i + 1 : end], False
            i = end + 1
        elif c == '"':
            if dollar == i - 1:
                word = word[:-1]  # `$"..."` quotes: the dollar sign is not part of the word.
            parts, j = [], i + 1
            while j < n and text[j] != '"':
                if text[j] == "\\" and text[j + 1 : j + 2] in ('"', "\\", "$", "`", "\n"):
                    parts.append("" if text[j + 1] == "\n" else text[j + 1])
                    j += 2
                elif text.startswith("$((", j) and arithmetic_end(text, j + 1):
                    end = arithmetic_end(text, j + 1)
                    commands.extend(shell_commands('"' + text[j + 3 : end - 2].replace('"', "") + '"')[:-1])
                    parts.append(UNKNOWN_RESULT)
                    j = end
                elif text.startswith("$(", j) or text[j] == "`":
                    end = substitution_end(text, j)
                    if end is None:
                        return commands[:line]
                    commands.extend(shell_commands(inside_substitution(text, j, end)))
                    parts.append(UNKNOWN_RESULT)
                    j = end + 1
                else:
                    parts.append(text[j])
                    j += 1
            if j >= n:
                return commands[:line]
            word, raw_word = (word or "") + "".join(parts), False
            i = j + 1
        elif c in " \t\r":
            close_word()
            i += 1
        elif c == "\n":
            close_command()
            if invalid:
                return commands[:line]
            line = len(commands)
            i += 1
            for delimiter, without_tabs in heredocs:
                while i < n:
                    end = text.find("\n", i)
                    end = n if end < 0 else end
                    body = text[i:end]
                    i = min(n, end + 1)
                    if (body.lstrip("\t") if without_tabs else body) == delimiter:
                        break
            heredocs = []
        elif c == "#" and word is None:
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif c == "&" and text[i + 1 : i + 2] == ">":
            # `&>file` and `&>>file` redirect both outputs: the `&` does not separate commands.
            close_word()
            wait, i = "target", i + (3 if text[i + 2 : i + 3] == ">" else 2)
        elif c == "`" or text.startswith("$(", i) or (c in "<>" and text[i + 1 : i + 2] == "("):
            # Command or process substitution and arithmetic: the commands inside run, and the result, which the reader
            # does not know, is part of the word where it appears.
            counts = arithmetic_end(text, i + 1) if text.startswith("$((", i) else None
            end = counts or substitution_end(text, i)
            if end is None:
                return commands[:line]
            if counts:
                commands.extend(shell_commands('"' + text[i + 3 : end - 2].replace('"', "") + '"')[:-1])
            else:
                commands.extend(shell_commands(inside_substitution(text, i, end)))
            word, raw_word = (word or "") + UNKNOWN_RESULT, False
            i = end if counts else end + 1
        elif c in "<>":
            if word is not None and raw_word and word.isdigit():
                word = None
            close_word()
            if text.startswith("<<<", i):
                wait, i = "target", i + 3
            elif text.startswith("<<-", i):
                wait, i = "heredoc-", i + 3
            elif text.startswith("<<", i):
                wait, i = "heredoc", i + 2
            else:
                wait, i = "target", i + 1
                while i < n and text[i] in "<>&|":
                    i += 1
        elif text.startswith("((", i) and arithmetic_end(text, i):
            # Arithmetic, as in `$((1 + 2))` and `((i++))`: its text is not a command, but a command substitution inside
            # it runs, as inside double quotes.
            end = arithmetic_end(text, i)
            commands.extend(shell_commands('"' + text[i + 2 : end - 2].replace('"', "") + '"')[:-1])
            i = end
        elif c in ";&|()`":
            close_command()
            i += 1
        else:
            if c == "$":
                dollar = i
            word = (word or "") + c
            i += 1
    close_command()
    return commands[:line] if invalid else commands


# Stands in for the result of a command substitution, which the reader does not run.
UNKNOWN_RESULT = "\0"
ANSI_ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|c.|.)", re.S)
ANSI_LETTERS = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


def ansi_quotes(body):
    """The text of `$'...'` quotes, with bash escapes: letters, octal, hexadecimal, Unicode and control characters."""

    def character(m):
        e = m.group(1)
        try:
            if e[0] == "x":
                return chr(int(e[1:], 16))
            if e[0] in "01234567":
                return chr(int(e, 8) & 0xFF)
            if e[0] in "uU" and len(e) > 1:
                return chr(int(e[1:], 16))
            if e[0] == "c" and len(e) > 1:
                return chr(ord(e[1]) & 0x1F)
        except (ValueError, OverflowError):
            return ""
        return ANSI_LETTERS.get(e, e)

    return ANSI_ESCAPE.sub(character, body)


def inside_substitution(text, start, end):
    """The command text of a substitution from `start` to `end`. Between backticks, a backslash before another
    backslash, a backtick or a dollar sign is removed before the text is read, as the shell does."""
    if text[start] == "`":
        return re.sub(r"\\([\\`$])", r"\1", text[start + 1 : end])
    return text[start + 2 : end]


def arithmetic_end(text, start):
    """The position after the `))` that closes the arithmetic opened by the `((` at `start`, or None when the text is
    not arithmetic. As in bash, it is arithmetic when the `)` that closes the 2nd parenthesis is followed by another
    `)`; otherwise they are 2 subshells, as in `((a); (b))`."""
    end = substitution_end(text, start)
    return end + 2 if end is not None and text[end + 1 : end + 2] == ")" else None


def substitution_end(text, start):
    """The position of the `)` that closes the `$(` opened at `start`, or of the backtick that closes the backtick, or
    None."""
    if text[start] == "`":
        i = start + 1
        while i < len(text) and text[i] != "`":
            i += 2 if text[i] == "\\" else 1
        return i if i < len(text) else None
    open_depth, i, started = 0, start + 1, False
    while i < len(text):
        c = text[i]
        # `started`: the previous character, unescaped, lets a word start here.
        before, started = started, c in " \t\n;(|&"
        if c == "\\":
            i += 1
        elif c == '"' or (c == "'" and text[i - 1] == "$"):
            # Double quotes and `$'...'` quotes: a backslash escapes the next character, and a command substitution
            # inside double quotes has its own quotes and parentheses.
            i += 1
            while i < len(text) and text[i] != c:
                if text[i] == "\\":
                    i += 2
                elif c == '"' and (text.startswith("$(", i) or text[i] == "`"):
                    i = substitution_end(text, i)
                    if i is None:
                        return None
                    i += 1
                else:
                    i += 1
            if i >= len(text):
                return None
        elif c == "'":
            i = text.find("'", i + 1)
            if i < 0:
                return None
        elif c == "#" and before:
            # Comment inside the substitution: it runs to the end of the line, and the next line starts another word.
            i = text.find("\n", i)
            if i < 0:
                return None
            started = True
        elif c == "(":
            open_depth += 1
        elif c == ")":
            open_depth -= 1
            if open_depth == 0:
                return i
        i += 1
    return None


def runs_program(words, name, level=0):
    """The command runs `hopper_documentation.py <name>`. The program can be preceded by environment variables, words
    like `then` and `exec`, `env`, `timeout` and Python with its options; the `-c` text of a shell and the arguments
    of `eval` are another shell text."""
    i = 0
    while i < len(words) and (ENVIRONMENT_VARIABLE.match(words[i]) or words[i] in BEFORE_COMMAND):
        i += 1
    if i < len(words) and os.path.basename(words[i]) == "env":
        i += 1
        while i < len(words) and (ENVIRONMENT_VARIABLE.match(words[i]) or words[i].startswith("-")):
            i += 2 if words[i] in ("-u", "--unset", "-C", "--chdir") else 1
    if i < len(words) and words[i] == "timeout":
        i += 1
        while i < len(words) and words[i].startswith("-"):
            i += 2 if words[i] in ("-s", "-k") else 1
        i += 1
    if i < len(words) and os.path.basename(words[i]) in SHELLS:
        has_c, j, arguments = False, 0, words[i + 1 :]
        while j < len(arguments) and len(arguments[j]) > 1 and arguments[j][0] in "-+":
            option = arguments[j]
            if option == "--":
                j += 1
                break
            short = not option.startswith("--")
            has_c = has_c or (short and option[0] == "-" and "c" in option)
            j += (
                2
                if option in ("--rcfile", "--init-file")
                else 1 + (sum(letter in "oO" for letter in option[1:]) if short else 0)
            )
        return has_c and j < len(arguments) and level < 3 and text_runs_program(arguments[j], name, level + 1)
    if i < len(words) and words[i] == "eval":
        return level < 3 and text_runs_program(" ".join(words[i + 1 :]), name, level + 1)
    if i < len(words) and PYTHON.fullmatch(os.path.basename(words[i])):
        i += 1
        while i < len(words) and words[i].startswith("-") and words[i] not in ("-c", "-m"):
            i += 2 if words[i] in ("-W", "-X", "--check-hash-based-pycs") else 1
    return i + 1 < len(words) and os.path.basename(words[i]) == PROGRAM and words[i + 1] == name


def text_runs_program(text, name, level=0):
    return any(runs_program(words, name, level) for words in shell_commands(text))


def calls_the_command(command, name):
    """The command, as shell text or as an argument list, runs the skill's `name` command (C09 and C34)."""
    if isinstance(command, list):
        return runs_program(command, name)
    return PROGRAM in re.sub(r"[\\\"'$\n]", "", command) and text_runs_program(command, name)


def history_documents(path):
    data = Path(path).read_bytes()
    if data.startswith(b"SQLite format 3\x00"):
        database = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            tables = [t for (t,) in database.execute("select name from sqlite_master where type = 'table'")]
            for table in tables:
                for line in database.execute('select * from "%s"' % table.replace('"', '""')):
                    for value in line:
                        if isinstance(value, bytes):
                            value = value.decode("utf-8", "replace")
                        if isinstance(value, str):
                            try:
                                yield json.loads(value)
                            except ValueError:
                                continue
        finally:
            database.close()
        return
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def command_calls(paths):
    """How many calls of each skill command the history has (C09 and C34)."""
    commands = [c for path in paths for document in history_documents(path) for c in commands_in(document)]
    return {name: sum(1 for c in commands if calls_the_command(c, name)) for name in SKILL_COMMANDS}


def without_command_output(value):
    """The JSON value without the output of the commands the model ran, so only its answer counts as output."""
    if isinstance(value, dict):
        return {k: without_command_output(v) for k, v in value.items() if k.lower() not in COMMAND_OUTPUT_KEYS}
    if isinstance(value, list):
        return [without_command_output(v) for v in value]
    return value


def final_response(document):
    """The final answer text of 1 JSON document in the output: `result` of the final event (Claude Code and Grok Build),
    `response` (agy) or the text of the `agent_message` item (Codex). The `result` of an event of another type, like
    a tool result, is not an answer."""
    # A message with role `tool`, `system`, `developer` or `user` is not the model's answer.
    if not isinstance(document, dict) or str(document.get("role") or "").lower() in (
        "tool",
        "system",
        "developer",
        "user",
    ):
        return []
    kind = document.get("type")
    texts = [
        document[c] for c in ("result", "response") if isinstance(document.get(c), str) and kind in (None, "result")
    ]
    # In Codex, the answer item comes in the `item.completed` event; an item inside another event is not the answer.
    item = document.get("item") if isinstance(document.get("item"), dict) and kind in (None, "item.completed") else {}
    if item.get("type") in ("agent_message", "agentMessage") and isinstance(item.get("text"), str):
        texts.append(item["text"])
    return texts


def output_texts(output):
    """The tool's final answer text, without JSON escapes, command output and metadata, to look for the expected texts.
    Of the answers in the output, only the last one counts, because the earlier ones are intermediate. Output that is
    not JSON counts as it came."""
    parts, valid_json = [], False
    for line in [output] + output.splitlines():
        try:
            document = json.loads(line)
        except ValueError:
            continue
        valid_json = True
        parts += final_response(without_command_output(document))
    return (parts[-1] if parts else "") if valid_json else output


def prepare_folder(base, tool, language, case, attempt, values, project=None):
    if values.get("fixed_folder"):
        folder = base.parent / values["fixed_folder"]
        trusted = str(base.parent.resolve() / values["fixed_folder"])
        if folder.is_symlink() or not folder.is_dir() or os.path.realpath(str(folder)) != trusted:
            raise ValueError(
                "%s: the fixed folder %s does not exist or is a symbolic link; it must be created and "
                "marked as trusted on the test machine" % (tool, folder)
            )
        for item in folder.iterdir():
            if item.is_dir() and not item.is_symlink():
                shutil.rmtree(str(item))
            else:
                item.unlink()
    else:
        folder = base / ("%s-%s-%s-%d" % (tool, language, case.name, attempt))
        folder.mkdir(parents=True)
    source = ROOT / "hopper-documentation" / "skills" / "hopper-documentation"
    shutil.copytree(
        str(source),
        str(folder / values["skill_folder"] / "hopper-documentation"),
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    if project:
        shutil.copytree(str(ROOT / project), str(folder), dirs_exist_ok=True)
    return folder.resolve()


def close_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run_once(tool, language, case, attempt, base, output, values):
    expected = json.loads((case / "expected.json").read_text(encoding="utf-8"))
    triggers = expected["triggers"]
    expected_command = expected.get("command", "request")
    prompt = (case / "prompt.md").read_text(encoding="utf-8").strip()
    folder = prepare_folder(base, tool, language, case, attempt, values, expected.get("project"))
    command = []
    for a in COMMANDS[tool]:
        if a == "{options}":
            command += values["options"]
        else:
            command.append(a.replace("{prompt}", prompt).replace("{folder}", str(folder)))
    env = dict(os.environ, HOPPER_DOCUMENTATION_RUN="1")
    destination = output / tool / language / case.name / str(attempt)
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = {
        "tool": tool,
        "language": language,
        "case": case.name,
        "attempt": attempt,
        "triggers": triggers,
        "expected_command": expected_command if triggers else None,
        "folder": str(folder),
        "command": command,
        "failures": [],
    }
    start = time.monotonic()
    with (
        (destination / "stdout.txt").open("w", encoding="utf-8") as out,
        (destination / "stderr.txt").open("w", encoding="utf-8") as err,
    ):
        process = None
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                cwd=str(folder),
                env=env,
                start_new_session=True,
            )
            result["code"] = process.wait(timeout=DEADLINE_SECONDS)
        except subprocess.TimeoutExpired:
            close_group(process)
            result["code"] = process.returncode
            result["failures"].append("timed out")
        except OSError as error:
            result["code"] = None
            result["failures"].append("could not run %s: %s" % (tool, error))
    result["seconds"] = round(time.monotonic() - start, 1)
    if result["code"] not in (0, None) and "timed out" not in result["failures"]:
        result["failures"].append("%s exited with code %s" % (tool, result["code"]))
    tool_output = (destination / "stdout.txt").read_text(encoding="utf-8")
    conversation = identifier(tool_output, values["conversation_field"])
    result["conversation"] = conversation
    if not conversation:
        result["failures"].append("no %s field in the JSON output" % values["conversation_field"])
    else:
        histories = finds_history(tool, conversation)
        result["histories"] = histories
        if not histories:
            result["failures"].append("conversation history not found")
        else:
            calls = command_calls(histories)
            result["calls"] = calls
            if triggers and not calls[expected_command]:
                result["failures"].append("the positive case did not call the command " + expected_command)
            for name in sorted(calls):
                if not triggers and calls[name]:
                    result["failures"].append("the negative case called the command " + name)
    if triggers and expected.get("output_contains"):
        text = output_texts(tool_output)
        if not any(t in text for t in expected["output_contains"]):
            result["failures"].append(
                "the output has none of the expected texts: " + ", ".join(expected["output_contains"])
            )
    result["passed"] = not result["failures"]
    write_json(destination / "result.json", result)
    return result


def run_case(tool, language, case, base, output, values):
    """1st execution; if it fails, 2 more, and the case passes only if both pass (C27)."""
    executions = [run_once(tool, language, case, 1, base, output, values)]
    if not executions[0]["passed"]:
        executions += [run_once(tool, language, case, n, base, output, values) for n in (2, 3)]
    approved_one = executions[0]["passed"] or all(e["passed"] for e in executions[1:])
    return {
        "tool": tool,
        "language": language,
        "case": case.name,
        "passed": approved_one,
        "flaky": not executions[0]["passed"] and any(e["passed"] for e in executions[1:]),
        "failures": [f for e in executions for f in e["failures"]],
    }


def select_cases(languages, names):
    cases = []
    for language in languages:
        folder = CASES / language
        all_dirs = sorted(p for p in folder.iterdir() if p.is_dir())
        expected_ones = [
            json.loads((p / "expected.json").read_text(encoding="utf-8")).get("triggers") for p in all_dirs
        ]
        positives = POSITIVES_BY_LANGUAGE
        if (
            len(all_dirs) != CASES_BY_LANGUAGE
            or expected_ones.count(True) != positives
            or expected_ones.count(False) != CASES_BY_LANGUAGE - positives
        ):
            raise ValueError(
                "%s: each language needs %d positive and %d negative cases"
                % (language, positives, CASES_BY_LANGUAGE - positives)
            )
        cases += [p for p in all_dirs if not names or p.name in names]
    missing_items = set(names) - {p.name for p in cases}
    if missing_items:
        raise ValueError("unknown cases: " + ", ".join(sorted(missing_items)))
    return cases


def inside_folder(path, folder):
    """`path` is `folder` or inside it. The comparison is by name and, for what already exists, by file identity, so it
    also holds with a different case or Unicode form of the name."""
    for candidate in [path] + list(path.parents):
        try:
            if candidate == folder or os.path.samefile(str(candidate), str(folder)):
                return True
        except OSError:
            continue
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Trigger evals: runs each tool headless on the eval cases.")
    parser.add_argument("--folder", type=Path, required=True, help="acceptance folder that holds the test folders")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tool", action="append", choices=sorted(COMMANDS))
    parser.add_argument("--language", choices=["pt-br", "en"])
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--without-2x", action="store_true", help="run with the options that turn off the 2.x skill")
    args = parser.parse_args(argv)
    try:
        folder = args.folder.resolve()
        if not inside_folder(args.output.resolve(), folder):
            raise ValueError("--output must be inside --folder, so the cleanup removes it")
        tools = args.tool or sorted(COMMANDS)
        values = {f: measured_values(f, args.without_2x) for f in tools}
        for fixed in sorted(set(FIXED_FOLDERS.values()) | {v.get("fixed_folder") for v in values.values()} - {None}):
            # The fixed folder is emptied before every case, so output inside it would be deleted by the next case.
            if inside_folder(args.output.resolve(), folder / fixed):
                raise ValueError("--output cannot be inside the fixed folder %s, which every case empties" % fixed)
        for f in tools:
            fixed = values[f].get("fixed_folder")
            if fixed and not (args.folder.resolve() / fixed).is_dir():
                raise ValueError(
                    "%s: the fixed folder %s does not exist; it must be created and marked as trusted "
                    "on the test machine" % (f, args.folder.resolve() / fixed)
                )
        cases = select_cases([args.language] if args.language else ["pt-br", "en"], args.case)
        for f in tools:
            if not shutil.which(COMMANDS[f][0]):
                raise ValueError("%s not found in PATH" % COMMANDS[f][0])
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        base = args.folder.resolve() / ("evals-" + stamp)
        output = args.output.resolve() / stamp
        output.mkdir(parents=True, mode=0o700)
        os.chmod(str(output), 0o700)
    except (OSError, ValueError) as error:
        print("could not prepare the evals: %s" % error, file=sys.stderr)
        return 2
    results = []
    for tool in tools:
        for case in cases:
            r = run_case(tool, case.parent.name, case, base, output, values[tool])
            results.append(r)
            state = "passed" if r["passed"] else "failed"
            extra = " · flaky" if r["flaky"] else ""
            details = " · " + "; ".join(r["failures"]) if r["failures"] else ""
            print("%s/%s/%s: %s%s%s" % (tool, r["language"], r["case"], state, extra, details), flush=True)
    for tool in tools:
        from_tool = [r for r in results if r["tool"] == tool]
        print("%s: %s" % (tool, "passed" if all(r["passed"] for r in from_tool) else "failed"))
    approved = sum(r["passed"] for r in results)
    write_json(output / "summary.json", {"total": len(results), "passed": approved, "cases": results})
    print("evals run: %d, passed: %d, failed: %d" % (len(results), approved, len(results) - approved))
    return 0 if approved == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
