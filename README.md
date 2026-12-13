# hopper-documentation

**Automatic handoff docs for Claude Code, Codex, Grok Build and Antigravity: no API key, and no session context spent on writing them.**

[![ci](https://github.com/jonathanpah/hopper-documentation/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jonathanpah/hopper-documentation/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**English** | [Português (Brasil)](docs/README.pt-br.md)

![A Claude Code session asks for a handoff, and a new session picks up the work from it](docs/demo.gif)

```sh
curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
```

hopper-documentation turns each AI coding conversation into 7 Markdown documents inside your project, so that you, a colleague or another AI session can pick up the work without rereading the conversation. It runs in Claude Code, Codex, Grok Build (terminal and editor) and Antigravity, on macOS and Linux, with Python 3.9+ and no third-party dependencies.

- The full conversation is copied without any model, with secrets hidden.
- Summaries, decisions, finished work, pending items and a handoff are written by the model of the same vendor as your tool, through the account you are already signed in to, so there is no API key to set up. The writing happens in a separate process, outside your session, so it spends none of the session's context.
- It runs on its own from each tool's end-of-turn hook, and on request through the skill: say "document this conversation" to write the handoff now, and "where did we stop?" in a new session to pick up from it.
- Documents can be in English (default) or Portuguese (Brazil).

## What gets written

Inside the folder where the conversation was opened, the plugin keeps one `docs-by-hopper-documentation/` folder.

```text
docs-by-hopper-documentation/
├── 1-index.md                       index and reading order
├── 4-decisions.md                   decisions from every conversation in the folder
├── 5-completed-work.md              completed work (finished deliveries)
├── 6-pending.md                     open and closed pending items
└── conversations/
    └── 2026-11-01-e4bad083/         1 folder per conversation: date of the first message and conversation code
        ├── 2-full-conversation.md
        ├── 3-simplified-conversation.md
        └── 7-handoff.md
```

- **Document 2** is a faithful copy of the messages, without tool results or internal reasoning. Passwords, tokens and keys become `[hidden]`. It is append-only, and each message has an ID such as `M42-e4bad083`.
- **Documents 3 to 7** are written by the model. The program validates the response, numbers the items (`D1-e4bad083`, `F1-e4bad083`, `PD1-e4bad083`) and writes the files. A conversation has only document 2 until its first run with the model.
- **Document 7** is the handoff, rewritten in full when there is relevant new content. Its "Writer" line names the model that wrote it and warns when the tool reports a different model than the one requested.
- **Document 1** lists the conversations in the folder and what to read to continue each one.

An excerpt of a handoff (document 7):

```markdown
# Handoff · e4bad083

- Conversation: e4bad083-d7c0-5bd0-8e2a-677c1f7fd7b2
- Tool: Claude Code
- Subject: CSV export for the reports page
- Last covered message: M85-e4bad083
- Writer: claude-sonnet-5-5, effort high

## Next step

Connect the export button to the new `/reports/export` endpoint, then add the test for an empty report (M83-e4bad083, M85-e4bad083).

## Pending items and commitments

PD3-e4bad083 (choose the date format of the CSV) is still open. The user leans toward ISO 8601 but has not confirmed it (M79-e4bad083).
```

With `"language": "pt-br"` in `config.json`, names, titles and fixed texts are in Portuguese, such as `1-indice.md` and `conversas/`. A folder that already has documents keeps their language.

| Tool | Default writer model |
| --- | --- |
| Claude Code | `claude-sonnet-5-5`, effort `high`, through `claude` |
| Codex | `gpt-6-luna`, effort `high`, through `codex exec` |
| Grok Build | `grok-4.6`, effort `high`, through `grok` |
| Antigravity | `gemini-4-hydrogen-high`, through `agy` |

You can change the model and effort per tool with the `writers` key in `config.json`.

## How it runs

- **At the end of each turn.** The tool's end-of-turn hook starts a check in a separate process and exits right away, so the tool never waits. The check reads only the new part of the conversation history and adds up its estimated size in tokens. When the pending volume passes the limit, 150,000 estimated tokens by default, it starts a run: it copies the new messages to document 2 and calls the model for documents 3 to 7. The first turn of a conversation is copied to document 2 and listed in document 1 right away, without the model.
- **When a conversation goes idle.** When a conversation has had no new line for 30 minutes and still has pending volume, the next check of any other conversation in the same account runs it once. With 5,000 estimated tokens or more, that run calls the model; below that, it only updates documents 2 and 1. Closing the tool starts nothing by itself.
- **On request.** When you ask the AI to document the conversation, save progress or write a handoff, the skill runs the `request` command. It answers with one line and does not wait; the run happens at the end of the response. To document another conversation, give its code from the index, as in "document conversation b2b21be3", copied exactly as the index shows it (8 characters, 12 when the 8-character code repeats in the folder, or the whole ID). The conversation must have run on the same machine and account. In that case `request` documents the other conversation before it answers, and the AI reads the updated handoff. In a sandboxed tool such as Codex, this needs permission to write outside the project and to use the network; without it, the run happens at the end of the response.
- **Resuming work.** When you ask to continue earlier work, as in "let's continue" or "where did we stop?", the skill runs the `resume` command. It shows the conversation with the newest last message, or the one you name by its code, with its subject, current state, next step and the path of its handoff, and lists the other conversations. It writes nothing and calls no model. If the handoff is behind, the skill runs `request` for that conversation before it continues.
- **Version 2.x folders.** In a folder created by `hopper-documentation-anth` or `hopper-documentation-openai` 2.x, the program keeps the files and the numbering and continues document 2 of Claude Code conversations. The `docs-by-hopper-documentation-openai/` folder stays as it is; a Codex conversation documented there gets a new folder in `docs-by-hopper-documentation/`.

Failures are recorded in document 1 and in the data folder. When the project folder cannot be written or its lock cannot be taken, the failure is recorded only in the data folder. A run split into parts that fails in a later part keeps the parts already written, and the log says how far it got. After a failure, the next limit-triggered run waits 30 minutes; a request runs right away.

## Requirements

- macOS or Linux.
- Python 3.9 or newer. Standard library only.
- The conversation's tool, signed in, with access to the writer model through your account.
- For Grok Build, Claude Code too: the Grok Build terminal and editor load plugins installed in Claude Code. The `grok` executable writes the documents of Grok Build conversations, including for editor-only users.

## Installation

```sh
curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
```

The [install script](hopper-documentation/install.sh) downloads the latest release to `~/.local/share/hopper-documentation/<version>`, points the `current` link at it and installs the plugin in each tool it finds: Claude Code, Codex and Antigravity. The Grok Build terminal and editor load the plugins installed in Claude Code, so they need Claude Code installed too. The script needs git and Python 3.9 or newer, prints what it did in each tool, and shows the failing command and its error when a step fails. To install a specific version, end the command with `| sh -s -- v3.6.1`.

In Codex, approve the hook once: open Codex, go to `/hooks` and approve it. The script says when this is needed.

**Why the Codex hook lives in your account.** Codex ties the approval of a plugin's hook to the plugin's files, so every new version would ask for approval again ([Codex hooks](https://learn.chatgpt.com/codex/hooks.md)). The script, through the program's `codex-hook` command, adds the hook to `~/.codex/hooks.json` (or `$CODEX_HOME/hooks.json`) instead, with a command that goes through the `current` link and therefore never changes. It keeps a backup of the previous file and leaves your other hooks alone. The trade-off: Codex no longer asks you to review the program when a new version changes it.

Open a new session in each tool, then check the setup:

```sh
python3 ~/.local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py config
```

It prints the data folder, the language, the limit, the executables and writers it will use, and the time of each tool's last hook. Each tool also shows the plugin.

| Tool | Verify |
| --- | --- |
| Claude Code | `claude plugin details hopper-documentation@hopper-documentation` shows the skill and the `Stop` hook. |
| Codex | `/hooks` shows the approved hook, and the skills list shows `hopper-documentation`. |
| Grok Build (terminal and editor) | In the terminal, `grok inspect` lists the `Stop` hook. In both, the skills list shows `hopper-documentation`. In the editor, this relies on **Include Third-Party Plugins, Skills, and Other Configs** (Settings → Agents → Third-Party Imports), which is on by default ([third-party hooks](https://docs.grok.com/build/agents-window/reference/third-party-hooks)). |
| Antigravity | `agy plugin list` shows the plugin. |

### Manual installation

These are the steps the script runs. Clone a release under `~/.local/share/hopper-documentation/` and point the `current` link at it. Keep this exact location: the Codex hook runs the program through `~/.local/share/hopper-documentation/current`. The example installs `v3.6.1`.

```sh
BASE="$HOME/.local/share/hopper-documentation"
DEST="$BASE/v3.6.1"
git -c advice.detachedHead=false clone -q --depth 1 --branch v3.6.1 \
  https://github.com/jonathanpah/hopper-documentation.git "$DEST"
ln -sfn "$DEST" "$BASE/current"
PACKAGE="$BASE/current/hopper-documentation"
```

With git 2.49 or newer, the clone prints `warning: refs/tags/v3.6.1 <hash> is not a commit!`. Release tags are annotated tags, which make git print this, and the clone is right.

Then install it in each tool you use.

| Tool | Install |
| --- | --- |
| Claude Code, also for Grok Build | `claude plugin marketplace add "$PACKAGE"`, then `claude plugin install hopper-documentation@hopper-documentation` |
| Codex | `codex plugin marketplace add "$PACKAGE"`, `codex plugin add hopper-documentation@hopper-documentation`, then `python3 "$PACKAGE/skills/hopper-documentation/scripts/hopper_documentation.py" codex-hook`. Open Codex, go to `/hooks` and approve the hook once. |
| Antigravity | `agy plugin validate "$PACKAGE"`, then `agy plugin install "$PACKAGE"` |

### Upgrading

Run the install command again. The script downloads the new release next to the installed one, waits until no documentation run is in progress, so that two versions never run at the same time, moves `current` and installs the plugin again in each tool. The Codex hook in your account follows `current` and does not ask for approval again.

To upgrade by hand:

1. Wait until no run or check is in progress in any tool.
2. Clone the new version as in [Manual installation](#manual-installation) and point `current` at it.
3. Update each tool.
   - Claude Code and Grok Build: `claude plugin marketplace update hopper-documentation`, then `claude plugin update hopper-documentation@hopper-documentation`. If it says the version is already the latest, uninstall and install again.
   - Codex: `codex plugin remove hopper-documentation@hopper-documentation` and `codex plugin marketplace remove hopper-documentation`, then the first two install commands again.
   - Antigravity: run the two install commands again; `install` replaces the previous installation.

**From 3.3.7 or older.** Those versions used an `atual` link, and the script moves it together with `current`. To upgrade by hand, point it at the new version too (`ln -sfn "$DEST" "$BASE/atual"`): the Codex hook you already approved runs through it and keeps working without a new approval. If you would rather drop `atual`, run `codex-hook` once and approve the hook in `/hooks` one last time. From 3.3.6 or older, run `codex-hook` and approve it once in any case. The data folder and `config.json` are upgraded in place, and the old command and option names keep working.

**English folders from 3.4.0 or older.** On its next write, the program renames document 5 from `5-functions.md` to `5-completed-work.md`, and new text writes ranges with `to` and the records comment with `records`. Text already written keeps the old forms, and the program reads both. Update any link of your own that points to `5-functions.md`.

### Uninstalling

- Claude Code and Grok Build: `claude plugin uninstall hopper-documentation@hopper-documentation`.
- Codex: `codex plugin remove hopper-documentation@hopper-documentation`, then `python3 ~/.local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py codex-hook --remove`, which removes only this plugin's hook from `hooks.json`.
- Antigravity: `agy plugin uninstall` with the name that `agy plugin list` shows.

The documents in your projects and the data folder are kept. To remove the downloaded releases too, delete `~/.local/share/hopper-documentation/`.

**Coming from 2.x.** Uninstall the 2.x plugins first. In Claude Code, pass `--keep-data`, or Claude Code deletes the plugin's data folder: `claude plugin uninstall --keep-data hopper-documentation-anth@hopper-documentation-anth` and `claude plugin marketplace remove hopper-documentation-anth`. In Codex: `codex plugin remove hopper-documentation-openai@hopper-documentation-openai` and `codex plugin marketplace remove hopper-documentation-openai`. Existing 2.x documentation folders are kept.

## Configuration

The data folder is `~/.local/state/hopper-documentation/`, or `$XDG_STATE_HOME/hopper-documentation/` when that variable is set. `HOPPER_DOCUMENTATION_DATA` overrides both; use an absolute path, and set it in the environment where the tool runs its hooks too. When a hook runs without it, as can happen in an app opened outside the terminal, the hooks use the default folder and `config` shows `never` as that tool's last hook.

`config.json` in the data folder accepts 5 optional keys:

```json
{
  "language": "pt-br",
  "token_limit": 150000,
  "folder_limits": {"/Users/user/projects/report": 300000},
  "executables": {"claude": "/opt/homebrew/bin/claude"},
  "writers": {"claude": {"model": "claude-opus-5-5", "effort": "medium"}}
}
```

| Key | Meaning |
| --- | --- |
| `language` | Language of new documentation folders: `en` (default) or `pt-br`. A folder that already has documents keeps their language. |
| `token_limit` | Pending volume, in estimated tokens, that starts a run. A higher limit means fewer model calls and less frequent updates. |
| `folder_limits` | Limit for a project folder and its subfolders, keyed by absolute path (no `~`). The longest matching folder wins. |
| `executables` | Path of `claude`, `codex`, `grok` or `agy`, for when the hook runs without your shell's `PATH` and `config` shows `not found`. |
| `writers` | `model` and `effort` of the writer for `claude`, `codex`, `grok` or `agy`. Set only what you want to change. `agy` takes only `model`, because its effort level is part of the model name. An unknown model makes the run fail with the tool's reason; the program never switches models on its own. |

A change applies from the next check. An invalid value falls back to its default, and the reason goes to the check log. Configuration files written by 3.3.7 and older, with Portuguese keys, are still read.

The data folder also holds `checks.jsonl` (one line per check, with the volume and the result), `runs.jsonl` (one line per run step, with the result and the reason) and these subfolders: `conversations/` (state of each conversation), `inputs/` (hook inputs), `outputs/` (raw writer output of the 200 most recent runs plus any from the last 2 hours, already redacted), `hooks/` (time of each tool's last hook), `journals/` (validated response of each run, used to finish an interrupted write), `locks/` and `tmp/`. On machines with Antigravity, `agy-rules.json` holds the rules that deny the writer's tools.

## Privacy

- The program reads the history each tool already keeps on your machine and writes only to the project's documentation folder and to the data folder.
- The writer model receives the new part of the conversation, with recognized secrets already hidden, and the folder's current documents, through your account in the tool. It runs without file tools, plugins or the project's instruction files. The known exception is Grok's voice tool, which Grok Build does not let you turn off.
- Redaction covers common formats of passwords, tokens and keys. A secret in free-form text can get through, so review document 2 before you share the folder.

## Limits and costs

- Each run with new content makes at least one model call through your account and uses your plan's quota. In practice, each conversation makes about one call per 150,000 estimated tokens, plus requests and one call when a conversation with 5,000 or more pending tokens goes idle for 30 minutes. A response with a problem the model can fix, such as a paragraph without its source, gets one more call; a response outside the schema fails the run without another call. The Grok writer can cost more, because Grok Build keeps tools that cannot be turned off; in early measurements, the time and tokens of a single call varied by up to 4.5 times. Raise `token_limit` to make fewer calls.
- New content over 300,000 characters is split into parts, with at least one call per part. Each tool's input has a cap, and a message larger than the cap reaches the model truncated, with a notice. Document 2 always keeps the whole message.
- Tools delete old histories; Claude Code deletes terminal sessions older than 30 days by default. A request for a deleted conversation fails with `history not found`.
- History formats are internal to each tool and can change. When that happens, the check log records `history format not recognized` and nothing is written to the documents.
- A tool update can require approving the hook again, and the hook then stops running without notice. Run `config` from time to time: it shows when each tool's hook last ran.
- One run per conversation at a time. A request that arrives during a run is handled right after it.

## Development

The behavior is specified in [dev/SPEC.md](dev/SPEC.md), and each requirement names how it is verified; most have automated acceptance tests. Run both suites from the repository root, with Python 3.9 or newer. `HOPPER_DOCUMENTATION_LANGUAGE` picks the document language (`en` by default, or `pt-br`), and the acceptance tests expect `TZ=UTC`.

```sh
(cd dev/acceptance/tests && TZ=UTC python3 -m unittest discover -s . -p 'test_*.py')
python3 -m unittest discover -s dev/tests
```

CI runs both suites in both languages on Ubuntu and macOS, with Python 3.9 and 3.15, plus a formatting and lint check with [ruff](https://docs.astral.sh/ruff/). See [CONTRIBUTING](.github/CONTRIBUTING.md) before opening a pull request, and [docs/index.md](docs/index.md) for a map of the repository.

This is a personal project, maintained in my spare time. Bug reports and pull requests are welcome; replies may take a few days.

## License

[MIT](LICENSE). See also the [security policy](.github/SECURITY.md) and the [code of conduct](.github/CODE_OF_CONDUCT.md).
