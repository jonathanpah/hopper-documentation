# Records docs/demo.gif, the demo at the top of the README, with VHS 2 (https://github.com/charmbracelet/vhs), which
# needs only ffmpeg. From the repository root, on a machine with Claude Code signed in:
#
#   env -i HOME="$HOME" PATH="$PATH" LANG=en_US.UTF-8 TERM=xterm-256color SHELL=/bin/bash USER="$USER" \
#       LOGNAME="$LOGNAME" TMPDIR="$TMPDIR" vhs docs/demo.tape
#   gifsicle -O3 -b docs/demo.gif
#
# `env -i` keeps the variables of the shell that starts VHS, such as those of a Claude Code session, out of the
# recording. The tape builds a throwaway project in /tmp/reports-app, keeps the plugin's data in /tmp/reports-app-state
# with English documents, and loads the plugin from this checkout only. Two real Claude Code sessions run in the
# project. Only the waits for the model are cut, with Hide and Show; every answer and document on screen is real output.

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

# Setup, not recorded. `claude` loads only this checkout's plugin (no user settings, plugins, hooks, skills or
# instructions) and no auto memory, so the second session learns where the work stopped only from the handoff. It shows
# times in UTC, keeps the terminal title out of the frames and may edit files and run python3 in the throwaway project
# without asking.
Hide
Type@2ms `export REPO="$PWD" HOPPER_DOCUMENTATION_DATA=/tmp/reports-app-state IS_DEMO=1 CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1 CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 TZ=UTC; unset CLAUDECODE` Enter
Type@2ms `rm -rf /tmp/reports-app /tmp/reports-app-state && mkdir -p /tmp/reports-app/.claude /tmp/reports-app-state && cd /tmp/reports-app && git init -q` Enter
Type@2ms `echo '{"language": "en"}' > /tmp/reports-app-state/config.json` Enter
Type@2ms `echo '{"permissions": {"allow": ["Edit", "Write", "Bash(python3:*)"]}}' > .claude/settings.json` Enter
Type@2ms `printf '%s\n' '"""Monthly reports shown on the dashboard."""' '' 'REPORTS = [' '    {"month": "2026-10", "visitors": 120430, "revenue": 98211.40},' '    {"month": "2026-11", "visitors": 131877, "revenue": 104562.15},' ']' '' '' 'def reports_table():' '    return [(r["month"], r["visitors"], r["revenue"]) for r in REPORTS]' > reports.py` Enter
Type@2ms `git add . && git -c user.name=demo -c user.email=demo@example.com commit -qm "Reports page"` Enter
Type@2ms `claude() { command claude --plugin-dir "$REPO/hopper-documentation" --setting-sources project,local --append-system-prompt "Reply in English." "$@"; }` Enter
Type@2ms `PS1='\[\e[1;36m\]reports-app\[\e[0m\] $ '; clear` Enter
Sleep 1s
# A new folder opens with the trust question, whose default is "No, exit": Down and Enter trust it. In a folder that
# is already trusted, they only send an empty prompt.
Type "claude" Enter
Sleep 6s
Down
Sleep 300ms
Enter
Sleep 4s
Type "/exit" Sleep 300ms Enter
Sleep 2s
Type "clear" Enter
Sleep 1s
Show

# Session 1: some work, then the handoff. A turn has ended, and any notice under it has gone, when the line
# "done <time>" sits right above the prompt box.
Type "claude" Sleep 400ms Enter
Sleep 3s
Type "Add a CSV export of the reports table. The JSON export comes next, in another session." Sleep 400ms Enter
Hide
Sleep 3s
Wait+Screen@300s /done \d{1,2}:\d{2}( [AP]M)?\s*─/
Sleep 1s
Show
Sleep 4s
Type "Document this conversation" Sleep 400ms Enter
Hide
Sleep 3s
Wait+Screen@300s /done \d{1,2}:\d{2}( [AP]M)?\s*─/
Sleep 1s
Show
Sleep 4s
Type "/exit" Sleep 400ms Enter
Sleep 1s

# The documentation run takes a minute or two after the turn ends. Not recorded.
Hide
Type `until ls docs-by-hopper-documentation/conversations/*/7-handoff.md >/dev/null 2>&1; do sleep 2; done; sleep 3; clear` Enter
Wait@900s /reports-app \$ ?$/
Show

Type "find docs-by-hopper-documentation -name '*.md' | sort" Sleep 400ms Enter
Sleep 3s
Type@25ms "grep -A 2 '^## Next step' docs-by-hopper-documentation/conversations/*/7-handoff.md" Sleep 400ms Enter
Sleep 6s

# Session 2: a new session picks up the work.
Type "clear; claude" Sleep 400ms Enter
Sleep 3s
Type "Where did we stop?" Sleep 400ms Enter
Hide
Sleep 3s
Wait+Screen@300s /done \d{1,2}:\d{2}( [AP]M)?\s*─/
Sleep 1s
Show
Sleep 9s
Hide
Type "/exit" Sleep 300ms Enter
Sleep 2s
