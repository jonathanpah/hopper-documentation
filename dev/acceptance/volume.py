#!/usr/bin/env python3
"""Expected volume of a history, by the counting rule in the spec. An independent reference for the tests.

Usage: python3 dev/acceptance/volume.py <history> --surface <surface> [--since <position>] [--until <position>]

Surfaces: claude-code, codex, grok-build-terminal (the session's SQLite), grok-build-editor (the `transcript_path`
JSONL; with a .sqlite file, the terminal rule applies) and antigravity.

The position is the number of bytes read in a JSONL history and the last `rowid` read in a SQLite one. Without
`--since`, counting starts at the beginning; without `--until`, it goes to the end. A JSONL history only counts
complete lines, ending in a line break, that end by the `--until` position.

Prints 1 JSON object with the characters, the images, the divisor and the estimated tokens, which are the characters
divided by the C07 divisor, rounded up, plus 5,000 per image.

This program does not import the plugin's program. It was written from the counting rule, and the field names of the
other surfaces come from captures of the real tools."""

import argparse
import json
import re
import math
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

DIVISORS = {"claude-code": 2.2, "codex": 3.5, "grok-build-terminal": 3.5, "grok-build-editor": 3.5, "antigravity": 3.5}
TOKENS_PER_IMAGE = 5000


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Tally:
    def __init__(self):
        self.characters = 0
        self.images = 0

    def text(self, value):
        if isinstance(value, str):
            self.characters += len(value)

    def call(self, name, hook_input):
        """Name plus the input as compact JSON. A text input that is JSON counts by its value."""
        self.text(name or "")
        if isinstance(hook_input, str):
            try:
                hook_input = json.loads(hook_input)
            except ValueError:
                self.text(hook_input)
                return
        if hook_input is not None:
            self.text(compact(hook_input))

    def unknown(self, value):
        """Block or item of unknown type: every text inside it counts, under any key except `type`, and it never counts
        as an image (R09 edge case)."""
        if isinstance(value, str):
            self.text(value)
        elif isinstance(value, list):
            for item in value:
                self.unknown(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key != "type":
                    self.unknown(item)

    def result(self, value):
        """Text of a tool result. Images inside it count as images, without their content."""
        if isinstance(value, str):
            self.text(value)
        elif isinstance(value, list):
            for item in value:
                self.result(item)
        elif isinstance(value, dict):
            kind = value.get("type")
            if kind in ("image", "input_image") or value.get("mimeType", "").startswith("image/"):
                self.images += 1
            elif "text" in value and isinstance(value["text"], str):
                self.text(value["text"])
            elif "content" in value:
                self.result(value["content"])
            elif "output" in value:
                self.result(value["output"])


# --- JSONL ------------------------------------------------------------------------------------------------------------


def jsonl_lines(path, since, until):
    data = Path(path).read_bytes()
    end = len(data) if until is None else min(until, len(data))
    position = since or 0
    while position < end:
        newline_at = data.find(b"\n", position)
        if newline_at < 0 or newline_at + 1 > end:
            break
        line = data[position:newline_at]
        position = newline_at + 1
        if line.strip():
            yield json.loads(line.decode("utf-8"))


# Claude Code blocks that hold the attached file or the encrypted reasoning: they do not count.
S1_WITHOUT_COUNT = ("document", "redacted_thinking")


def s1_content(content, c):
    """Content of a Claude Code message, as text or as a list of blocks."""
    if isinstance(content, str):
        c.text(content)
        return
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        b = block.get("type")
        if b == "text":
            c.text(block.get("text"))
        elif b == "thinking":
            c.text(block.get("thinking"))
        elif b == "tool_use":
            c.call(block.get("name"), block.get("input"))
        elif b == "tool_result":
            c.result(block.get("content"))
        elif b == "image":
            c.images += 1
        elif b not in S1_WITHOUT_COUNT:
            c.unknown(block)


def claude_code(records, c):
    for r in records:
        kind = r.get("type")
        if kind == "attachment":
            attachment = r.get("attachment") or {}
            if isinstance(attachment, dict) and attachment.get("type") == "queued_command":
                # The `prompt` comes as text or as a list of blocks and counts as the content of a message.
                s1_content(attachment.get("prompt"), c)
            continue
        if kind not in ("user", "assistant"):
            continue
        message = r.get("message")
        s1_content(message.get("content") if isinstance(message, dict) else None, c)


def codex(records, c):
    for r in records:
        if r.get("type") != "response_item":
            continue
        p = r.get("payload") or {}
        kind = p.get("type")
        if kind == "message":
            for item in p.get("content") or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") in ("input_text", "output_text"):
                    c.text(item.get("text"))
                elif item.get("type") == "input_image":
                    c.images += 1
                else:
                    c.unknown(item)
        elif kind == "reasoning":
            for item in (p.get("summary") or []) + (p.get("content") or []):
                if isinstance(item, dict):
                    c.text(item.get("text"))
        elif kind == "function_call":
            c.call(p.get("name"), p.get("arguments"))
        elif kind == "custom_tool_call":
            c.call(p.get("name"), p.get("input"))
        elif kind in ("function_call_output", "custom_tool_call_output"):
            c.result(p.get("output"))


def grok_build_editor(records, c):
    for r in records:
        if r.get("role") not in ("user", "assistant"):
            continue
        message = r.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str):
            c.text(content)
            c.images += images_of_image_files(content)
            continue
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                text = block.get("text") or ""
                c.text(text)
                c.images += images_of_image_files(text) if isinstance(text, str) else 0
            elif block.get("type") == "tool_use":
                c.call(block.get("name"), block.get("input"))
            else:
                # Block of unknown type: its texts count (R09 edge case).
                c.unknown(block)


def images_of_image_files(text):
    """Each file listed in an <image_files> block is 1 image."""
    total, start = 0, 0
    while True:
        a = text.find("<image_files>", start)
        if a < 0:
            return total
        b = text.find("</image_files>", a)
        body = text[a + len("<image_files>") : b if b >= 0 else len(text)]
        # The block has 1 sentence before and 1 after the list; only the numbered lines ("1. <path>") are files.
        total += sum(1 for line in body.splitlines() if re.match(r"\s*\d+\.\s+\S", line))
        start = b + 1 if b >= 0 else len(text)


def antigravity(records, c):
    for r in records:
        kind = r.get("type")
        if kind not in ("USER_INPUT", "PLANNER_RESPONSE", "GENERIC"):
            continue
        for field in ("content", "thinking") if kind == "PLANNER_RESPONSE" else ("content",):
            value = r.get(field)
            if isinstance(value, str):
                c.text(value)
            elif value is not None:
                # Field in an unknown shape: its texts count (R09 edge case).
                c.unknown(value)
        if kind == "PLANNER_RESPONSE":
            calls = r.get("tool_calls")
            for call in calls if isinstance(calls, list) else []:
                if isinstance(call, dict):
                    c.call(call.get("name"), call.get("args"))
        media_items = r.get("media")
        c.images += len(media_items) if isinstance(media_items, list) else 0


# --- Grok Build SQLite ------------------------------------------------------------------------------------------------


def sqlite_messages(path, since, until):
    # The URI carries the encoded absolute path, so `#`, `?` and `%` in the name do not cut the path.
    conn = sqlite3.connect("file:" + quote(str(Path(path).resolve())) + "?mode=ro", uri=True)
    try:
        sql = "SELECT rowid, value FROM cursorDiskKV WHERE rowid > ?"
        args = [since or 0]
        if until is not None:
            sql += " AND rowid <= ?"
            args.append(until)
        for rowid, value in conn.execute(sql + " ORDER BY rowid", args):
            if isinstance(value, bytes):
                try:
                    value = value.decode("utf-8")
                except UnicodeDecodeError:
                    continue
            if not isinstance(value, str) or not value.startswith("{"):
                continue
            try:
                message = json.loads(value)
            except ValueError:
                continue
            if isinstance(message, dict) and message.get("role") in ("user", "assistant", "tool"):
                yield message
    finally:
        conn.close()


def grok_build_terminal(messages, c):
    for m in messages:
        content = m.get("content")
        if isinstance(content, str):
            c.text(content)
            continue
        for block in content or []:
            if not isinstance(block, dict):
                continue
            b = block.get("type")
            if b == "text":
                c.text(block.get("text"))
            elif b == "reasoning":
                c.text(block.get("text"))
            elif b == "tool-call":
                c.call(block.get("toolName"), block.get("args", block.get("input")))
            elif b == "tool-result":
                c.result(block.get("result", block.get("output")))
                # An image read by a tool only shows up in `experimental_content`, whose text repeats `result`.
                for item in block.get("experimental_content") or []:
                    if isinstance(item, dict) and item.get("type") == "image":
                        c.images += 1
            elif b == "image":
                c.images += 1
            else:
                # Block of unknown type: its texts count (R09 edge case).
                c.unknown(block)


# --- running ----------------------------------------------------------------------------------------------------------


def count_volume(path, surface, since=None, until=None):
    c = Tally()
    sqlite = Path(path).suffix == ".sqlite"
    if surface == "grok-build-terminal" or (surface == "grok-build-editor" and sqlite):
        grok_build_terminal(sqlite_messages(path, since, until), c)
    else:
        reader = {
            "claude-code": claude_code,
            "codex": codex,
            "grok-build-editor": grok_build_editor,
            "antigravity": antigravity,
        }[surface]
        reader(jsonl_lines(path, since, until), c)
    divisor = DIVISORS[surface]
    tokens = math.ceil(c.characters / divisor) + TOKENS_PER_IMAGE * c.images
    return {
        "surface": surface,
        "characters": c.characters,
        "images": c.images,
        "divisor": divisor,
        "estimated_tokens": tokens,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("history")
    parser.add_argument("--surface", required=True, choices=sorted(DIVISORS))
    parser.add_argument("--since", type=int)
    parser.add_argument("--until", type=int)
    args = parser.parse_args()
    print(json.dumps(count_volume(args.history, args.surface, args.since, args.until), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
