# hopper-documentation

**English** | [Português (Brasil)](docs/README.pt-br.md)

A plugin that documents AI conversations in 7 Markdown documents, in Claude Code, Codex, Grok Build (terminal and editor) and Antigravity, on macOS and Linux. Each conversation has its own documents 2, 3 and 7, and the project folder has 1 copy of documents 1, 4, 5 and 6 for all conversations. A conversation has only document 2 until its first run with the model. With the documents, another person or another session continues the work without rereading the conversation. The documents are in English or in Portuguese (Brazil).

Read the [skill](hopper-documentation/skills/hopper-documentation/SKILL.md), the [writing rules](hopper-documentation/skills/hopper-documentation/writing-rules.md), the [document templates](hopper-documentation/skills/hopper-documentation/templates.md) or the [document index](docs/index.md). Version 3.0.0 replaces `hopper-documentation-anth` and `hopper-documentation-openai` 2.1.0; see the [changelog](CHANGELOG.md).

## What gets written

Inside the folder where the conversation was opened, the plugin keeps 1 `docs-by-hopper-documentation/` folder.

```text
docs-by-hopper-documentation/
├── 1-index.md                       index and reading order
├── 4-decisions.md                   decisions from every conversation in the folder
├── 5-functions.md                   implemented functions (finished deliveries)
├── 6-pending.md                     open and closed pending items
└── conversations/
    └── 2026-11-01-e4bad083/         1 folder per conversation, with the date of the 1st message and the code
        ├── 2-full-conversation.md
        ├── 3-simplified-conversation.md
        └── 7-handoff.md
```

With `"idioma": "pt-br"` in `config.json` (see [Configuration](#configuration)), the names, titles and fixed texts are in Portuguese, such as `1-indice.md` and `conversas/`. A folder that already has documents keeps their language.

- **Document 2** is a faithful copy of the messages, without tool results and without internal reasoning. Passwords, tokens and keys become `[hidden]`. It only receives additions, and each message has an identifier such as `M42-e4bad083`.
- **Documents 3 to 7** are written by the model from the same vendor as the conversation's tool, called without a window. The program validates the answer, numbers the items (`D1-e4bad083`, `F1-e4bad083`, `PD1-e4bad083`) and writes the files.
- **Document 7** is the handoff, rewritten in full on each run with relevant new content. A run that finds nothing relevant keeps it and records the covered range in document 3. The "Writer" line says which model wrote it and warns when the tool reports a model other than the one requested.
- **Document 1** lists the conversations in the folder and says what to read to continue each one.

| Tool | Default model that writes documents 3 to 7 |
| --- | --- |
| Claude Code | `claude-sonnet-5-5`, effort `high`, through `claude` |
| Codex | `gpt-6-luna`, effort `high`, through `codex exec` |
| Grok Build | `grok-4.6`, effort `high`, through `grok` |
| Antigravity | `gemini-4-hydrogen-high`, through `agy` |

To use another model or effort, use the `redatores` field in `config.json` (see [Configuration](#configuration)).

## How it runs

- **At the end of each turn.** The tool's end-of-turn hook starts a check in a separate process and exits right away, without delaying the tool. The check reads only the new part of the history and adds up the estimated volume in tokens. When the pending volume goes over the limit, 150 thousand tokens by default, it starts a run. The run copies the new messages to document 2 and calls the model for documents 3 to 7. In the 1st turn of a conversation, the check already copies it to document 2 and lists it in document 1, without the model.
- **When a conversation stops.** When a conversation has no new line for 30 minutes and has pending volume, the check of another conversation in the same account, in any folder, runs 1 round of it. With 5 thousand estimated tokens or more, the round calls the model. Below that, it only completes documents 2 and 1. Closing the tool starts nothing by itself, so the round comes with the next turn of another conversation.
- **On request.** When you ask to document or record the conversation, save progress or write a handoff, the skill runs the `pedido` command. It answers with 1 line and does not wait. The run happens at the end of the response, without waiting for the limit.
- **Another conversation, on request.** By the conversation code shown in the index, as in "document conversation b2b21be3". The code has 8 characters, 12 when the 8-character code repeats in the folder, or is the whole identifier, without separators, when the 12-character code also repeats. Copy the code whole, as the index shows it. The conversation must have run on the same machine and in the same account. The `pedido` command documents that conversation before it answers, and the AI reads the updated handoff. In a sandboxed tool, such as Codex, the command needs permission to write outside the project and to use the network. Without it, the run happens at the end of the response.
- **Resuming earlier work.** When you ask to continue or resume the work of an earlier conversation or session, as in "let's continue" or "where did we stop?", the skill runs the `retomar` command. It shows the conversation in the folder with the newest last message, or the one you name by its code, with its subject, current state, next step and the path of its handoff, and lists the other conversations. It writes nothing and does not call a model. When the handoff does not cover the last messages yet, the command says so, and the skill runs `pedido` with the conversation code before it continues.
- **Version 2.x folders.** In a folder created by `hopper-documentation-anth` or `hopper-documentation-openai` 2.x, the program keeps the files, continues the numbering and continues document 2 of the Claude Code conversations. The `docs-by-hopper-documentation-openai/` folder stays as it is. A Codex conversation already documented there gets a new folder in `docs-by-hopper-documentation/`, copied from the 1st message.

A failed run is recorded in document 1 and in the data folder. A failure to write to the project folder or to get the folder's lock stays only in the data folder, because document 1 depends on both. When a run split into parts fails in a later part, the parts already written stay, and the log says how far the run got. The next run by limit only starts 30 minutes after the failure, and a request runs right away.

## Requirements

- macOS or Linux.
- Python 3.9 or newer, standard library only.
- The conversation's tool, signed in, with access to the model in the table above through your account.
- For Grok Build, Claude Code too, because the Grok Build terminal and editor load the plugin installed in Claude Code. The `grok` executable writes the documents of Grok Build conversations, also for those who use only the editor.

## Installation

Clone the version you want into a fixed folder. The example uses the `v3.3.7` tag.

```sh
BASE="$HOME/.local/share/hopper-documentation"
DEST="$BASE/v3.3.7"
git init -q "$DEST"
git -C "$DEST" fetch -q --depth 1 https://github.com/jonathanpah/hopper-documentation.git v3.3.7
git -C "$DEST" checkout -q FETCH_HEAD
ln -sfn "$DEST" "$BASE/atual"
PACKAGE="$BASE/atual/hopper-documentation"
```

Install it in each tool you use.

| Tool | Commands | How to check |
| --- | --- | --- |
| Claude Code | `claude plugin marketplace add "$PACKAGE"` and `claude plugin install hopper-documentation@hopper-documentation` | `claude plugin details hopper-documentation@hopper-documentation` shows the skill and the `Stop` hook. |
| Codex | `codex plugin marketplace add "$PACKAGE"`, `codex plugin add hopper-documentation@hopper-documentation` and `python3 "$PACKAGE/skills/hopper-documentation/scripts/hopper_documentation.py" gatilho-codex`. The last command adds this plugin's hook to your account's `~/.codex/hooks.json` (or `$CODEX_HOME/hooks.json`), with the fixed path of the `atual` link. It keeps a copy of the previous file and changes no other hook. Then open Codex, go to `/hooks` and approve the hook once. | `/hooks` shows the approved hook, and the skills list shows `hopper-documentation`. |
| Grok Build, terminal and editor | The Claude Code commands. Grok Build loads the Claude Code plugin. In the editor, this depends on **Include Third-Party Plugins, Skills, and Other Configs**, in Grok Build Settings → Agents → Third-Party Imports, which is on by default ([third-party hooks](https://docs.grok.com/build/agents-window/reference/third-party-hooks)). | In the terminal, `grok inspect` lists this plugin's `Stop` hook. In both, the skills list shows `hopper-documentation`. |
| Antigravity | `agy plugin validate "$PACKAGE"` and `agy plugin install "$PACKAGE"` | `agy plugin list` shows the plugin. |

**Why the Codex hook lives in your account.** Codex ties the approval of a plugin's hook to the plugin's files, so every new version of the plugin would ask for approval again ([Codex hooks](https://learn.chatgpt.com/codex/hooks.md)). A hook in your account is approved by its command, and the command stays the same in every version, because it goes through the `atual` link. In exchange, Codex no longer asks you to review the program again when a new version changes it.

If a session of the tool was already open, open a new session. Then run the `config` command and check the data folder, the language, the limit and the executables.

```sh
python3 "$PACKAGE/skills/hopper-documentation/scripts/hopper_documentation.py" config
```

**Update.** Wait for the runs and checks in progress to finish in every tool, so that 2 versions never run together, then clone the new version as above, switch the `atual` link and update in each tool. In Claude Code and Grok Build, `claude plugin marketplace update hopper-documentation` and `claude plugin update hopper-documentation@hopper-documentation`. If `update` answers that the version is already the latest, uninstall with `claude plugin uninstall hopper-documentation@hopper-documentation` and install again with the `install` in the table. In Codex, remove the plugin and the marketplace with `codex plugin remove hopper-documentation@hopper-documentation` and `codex plugin marketplace remove hopper-documentation`, then install again with the first 2 commands in the table. The Codex hook in your account follows the `atual` link and does not ask for approval again. When you update from version 3.3.6 or older, also run the `gatilho-codex` command once and approve the hook in `/hooks` one last time. In Antigravity, run the 2 commands in the table again. The `install` replaces the previous installation.

**Remove.** In Claude Code and Grok Build, `claude plugin uninstall hopper-documentation@hopper-documentation`. In Codex, `codex plugin remove hopper-documentation@hopper-documentation` and `python3 "$PACKAGE/skills/hopper-documentation/scripts/hopper_documentation.py" gatilho-codex --remover`, which takes only this plugin's hook out of `~/.codex/hooks.json`. In Antigravity, `agy plugin uninstall` with the name that `agy plugin list` shows. The documents written in the projects and the data folder remain.

**Coming from version 2.x.** First uninstall the 2.x versions. In Claude Code, use `--keep-data`, because without it Claude Code deletes the plugin's data folder. The commands are `claude plugin uninstall --keep-data hopper-documentation-anth@hopper-documentation-anth` and `claude plugin marketplace remove hopper-documentation-anth`. In Codex, `codex plugin remove hopper-documentation-openai@hopper-documentation-openai`, which keeps the data folder, and `codex plugin marketplace remove hopper-documentation-openai`. The version 2.x documentation folders stay as they are.

## Configuration

The data folder is `~/.local/state/hopper-documentation/`, or `$XDG_STATE_HOME/hopper-documentation/` when that variable is set. The `HOPPER_DOCUMENTATION_DADOS` variable, when set, picks another folder and takes precedence over both. Use an absolute path. It must also be set in the environment where the tool runs the hook. When the hook runs without it, as can happen in an app opened outside the terminal, the hooks write to the default folder, and the `config` command shows `never` as the tool's last hook. The `config.json` file in that folder accepts 5 fields, all optional.

```json
{
  "idioma": "pt-br",
  "limite_tokens": 150000,
  "limites_por_pasta": {"/Users/user/projects/report": 300000},
  "executaveis": {"claude": "/opt/homebrew/bin/claude"},
  "redatores": {"claude": {"modelo": "claude-opus-5-5", "esforco": "medium"}}
}
```

- `idioma`: language of the documents, `en` (default) or `pt-br`. It applies to new documentation folders; a folder that already has documents keeps their language.
- `limite_tokens`: pending volume, in estimated tokens, that starts a run. A higher limit makes fewer model calls, with documents updated less often.
- `limites_por_pasta`: limit for a project folder and its subfolders, with the absolute path, without `~`. The longest folder that contains the project applies.
- `executaveis`: path of `claude`, `codex`, `grok` or `agy`. Use it when the hook runs without the terminal's `PATH` and the `config` command shows `not found`.
- `redatores`: model (`modelo`) and effort (`esforco`) that write documents 3 to 7 in each tool (`claude`, `codex`, `grok` or `agy`). Give only what you want to change, and the rest keeps the default. `agy` accepts only `modelo`, because the effort level is part of the model name. Use a name the tool accepts. With a name it does not know, the run fails with the tool's reason, and the program does not switch models on its own.

A new value applies from the next check. An invalid field falls back to the default value, and the reason goes to the check log.

The data folder also keeps the logs `verificacoes.jsonl` (1 line per check, with the volume and the result) and `rodadas.jsonl` (1 line per step of each run, with result and reason). The subfolders keep the hook inputs (`entradas`), the state of each conversation (`conversas`), the raw output of the 200 most recent runs, plus any written in the last 2 hours, already redacted (`saidas`), the date of each tool's last hook (`gatilhos`), temporary files (`temporarios`), the locks (`travas`) and the validated answer of each run, which completes an interrupted write (`diarios`).

## Privacy

- The program reads the history the tool writes on your machine and writes only to the project's documentation folder and to the data folder.
- The model receives the new part of the conversation, with recognized secrets already hidden, and the folder's current documents. The call uses your account in the tool. The model runs without file read or write tools, without plugins and without the project's instruction files. The known exception is the Grok voice tool, which Grok Build does not let you turn off.
- Redaction recognizes common formats of passwords, tokens and keys. A secret in free form may get through. Review document 2 before sharing the folder.

## Limits and costs

- Each run with new content makes at least 1 model call through your account and uses your plan's quota. In operation, each conversation makes about 1 call every 150 thousand estimated tokens, plus requests and 1 call when a conversation with 5 thousand pending tokens or more stops for 30 minutes. An answer with a problem the model can fix, such as a paragraph without its source, gets 1 more call. An answer outside the schema fails the run, without another call. The Grok writer spends more. To make fewer calls, raise `limite_tokens`.
- A new part with more than 300 thousand characters is split into parts, with at least 1 call per part. Each call's input has a cap per tool, and a message larger than the cap goes to the model cut, with a notice. Document 2 keeps the whole message.
- The tools delete old histories. Claude Code deletes terminal sessions older than 30 days, by default. A run on request for a deleted conversation fails with the reason `history not found`.
- The history format is internal to each tool and may change. In that case, the check log records `formato do histórico não reconhecido` (the log's fixed values are in Portuguese), and nothing is written to the documents.
- A tool update may ask for the hook's approval again, and the hook stops running without notice. Run the `config` command now and then, because it shows the date of each tool's last hook.
- 1 run per conversation at a time. A request that arrives during a run runs right after it, because the check that finishes reads the new part of the history again.

## Tests

The spec's acceptance tests are in `dev/aceite/`, and the executor's tests are in `dev/tests/`. Both run with Python 3.9 or newer, from the repository root, and the `HOPPER_DOCUMENTATION_IDIOMA` variable picks the language of the documents, `pt-br` (default) or `en`.

```sh
(cd dev/aceite/testes && TZ=UTC HOPPER_DOCUMENTATION_IDIOMA=en python3 -m unittest discover -s . -p 'test_*.py')
HOPPER_DOCUMENTATION_IDIOMA=en python3 -m unittest discover -s dev/tests
```

## License

MIT. See [LICENSE](LICENSE). [Contributing](.github/CONTRIBUTING.md) · [Security](.github/SECURITY.md) · [Code of Conduct](.github/CODE_OF_CONDUCT.md)
