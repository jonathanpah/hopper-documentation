# Records docs/demo.gif, the demo at the top of the README, with VHS (https://github.com/charmbracelet/vhs).
# From the repository root, on a machine with Claude Code signed in:
#
#   vhs docs/demo.tape
#
# It builds a throwaway project in /tmp/reports-app, keeps the plugin's data in /tmp/reports-app-state with English
# documents, and loads the plugin from this checkout only. Two real Claude Code sessions run in the project. Only the
# waits for the model are cut; every answer and document on screen is real output.

Output docs/demo.gif

Require claude
Require git
Require python3

Set Shell "bash"
Set FontSize 15
Set Width 1200
Set Height 700
Set Padding 18
Set Framerate 20
Set TypingSpeed 35ms
Set Theme "Catppuccin Mocha"
Set WindowBar Colorful
Set CursorBlink false

# Setup, not recorded. `claude` loads only this checkout's plugin (no user plugins or hooks), hides the account,
# answers in English and may edit files and run python3 in the throwaway project without asking.
Hide
Type `export REPO="$PWD" HOPPER_DOCUMENTATION_DATA=/tmp/reports-app-state CLAUDE_CODE_HIDE_ACCOUNT_INFO=1 IS_DEMO=1; unset CLAUDECODE` Enter
Type `rm -rf /tmp/reports-app /tmp/reports-app-state && mkdir -p /tmp/reports-app/.claude /tmp/reports-app-state && cd /tmp/reports-app && git init -q` Enter
Type `echo '{"language": "en"}' > /tmp/reports-app-state/config.json` Enter
Type `echo '{"permissions": {"allow": ["Edit", "Write", "Bash(python3:*)"]}}' > .claude/settings.json` Enter
Type `printf '%s\n' '"""Monthly reports shown on the dashboard."""' '' 'REPORTS = [' '    {"month": "2026-10", "visitors": 120430, "revenue": 98211.40},' '    {"month": "2026-11", "visitors": 131877, "revenue": 104562.15},' ']' '' '' 'def reports_table():' '    return [(r["month"], r["visitors"], r["revenue"]) for r in REPORTS]' > reports.py` Enter
Type `git add . && git -c user.name=demo -c user.email=demo@example.com commit -qm "Reports page"` Enter
Type `claude() { command claude --plugin-dir "$REPO/hopper-documentation" --setting-sources project,local --append-system-prompt "Reply in English." "$@"; }` Enter
Type `PS1='\[\e[1;36m\]reports-app\[\e[0m\] $ '; clear` Enter
Sleep 1s
Show

# Session 1: some work, then the handoff.
Type "claude" Sleep 400ms Enter
Sleep 5s
Type "Add a CSV export of the reports table" Sleep 400ms Enter
Hide
Sleep 90s
Show
Sleep 3s
Type "Document this conversation" Sleep 400ms Enter
Sleep 20s
Type "/exit" Sleep 400ms Enter
Sleep 2s

# The documentation run takes a minute or two after the turn ends. Not recorded.
Hide
Type `until ls docs-by-hopper-documentation/conversations/*/7-handoff.md >/dev/null 2>&1; do sleep 2; done; sleep 3; clear` Enter
Wait@900s /reports-app \$ ?$/
Show

Type "find docs-by-hopper-documentation -name '*.md' | sort" Sleep 400ms Enter
Sleep 3s
Type "sed -n '/^## Next step/,/^## Decisions/p' docs-by-hopper-documentation/conversations/*/7-handoff.md" Sleep 400ms Enter
Sleep 7s

# Session 2: a new session picks up the work.
Type "clear; claude" Sleep 400ms Enter
Sleep 5s
Type "Where did we stop?" Sleep 400ms Enter
Hide
Sleep 45s
Show
Sleep 9s
