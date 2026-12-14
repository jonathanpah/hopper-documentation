"""Acceptance tests for the repository inventory and for real data in tracked files (R54 and R55).

R54 compares the tracked files with the inventory below. R55 scans every tracked file, including the SQLite databases of the cases, for forbidden patterns: an email outside
`example.com` and `example.org`, an IPv4 address other than `127.0.0.1` and `0.0.0.0`, a `/Users/<name>` or
`/home/<name>` path with a name other than `user`, and any value that the R23 redaction would replace, using the copy
of the redaction in `reference_redaction.py`. Failure messages carry the file, the line and the kind of pattern,
never the value, so real data never reaches the CI log.

The test itself is left out of the scan: this file and `reference_redaction.py`, which only R55 uses. The redaction
cases are left out, and the synthetic value `Pl4nt@d4#2026` is accepted in `dev/acceptance/cases/**` and
`dev/acceptance/scenario.json`. In `dev/SPEC.md`, the scan covers only emails, IP addresses and paths.

R55 also scans the whole text of each file, not only line by line, for the secret formats the program learned to
redact after 2.1.0 (GitLab, Slack, Stripe, Hugging Face and npm keys, Slack webhooks, an address with a password and
no user, and a multi-line private key), with patterns written here, without importing the program. R54 also requires
every inventory file that does not end in `**`.

To check the scan itself: copy the repository to a temporary folder, add 1 tracked file with each forbidden pattern
and run this test on the copy; R55 fails with all 4 kinds."""

import fnmatch
import ipaddress
import re
import sqlite3
import subprocess
import unittest
from pathlib import Path

import reference_redaction
from support import ROOT

PACKAGE = "hopper-documentation"
ROOT_INVENTORY = """
.agents/plugins/marketplace.json
.github/CODE_OF_CONDUCT.md
.github/CONTRIBUTING.md
.github/ISSUE_TEMPLATE/bug-report.yml
.github/ISSUE_TEMPLATE/change-proposal.yml
.github/SECURITY.md
.github/dependabot.yml
.github/pull_request_template.md
.github/workflows/ci.yml
.gitignore
AGENTS.md
CHANGELOG.md
LICENSE
README.md
dev/HISTORY.md
dev/SPEC.md
dev/acceptance/MANIFEST.sha256
dev/acceptance/checker.py
dev/acceptance/environment.json
dev/acceptance/evals.py
dev/acceptance/scenario.json
dev/acceptance/volume.py
dev/acceptance/cases/**
dev/acceptance/evals/**
dev/acceptance/tests/**
dev/tests/**
docs/README.pt-br.md
docs/demo.gif
docs/demo.tape
docs/index.md
ruff.toml
""".split()
PACKAGE_INVENTORY = """
.agents/plugins/marketplace.json
.codexignore
.antigravity-plugin/plugin.json
.claude-plugin/marketplace.json
.claude-plugin/plugin.json
.codex-plugin/plugin.json
.cursor-plugin/plugin.json
hooks.json
hooks/claude-code.json
hooks/codex.json
hooks/grok-build-editor.json
install.sh
LICENSE
README.md
SECURITY.md
assets/icon.png
assets/screenshot.png
skills/hopper-documentation/LICENSE
skills/hopper-documentation/SKILL.md
skills/hopper-documentation/agents/openai.yaml
skills/hopper-documentation/templates.md
skills/hopper-documentation/templates.pt-br.md
skills/hopper-documentation/writing-rules.md
skills/hopper-documentation/writing-rules.pt-br.md
skills/hopper-documentation/scripts/hopper_documentation.py
skills/hopper-documentation/scripts/claude_code.py
skills/hopper-documentation/scripts/codex.py
skills/hopper-documentation/scripts/grok_build.py
skills/hopper-documentation/scripts/antigravity.py
""".split()
INVENTORY = ROOT_INVENTORY + [PACKAGE + "/" + p for p in PACKAGE_INVENTORY]

DATA_SCAN_FILES = ("dev/acceptance/tests/test_repository.py", "dev/acceptance/tests/reference_redaction.py")
SYNTHETIC_VALUE = "Pl4nt@d4#2026"
EXAMPLE_DOMAINS = ("example.com", "example.org")
ALLOWED_IPS = ("127.0.0.1", "0.0.0.0")
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![A-Za-z0-9-])")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
USER_PATH = re.compile(r"(?<![A-Za-z0-9_.-])/(?:Users|home)/([A-Za-z0-9._-]+)")
# Secret formats searched for in the whole text, with the same minimum lengths the R23 redaction uses: 8 characters
# after the prefix, 30 for Hugging Face and 36 for npm, any body after the start of a private key and 1 password
# character in an address. The prefix also counts right after a line break written as `\n`, `\r` or `\t`, as in JSON
# text.
WHOLE_TEXT_SECRETS = [
    re.compile(
        r"(?i)(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))(?:glpat|rk_live|rk_test|xapp|xox[baprs]|ghp|github_pat|sk)[-_][A-Za-z0-9_-]{8,}"
    ),
    re.compile(r"(?i)(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))(?:hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36,})"),
    re.compile(r"(?i)hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9_-]+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----\s*[A-Za-z0-9+/=]"),
    re.compile(r"(?i)(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*://[^\s:/@]*:[^\s@/]+@"),
]


def tracked_files(root=ROOT):
    output = subprocess.run(["git", "ls-files", "-z"], cwd=str(root), capture_output=True, check=True).stdout
    return [c for c in output.decode("utf-8").split("\0") if c]


def in_inventory(path):
    for p in INVENTORY:
        if p.endswith("/**"):
            if path.startswith(p[:-2]):
                return True
        elif fnmatch.fnmatchcase(path, p):
            return True
    return False


def example_domain(domain):
    domain = domain.lower()
    return any(domain == d or domain.endswith("." + d) for d in EXAMPLE_DOMAINS)


def forbidden_ip(text):
    try:
        ipaddress.IPv4Address(text)
    except ValueError:
        return False
    return text not in ALLOWED_IPS


def pattern_findings(text):
    """(line, kind) of each forbidden email, IP address and path."""
    matches = []
    for number, line in enumerate(text.splitlines(), 1):
        if any(not example_domain(m.group(1)) for m in EMAIL.finditer(line)):
            matches.append((number, "e-mail"))
        if any(forbidden_ip(m.group(0)) for m in IPV4.finditer(line)):
            matches.append((number, "IP address"))
        if any(m.group(1) != "user" for m in USER_PATH.finditer(line)):
            matches.append((number, "path with a user name"))
    return matches


def redaction_findings(text):
    """(line, kind) of each line the R23 redaction would replace. The English placeholder counts like the Portuguese
    one, because both mark a value that is already redacted. The newer formats are searched for in the whole text,
    because a secret can span several lines."""
    matches = []
    for number, line in enumerate(text.replace("[hidden]", "[oculto]").splitlines(), 1):
        if reference_redaction.redact(line) != reference_redaction.printable(line):
            matches.append((number, "value the redaction would replace"))
    for default in WHOLE_TEXT_SECRETS:
        for m in default.finditer(text):
            matches.append((text.count("\n", 0, m.start()) + 1, "value the redaction would replace"))
    return matches


def database_texts(path):
    """Text values of all tables in a SQLite database."""
    texts = []
    database = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        tables = [t for (t,) in database.execute("select name from sqlite_master where type = 'table'")]
        for table in tables:
            for line in database.execute('select * from "%s"' % table.replace('"', '""')):
                for value in line:
                    if isinstance(value, bytes):
                        value = value.decode("utf-8", "replace")
                    if isinstance(value, str):
                        texts.append(value)
    finally:
        database.close()
    return texts


def file_findings(root, path):
    """R55 findings in 1 tracked file, with the exceptions already applied."""
    if path in DATA_SCAN_FILES or path.startswith("dev/acceptance/cases/redaction/"):
        return []
    data = (Path(root) / path).read_bytes()
    synthetic_accepted = path.startswith("dev/acceptance/cases/") or path == "dev/acceptance/scenario.json"
    patterns_only = path == "dev/SPEC.md"
    texts = []
    if data.startswith(b"SQLite format 3\x00"):
        # The table values and the raw file bytes, which also keep deleted records.
        texts = [(None, t) for t in database_texts(Path(root) / path)]
        texts.append(("bytes", data.decode("utf-8", "replace")))
    else:
        try:
            texts = [(None, data.decode("utf-8"))]
        except UnicodeDecodeError:
            texts = [("bytes", data.decode("latin-1"))]
    matches = []
    for source, text in texts:
        if synthetic_accepted:
            text = text.replace(SYNTHETIC_VALUE, "[oculto]")
        found = pattern_findings(text)
        if not patterns_only and source is None:
            found += redaction_findings(text)
        if source == "bytes" or (source is None and len(texts) > 1):
            found = [(None, kind) for _, kind in found]
        matches += found
    return sorted({(path, line or 0, kind) for line, kind in matches})


class Repository(unittest.TestCase):
    maxDiff = None

    def test_R54_main_inventory(self):
        """The tracked files are exactly the ones in the inventory."""
        tracked = tracked_files()
        unexpected = [c for c in tracked if not in_inventory(c)]
        self.assertEqual(unexpected, [], "R54: files outside the inventory")
        # The inventory is also complete: every file without `**` exists, and the test folders have tests.
        missing_items = [p for p in INVENTORY if not p.endswith("/**") and p not in tracked]
        self.assertEqual(missing_items, [], "R54: inventory files missing")
        for folder in ("dev/tests/test_", "dev/acceptance/tests/test_"):
            self.assertTrue(
                any(c.startswith(folder) and c.endswith(".py") for c in tracked),
                "R54: no tests in " + folder.rsplit("/", 1)[0],
            )

    def test_R55_whole_text_formats_in_common_cases(self):
        """The formats searched for in the whole text find the value the R23 redaction replaces and leave text that only
        mentions the format, with the expected result written by hand for each case. The values are built at run
        time, so this file never stores a value that looks real."""
        body = "QUJD" + "REVG"
        cases = [
            ("-----BEGIN " + "PRIVATE KEY-----\nQ\n-----END PRIVATE KEY-----", True),
            ("redis://:" + "x" + "@cache.example.com", True),
            ("postgres://usuario:" + "s" + "@db.example.com/base", True),
            ("sk" + "-" + body, True),
            ("glpat" + "-" + body, True),
            ("xoxb" + "-" + body, True),
            ("hf_" + body * 4, True),
            ("npm_" + body * 5, True),
            ("https://hooks.slack.com/services/" + "T0" + body, True),
            ("the key starts with `sk-` and the token with `xoxb-`", False),
            ("redis://cache.example.com:6379/0", False),
            ("https://hooks.slack.com/services/", False),
            ("-----BEGIN " + "PRIVATE KEY----- ...", False),
            ("sk" + "-" + "abc", False),
            ("linha\\n" + "glpat" + "-" + body, True),
            ("um" + "sk" + "-" + body, False),
        ]
        for text, found_expected in cases:
            with self.subTest(text=text[:30]):
                self.assertIs(any(p.search(text) for p in WHOLE_TEXT_SECRETS), found_expected)

    def test_R55_no_real_data_in_tracked_files(self):
        """No tracked file has an email, IP address, path with a real user name or value that the R23 redaction would
        replace, apart from the exceptions above."""
        files = tracked_files()
        self.assertTrue(files, "R55: no tracked files")
        matches = []
        for path in files:
            if (ROOT / path).is_file():
                matches += file_findings(ROOT, path)
        self.assertEqual(["%s:%s: %s" % a for a in matches], [], "R55: forbidden patterns")


if __name__ == "__main__":
    unittest.main()
