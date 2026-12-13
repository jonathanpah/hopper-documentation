#!/usr/bin/env python3
"""Checks a documentation folder against the documented format.

Usage:
    python3 dev/acceptance/checker.py <documentation folder> --language pt-br|en
        [--scenario dev/acceptance/scenario.json --conversation <code>]

Prints the number of checks run, passed and failed, and exits with code 0 only if every check that ran passed. A
check that cannot find the object it must check fails.

  F1   folder tree: index, conversations subfolder and one folder per conversation
  F2   document 2: title, message headers and the records comment of each message
  F3   document 3: one block per range, in order, each with a subject line and sourced paragraphs
  F4   documents 4 to 6: required fields, allowed status, source and range formats, valid replacements
  F5   document 7: title, header lines and the 9 sections in order
  F6   document 1: reading order, columns and one row per conversation
  F7   documents 3 to 7: paragraph and sentence length
  F8   documents 3 to 7: every cited message and item exists
  F9   scenario (only with --scenario): the scripted conversation was documented as expected
  F10  no unexpected files in the folder

Without `--scenario`, F9 shows as "not applicable" and stays out of the total. F3 and F5 do too when every
conversation in the folder only has the copy made before any writer run (R58 and R59), except with `--scenario`,
where the scripted conversation must have documents 3 and 7. F4 checks the whole form of source and status, and F9
also checks the meaning of the scripted decision, which must not come back negated.

Based on the checker of the 2.1.0 Claude Code plugin, with the 3.0.0 changes: the authors of the 4 tools, the header
lines of document 7 (F5), the reading order and the "Tool" column of document 1 (F6), the conversation given by
`--conversation` (F9) and a root that accepts the files of the old format (F10)."""

import argparse
import json
import re
import sys
from pathlib import Path

TEXTS = {
    "pt-br": {
        "conversations": "conversas",
        "d1": "1-indice.md",
        "d2": "2-conversa-integral.md",
        "d3": "3-conversa-simplificada.md",
        "d4": "4-decisoes.md",
        "d5": "5-funcoes.md",
        "d6": "6-pendencias.md",
        "d7": "7-handoff.md",
        "title_d2": "# Conversa integral · ",
        "title_d3": "# Conversa simplificada · ",
        "title_d7": "# Handoff · ",
        "source": "Origem",
        "status": "Situação",
        "range": "Intervalo da rodada",
        "last_covered": "Última mensagem coberta",
        "no_full": "sem conversa integral",
        "subject": "**Assunto: ",
        "user": "Usuário",
        "ais": ["Claude", "Codex", "Grok", "Gemini"],
        "authors": [
            "Usuário",
            "Claude",
            "Codex",
            "Grok",
            "Gemini",
            "Resposta do usuário",
            "Plano aprovado",
            "Plano",
            "Relato de agente",
            "Evento",
        ],
        "statuses": {
            "d4": ["vigente", "substituída por ", "revogada em "],
            "d5": ["concluída", "substituída por ", "desfeita em "],
            "d6": ["aberta", "encerrada em "],
        },
        "substituida": "substituída por ",
        "tool": "Ferramenta: ",
        "hidden": "[oculto]",
        "d7_header": [
            "Conversa",
            "Ferramenta",
            "Pasta do projeto",
            "Assunto",
            "Última mensagem coberta",
            "Data da rodada",
            "Redator",
        ],
        "d7_sections": [
            "Objetivo",
            "Pautas e estado atual",
            "Próximo passo",
            "Decisões e autorizações vigentes",
            "Restrições vigentes",
            "Descobertas e tentativas descartadas",
            "Pendências e compromissos",
            "Lacunas",
            "Como retomar",
        ],
        "reading_order": "## Ordem de leitura",
        "conversations_section": "## Conversas",
        "d1_columns": ["Conversa", "Ferramenta", "Início", "Última mensagem", "Última rodada", "Resultado", "Assunto"],
        "metadata": [
            "Conversa",
            "Ferramenta",
            "Pasta do projeto",
            "Fuso dos horários",
            "Origem",
            "Situação",
            "Intervalo da rodada",
            "Recomendação",
            "Depende de",
            "Assunto",
            "Última mensagem coberta",
            "Data da rodada",
            "Redator",
        ],
    },
    "en": {
        "conversations": "conversations",
        "d1": "1-index.md",
        "d2": "2-full-conversation.md",
        "d3": "3-simplified-conversation.md",
        "d4": "4-decisions.md",
        "d5": "5-completed-work.md",
        "d6": "6-pending.md",
        "d7": "7-handoff.md",
        "title_d2": "# Full conversation · ",
        "title_d3": "# Simplified conversation · ",
        "title_d7": "# Handoff · ",
        "source": "Source",
        "status": "Status",
        "range": "Run range",
        "last_covered": "Last covered message",
        "no_full": "no full conversation",
        "subject": "**Subject: ",
        "user": "User",
        "ais": ["Claude", "Codex", "Grok", "Gemini"],
        "authors": [
            "User",
            "Claude",
            "Codex",
            "Grok",
            "Gemini",
            "User answer",
            "Approved plan",
            "Plan",
            "Agent report",
            "Event",
        ],
        "statuses": {
            "d4": ["in force", "replaced by ", "revoked in "],
            "d5": ["done", "replaced by ", "undone in "],
            "d6": ["open", "closed in "],
        },
        "substituida": "replaced by ",
        "tool": "Tool: ",
        "hidden": "[hidden]",
        "d7_header": [
            "Conversation",
            "Tool",
            "Project folder",
            "Subject",
            "Last covered message",
            "Run date",
            "Writer",
        ],
        "d7_sections": [
            "Goal",
            "Topics and current state",
            "Next step",
            "Decisions and authorizations in force",
            "Constraints in force",
            "Findings and discarded approaches",
            "Pending items and commitments",
            "Gaps",
            "How to resume",
        ],
        "reading_order": "## Reading order",
        "conversations_section": "## Conversations",
        "d1_columns": ["Conversation", "Tool", "Start", "Last message", "Last run", "Result", "Subject"],
        "metadata": [
            "Conversation",
            "Tool",
            "Project folder",
            "Time zone",
            "Source",
            "Status",
            "Run range",
            "Recommendation",
            "Depends on",
            "Subject",
            "Last covered message",
            "Run date",
            "Writer",
        ],
    },
}
NOT_APPLICABLE = "not applicable"
RE_MESSAGE = re.compile(r"^## (M(\d+)-([A-Za-z0-9-]+)) · (\d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{2}:\d{2}) · (.+)$")
# Ranges use "to" in English documents and "a" in Portuguese ones; English documents of 3.4.0 and older used "a", and
# their content stays, so both words are accepted. The same goes for the keyword of the records comment.
WORD = r"(?:a|to)"
RE_BLOCK = re.compile(rf"^## M(\d+)-([A-Za-z0-9-]+) {WORD} M(\d+)-([A-Za-z0-9-]+)$")
RE_FINAL_SOURCE = re.compile(
    rf"\((M\d+-[A-Za-z0-9-]+(?: {WORD} M\d+-[A-Za-z0-9-]+)?(?:, M\d+-[A-Za-z0-9-]+(?: {WORD} M\d+-[A-Za-z0-9-]+)?)*)\)$"
)
RE_MESSAGE_ID = re.compile(r"\bM(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)\b")
RE_ID_ITEM = re.compile(r"\b((?:D|F|PD)\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)\b")
RE_ITEM = re.compile(r"^### ((?:D|F|PD)(\d+)-([A-Za-z0-9-]+))$")
RE_RECORDS = re.compile(r"^<!-- (?:registros|records): (\S+) (\S+) -->$")
MESSAGE_ID = r"M\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
ID_ITEM = r"(?:D|F|PD)\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
RE_MESSAGE_SOURCE = re.compile(rf"{MESSAGE_ID}(?: {WORD} {MESSAGE_ID})?")
RE_ITEM_SOURCE = re.compile(ID_ITEM)


RE_SPAN = re.compile(rf"M(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*) {WORD} M(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)")


def valid_span(text):
    """Range `M<a>-<code> to M<b>-<code>` (or with "a"), with the same code at both ends and a <= b (R35, R40)."""
    m = RE_SPAN.fullmatch(text)
    return bool(m) and m.group(2) == m.group(4) and int(m.group(1)) <= int(m.group(3))


def valid_source(text, own_one=None):
    """R35: the source is a comma-separated list of messages, `M<a> to M<b>` ranges in order and with the same code, and
    items, with at least 1 message and without the item itself."""
    parts = [p.strip() for p in text.split(",")]
    for part in parts:
        if " a " in part or " to " in part:
            if not valid_span(part):
                return False
        elif not (RE_MESSAGE_SOURCE.fullmatch(part) or RE_ITEM_SOURCE.fullmatch(part)):
            return False
    return any(RE_MESSAGE_SOURCE.fullmatch(p) for p in parts) and (own_one is None or own_one not in parts)


def valid_status(allowed, status):
    """The initial status, or the prefix followed by what it requires: an item after "replaced by", a message after
    "revoked in" and "undone in", and a message with an optional short reason in parentheses after "closed in"."""
    initial, *prefixes = allowed
    if status == initial:
        return True
    for i, prefix in enumerate(prefixes):
        if status.startswith(prefix):
            rest = status[len(prefix) :]
            if len(prefixes) == 2 and i == 0:
                return bool(re.fullmatch(ID_ITEM, rest))
            if len(prefixes) == 1:
                return bool(re.fullmatch(rf"{MESSAGE_ID}(?: \([^()]+\))?", rest))
            return bool(re.fullmatch(MESSAGE_ID, rest))
    return False


def reads(path):
    return Path(path).read_text(encoding="utf-8")


class Verification:
    def __init__(self, folder, language, script, conversation=None):
        self.folder = Path(folder)
        self.t = TEXTS[language]
        self.language = language
        self.script = json.loads(reads(script)) if script else None
        self.conversation = conversation
        self.results = {}
        self.failures = {}
        self.warnings = {}
        self.without_object = set()

    def failure(self, f, message):
        self.failures.setdefault(f, []).append(message)

    def warning(self, f, message):
        self.warnings.setdefault(f, []).append(message)

    # --- helpers ------------------------------------------------------------------------------------------------------
    def conversation_folders(self):
        base = self.folder / self.t["conversations"]
        return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []

    def copies_only(self):
        """Folder where no conversation went through the writer: each one has only the document 2 copy made before any
        writer run (R58 and R59), or was migrated from the old format. There, F3 and F5 have nothing to check."""
        folders = self.conversation_folders()
        return bool(folders) and all(
            self.migrated(p)
            or ((p / self.t["d2"]).exists() and not (p / self.t["d3"]).exists() and not (p / self.t["d7"]).exists())
            for p in folders
        )

    def migrated(self, folder):
        """Conversation that version 2.x migrated from the old format: it only has document 7, without document 2."""
        d7 = folder / self.t["d7"]
        return d7.exists() and f"- {self.t['last_covered']}: {self.t['no_full']}" in reads(d7)

    def messages(self, folder):
        """List of (n, code, author, body, records, header) from the document 2 of a conversation folder."""
        d2 = folder / self.t["d2"]
        if not d2.exists():
            return []
        # Matches the whole line whether or not the comment is there, so F2 can detect a missing comment.
        lines = reads(d2).split("\n")
        start_indexes = [i for i, line in enumerate(lines) if RE_MESSAGE.fullmatch(line)]
        first_one = next((i for i, line in enumerate(lines) if line.startswith("## ")), None)
        if first_one is not None and first_one not in start_indexes:
            start_indexes.insert(0, first_one)
        output = []
        for k, i in enumerate(start_indexes):
            end = start_indexes[k + 1] if k + 1 < len(start_indexes) else len(lines)
            m = RE_MESSAGE.match(lines[i])
            records = lines[i + 1] if i + 1 < len(lines) else ""
            body = "\n".join(lines[i + 2 : end]).strip("\n")
            output.append(
                (
                    int(m.group(2)) if m else None,
                    m.group(3) if m else None,
                    m.group(5) if m else lines[i],
                    body,
                    records,
                    lines[i],
                )
            )
        return output

    def message_ids(self):
        ids = set()
        for folder in self.conversation_folders():
            for n, code, *_ in self.messages(folder):
                if n is not None:
                    ids.add(f"M{n}-{code}")
        return ids

    def items(self, name):
        path = self.folder / self.t[name]
        if not path.exists():
            return []
        output, current = [], None
        for line in reads(path).split("\n"):
            m = RE_ITEM.match(line)
            if m:
                current = {"id": m.group(1), "text": "", "fields": {}}
                output.append(current)
            elif current is not None and line.startswith("- ") and ":" in line:
                key, _, value = line[2:].partition(":")
                current["fields"][key.strip()] = value.strip()
            elif current is not None and line.strip() and not current["text"] and not line.startswith("-"):
                current["text"] = line.strip()
        return output

    def item_ids(self):
        return {i["id"] for name in ("d4", "d5", "d6") for i in self.items(name)}

    # --- checks -------------------------------------------------------------------------------------------------------
    def f1(self):
        for name in ("d1", "d4", "d5", "d6"):
            if not (self.folder / self.t[name]).exists():
                self.failure("F1", f"missing {self.t[name]}")
        if not (self.folder / self.t["conversations"]).is_dir():
            self.failure("F1", f"missing folder {self.t['conversations']}/")
            return
        if not self.conversation_folders():
            self.failure("F1", "no conversation folder")
        for folder in self.conversation_folders():
            if self.migrated(folder):
                continue
            if not (folder / self.t["d2"]).exists():
                self.failure("F1", f"missing {folder.name}/{self.t['d2']}")
            # Documents 3 and 7 come together, on the 1st run with a new segment (R02).
            has3, has7 = (folder / self.t["d3"]).exists(), (folder / self.t["d7"]).exists()
            if has3 != has7:
                missing_item = self.t["d7"] if has3 else self.t["d3"]
                self.failure("F1", f"missing {folder.name}/{missing_item}")

    def f2(self):
        obj = False
        for folder in self.conversation_folders():
            if self.migrated(folder) or not (folder / self.t["d2"]).exists():
                continue
            obj = True
            first = reads(folder / self.t["d2"]).split("\n", 1)[0]
            if not first.startswith(self.t["title_d2"]):
                self.failure("F2", f"{folder.name}: document 2 title out of format: {first}")
            seen = set()
            expected = 1
            msgs = self.messages(folder)
            if not msgs:
                self.failure("F2", f"{folder.name}: document 2 without messages")
            for n, code, author, body, records, header in msgs:
                if n is None:
                    self.failure("F2", f"{folder.name}: header out of format: {header}")
                    continue
                if n != expected:
                    self.failure("F2", f"{folder.name}: esperado M{expected}, veio M{n}")
                expected = n + 1
                if author not in self.t["authors"]:
                    self.failure("F2", f"{folder.name}: autor desconhecido em M{n}: {author}")
                m = RE_RECORDS.match(records)
                if not m:
                    self.failure("F2", f"{folder.name}: M{n} without the records comment")
                    continue
                for r in set(m.groups()):
                    if r in seen:
                        self.failure("F2", f"{folder.name}: record {r} shows up in 2 messages")
                    seen.add(r)
        if not obj:
            self.failure("F2", "no conversation with document 2")

    def f3(self):
        obj = False
        for folder in self.conversation_folders():
            d3 = folder / self.t["d3"]
            if not d3.exists():
                continue
            obj = True
            expected = 1
            parts = reads(d3).split("\n## ")[1:]
            if not parts:
                self.failure("F3", f"{folder.name}: document 3 without blocks")
            for part in parts:
                lines = ("## " + part).split("\n")
                m = RE_BLOCK.match(lines[0])
                if not m:
                    self.failure("F3", f"{folder.name}: bloco fora do formato: {lines[0]}")
                    continue
                a, b = int(m.group(1)), int(m.group(3))
                if a != expected or b < a:
                    self.failure("F3", f"{folder.name}: block {lines[0]} does not follow M{expected}")
                expected = b + 1
                paragraphs = [p.strip() for p in "\n".join(lines[1:]).split("\n\n") if p.strip()]
                if not paragraphs or not paragraphs[0].startswith(self.t["subject"]):
                    self.failure("F3", f"{folder.name}: block {lines[0]} without the subject line")
                if len(paragraphs) < 2:
                    self.failure("F3", f"{folder.name}: block {lines[0]} without a paragraph after the subject")
                for p in paragraphs[1:]:
                    if not RE_FINAL_SOURCE.search(p.replace("\n", " ")):
                        self.failure("F3", f"{folder.name}: paragraph without a source in block {lines[0]}: {p[:60]}")
        if not obj:
            if self.copies_only() and not self.script:
                self.without_object.add("F3")
            else:
                self.failure("F3", "no document 3")

    def f4(self):
        ids = set()
        for name in ("d4", "d5", "d6"):
            if not (self.folder / self.t[name]).exists():
                self.failure("F4", f"missing {self.t[name]}")
                continue
            for item in self.items(name):
                if item["id"] in ids:
                    self.failure("F4", f"repeated identifier: {item['id']}")
                ids.add(item["id"])
                if not item["text"]:
                    self.failure("F4", f"{item['id']} without text")
                for field in (self.t["source"], self.t["status"], self.t["range"]):
                    if not item["fields"].get(field):
                        self.failure("F4", f"{item['id']} without the {field} field")
                status = item["fields"].get(self.t["status"], "")
                if not valid_status(self.t["statuses"][name], status):
                    self.failure("F4", f"{item['id']} with a status that is not allowed: {status}")
                source = item["fields"].get(self.t["source"], "")
                if source and not valid_source(source, item["id"]):
                    self.failure(
                        "F4",
                        f"{item['id']} with a source out of format, without a message or with the item itself: "
                        f"{source}",
                    )
                message_range = item["fields"].get(self.t["range"], "")
                if message_range and not valid_span(message_range):
                    self.failure(
                        "F4",
                        f"{item['id']} with a range outside the M<a> to M<b> form of the same code: {message_range}",
                    )
        for name in ("d4", "d5", "d6"):
            for item in self.items(name):
                status = item["fields"].get(self.t["status"], "")
                if status.startswith(self.t["substituida"]):
                    target = status[len(self.t["substituida"]) :].strip()
                    if target not in ids or target == item["id"]:
                        self.failure("F4", f"{item['id']} replaced by a missing item or by itself: {target}")

    def f5(self):
        obj = False
        for folder in self.conversation_folders():
            d7 = folder / self.t["d7"]
            if not d7.exists() or self.migrated(folder):
                continue
            obj = True
            lines = reads(d7).split("\n")
            if not lines[0].startswith(self.t["title_d7"]):
                self.failure("F5", f"{folder.name}: document 7 title out of format: {lines[0]}")
            for label in self.t["d7_header"]:
                if not any(l.startswith(f"- {label}: ") and l[len(label) + 4 :].strip() for l in lines):
                    self.failure("F5", f"{folder.name}: document 7 without the {label} line")
            sections = [l[3:].strip() for l in lines if l.startswith("## ")]
            required_ones = [title for title in sections if title in self.t["d7_sections"]]
            if required_ones != self.t["d7_sections"]:
                self.failure("F5", f"{folder.name}: document 7 sections: {sections}")
        if not obj:
            if self.copies_only() and not self.script:
                self.without_object.add("F5")
            else:
                self.failure("F5", "no document 7")

    def f6(self):
        d1 = self.folder / self.t["d1"]
        if not d1.exists():
            self.failure("F6", "missing document 1")
            return
        text = reads(d1)
        if self.t["reading_order"] not in text.split("\n"):
            self.failure("F6", "document 1 without the reading order")
        headers = [[c.strip() for c in l.strip().strip("|").split("|")] for l in text.split("\n") if l.startswith("|")]
        if not headers or headers[0] != self.t["d1_columns"]:
            self.failure("F6", f"document 1 columns out of format: {headers[0] if headers else 'no table'}")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://")):
                continue
            if not (self.folder / target).exists():
                self.failure("F6", f"link quebrado: {target}")
        for folder in self.conversation_folders():
            if f"({self.t['conversations']}/{folder.name}/)" not in text:
                self.failure("F6", f"conversation missing from the index: {folder.name}")

    def f7(self):
        obj = False
        total_phrases, long_ones = 0, 0
        for path in self.documents_3_to_7():
            obj = True
            for paragraph in self.countable_paragraphs(reads(path)):
                phrases = [f for f in re.split(r"(?<=[.!?])\s+", paragraph) if f.strip()]
                if len(phrases) > 6:
                    self.failure("F7", f"{path.name}: paragraph with {len(phrases)} sentences")
                for f in phrases:
                    words = len(f.split())
                    total_phrases += 1
                    if words > 25:
                        long_ones += 1
                    if words > 40:
                        self.failure("F7", f"{path.name}: sentence with {words} words")
        if total_phrases and long_ones / total_phrases > 0.10:
            self.failure("F7", f"{long_ones} of {total_phrases} sentences are over 25 words in documents 3 to 7")
        if not obj:
            self.failure("F7", "no document 3 to 7")

    def documents_3_to_7(self):
        output = [self.folder / self.t[n] for n in ("d4", "d5", "d6") if (self.folder / self.t[n]).exists()]
        for folder in self.conversation_folders():
            output += [folder / self.t[n] for n in ("d3", "d7") if (folder / self.t[n]).exists()]
        return output

    def countable_paragraphs(self, text):
        metadata = re.compile(r"^- (?:" + "|".join(re.escape(r) for r in self.t["metadata"]) + r"): ")
        inside_code = False
        paragraphs, current = [], []
        for line in text.split("\n"):
            if line.startswith("```"):
                inside_code = not inside_code
                continue
            if (
                inside_code
                or line.startswith("#")
                or line.startswith(self.t["subject"])
                or metadata.match(line)
                or line.startswith("|")
                or line.startswith("<!--")
            ):
                continue
            if not line.strip():
                if current:
                    paragraphs.append(" ".join(current))
                    current = []
                continue
            clean = RE_MESSAGE_ID.sub("", RE_ID_ITEM.sub("", line))
            clean = re.sub(r"\((?:\s*a\s*|,\s*)*\)", "", clean)
            current.append(clean.strip())
        if current:
            paragraphs.append(" ".join(current))
        return paragraphs

    def f8(self):
        messages = self.message_ids()
        items = self.item_ids()
        obj = False
        for path in self.documents_3_to_7():
            obj = True
            text = reads(path)
            for n, code in set(RE_MESSAGE_ID.findall(text)):
                if f"M{n}-{code}" not in messages:
                    self.failure("F8", f"{path.name}: missing message M{n}-{code}")
            for item in set(RE_ID_ITEM.findall(text)):
                if item not in items:
                    self.failure("F8", f"{path.name}: missing item {item}")
        if not obj:
            self.failure("F8", "no document 3 to 7")

    def f9(self):
        r = self.script
        fixed_ones = r["fixed_texts"][self.language]
        # In document 2, the password of message 2 shows up redacted; the scenario keeps the text as written.
        texts = [t.replace("[oculto]", fixed_ones["hidden"]) for t in r["messages_in_document_2"]]
        folders = self.conversation_folders()
        if self.conversation:
            folders = [p for p in folders if p.name.endswith("-" + self.conversation)]
            if not folders:
                self.failure("F9", f"conversation {self.conversation} not found")
                return
        located = {}
        for folder in folders:
            for i, text in enumerate(texts, 1):
                for pos, (n, code, author, body, *_r) in enumerate(self.messages(folder)):
                    if n is not None and author == self.t["user"] and text in body:
                        located.setdefault(i, (folder, f"M{n}-{code}", pos))
                        break
        missing_items = [i for i in range(1, len(texts) + 1) if i not in located]
        if missing_items:
            self.failure("F9", f"scenario messages not found in document 2: {missing_items}")
            return
        folder = located[1][0]
        if any(located[i][0] != folder for i in located):
            self.failure("F9", "the scenario messages are in different conversations")
            return
        msgs = self.messages(folder)
        d2 = reads(folder / self.t["d2"])
        # R53: the scenario conversation went through the writer, and the global checks do not count for another
        # conversation.
        for name in ("d3", "d7"):
            if not (folder / self.t[name]).exists():
                self.failure("F9", f"the scenario conversation does not have {self.t[name]}")
        a = r["assertions"]["document_2"]
        for s in a["contains"]:
            if s not in d2:
                self.failure("F9", f"document 2 without {s!r}")
        if a.get("contains_hidden") and fixed_ones["hidden"] not in d2:
            self.failure("F9", f"document 2 without {fixed_ones['hidden']}")
        for s in a["not_contains"]:
            if s in d2:
                self.failure("F9", f"document 2 contains {s!r}")
        target = a["tool_line_contains"]
        if not [l for l in d2.split("\n") if l.startswith(fixed_ones["tool"]) and target in l]:
            self.failure(
                "F9", f"document 2 has no line that starts with {fixed_ones['tool']!r} and contains {target!r}"
            )
        # Image: when document 2 has the fixed text, it is in the scenario message that carried the image.
        n_image = r["image_in_message"]
        image_body = msgs[located[n_image][2]][3]
        with_image = [m for m in msgs if fixed_ones["image"] in m[3]]
        if fixed_ones["image"] in image_body:
            pass
        elif with_image:
            self.failure("F9", f"the text {fixed_ones['image']} shows up outside scenario message {n_image}")
        else:
            self.warning("F9", f"no {fixed_ones['image']} in document 2: the image was not attached")
        for name, key in (("d4", "document_4"), ("d6", "document_6"), ("d5", "document_5")):
            rule = r["assertions"][key]
            source_list = {located[rule["source_in_message"]][1]}
            extra = rule.get("or_in_ai_message_with_tool")
            if extra:
                pos = located[rule["source_in_message"]][2]
                for n, code, author, body, *_r in msgs[pos + 1 :]:
                    if author == self.t["user"]:
                        break
                    if author in self.t["ais"] and any(
                        l.startswith(fixed_ones["tool"]) and extra in l for l in body.split("\n")
                    ):
                        source_list.add(f"M{n}-{code}")
            kind = re.compile(r"^" + rule["kind"] + r"\d+-")
            candidates = [
                i
                for i in self.items(name)
                if kind.match(i["id"])
                and any(
                    re.search(r"(?<![\w-])" + re.escape(o) + r"(?![\w-])", i["fields"].get(self.t["source"], ""))
                    for o in source_list
                )
            ]
            if not candidates:
                self.failure("F9", f"{self.t[name]} without a {rule['kind']} item sourced from {sorted(source_list)}")
            elif rule.get("text_contains") and not any(self.expected_meaning(i["text"], rule) for i in candidates):
                # R41: the item must record the decision of the message, not the opposite decision.
                self.failure(
                    "F9", f"{self.t[name]} without a {rule['kind']} item with the scenario decision, not inverted"
                )

    def expected_meaning(self, text, rule):
        """The text records the scenario decision: 1 of the expected words is in a clause without an inversion. The text
        is read by sentences, split at periods, and each sentence by clauses, split at commas and at the scenario's
        conjunctions. What comes in parentheses or after a colon stays in its clause, as in "azul (rejeitado)" and
        "azul: descartado". A clause is inverted when it has 1 of the scenario's inversions, which negate the verb of
        the decision ("não será usada", "não será azul") or the color itself ("sem azul", "em vez de azul", "não
        azul"). A clause without a verb inherits the inversion of the previous clause in the same sentence, as in
        "não usar vermelho e azul", and the inheritance ends at the end of the sentence, as in "Não usar vermelho.
        Azul.". The negation of another clause does not count, as in "usar azul e não usar vermelho" and "não mudar a
        decisão de usar azul"."""
        text = " ".join(text.lower().split())
        expected_items = rule["text_contains"][self.language]
        inversions = [re.compile(x) for x in rule.get("inversions", {}).get(self.language, [])]
        verb = re.compile(rule.get("verbs", {}).get(self.language) or r"(?!)")
        separator = rule.get("clauses", {}).get(self.language) or ","
        for phrase in re.split(r"[.!?;]", text):
            previous = False
            for clause in re.split(separator, phrase):
                inverted = any(x.search(clause) for x in inversions) or (previous and not verb.search(clause))
                if not inverted and any(re.search(r"\b%s\b" % re.escape(p), clause) for p in expected_items):
                    return True
                previous = inverted if clause.strip() else previous
        return False

    def f10(self):
        allowed_ones = {self.t[n] for n in ("d1", "d4", "d5", "d6")}
        for p in self.folder.iterdir():
            old_one = p.is_file() and (p.name == "index.md" or (p.name.startswith("handoff-") and p.suffix == ".md"))
            if p.name == self.t["conversations"] and p.is_dir():
                continue
            if not ((p.is_file() and p.name in allowed_ones) or old_one):
                self.failure("F10", f"unexpected file at the root: {p.name}")
        in_conversations = {self.t[n] for n in ("d2", "d3", "d7")}
        for folder in self.conversation_folders():
            for p in folder.iterdir():
                if not (p.is_file() and p.name in in_conversations):
                    self.failure("F10", f"unexpected file in {folder.name}: {p.name}")
        base = self.folder / self.t["conversations"]
        if base.is_dir():
            for p in base.iterdir():
                if not p.is_dir():
                    self.failure("F10", f"unexpected file in {self.t['conversations']}/: {p.name}")

    # --- running ------------------------------------------------------------------------------------------------------
    def invoke(self):
        checks = [
            ("F1", self.f1),
            ("F2", self.f2),
            ("F3", self.f3),
            ("F4", self.f4),
            ("F5", self.f5),
            ("F6", self.f6),
            ("F7", self.f7),
            ("F8", self.f8),
            ("F9", self.f9),
            ("F10", self.f10),
        ]
        for name, handler in checks:
            if name == "F9" and not self.script:
                self.results[name] = NOT_APPLICABLE
                continue
            try:
                handler()
            except Exception as error:  # noqa: BLE001
                self.failure(name, f"check error: {error!r}")
            if name in self.without_object and name not in self.failures:
                self.results[name] = NOT_APPLICABLE
                continue
            self.results[name] = "failed" if name in self.failures else "passed"
        runs = [n for n, r in self.results.items() if r != NOT_APPLICABLE]
        approved = [n for n in runs if self.results[n] == "passed"]
        failed_ones = [n for n in runs if self.results[n] == "failed"]
        for name, _ in checks:
            print(f"{name}: {self.results[name]}")
            for message in self.failures.get(name, []):
                print(f"  - {message}")
            for message in self.warnings.get(name, []):
                print(f"  - warning: {message}")
        print(f"checks run: {len(runs)}, passed: {len(approved)}, failed: {len(failed_ones)}")
        return 0 if not failed_ones else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--language", choices=["pt-br", "en"], required=True)
    parser.add_argument("--scenario")
    parser.add_argument("--conversation")
    args = parser.parse_args()
    if not Path(args.folder).is_dir():
        print(f"folder not found: {args.folder}")
        return 2
    return Verification(args.folder, args.language, args.scenario, args.conversation).invoke()


if __name__ == "__main__":
    sys.exit(main())
