# Detailed release history

This file keeps the full notes of every release up to 3.3.7. The public summary is in [CHANGELOG.md](../CHANGELOG.md).

Command, option and configuration names are the ones each version used. Version 3.4.0 renamed them to English and kept the old names working: `pedido` is now `request`, `retomar` is `resume`, `gatilho` is `hook`, `gatilho-codex` is `codex-hook`, `--conversa` is `--conversation`, and the `config.json` keys `idioma`, `limite_tokens`, `limites_por_pasta`, `executaveis` and `redatores` are now `language`, `token_limit`, `folder_limits`, `executables` and `writers`. Paths are the ones of each version, such as `aceite/` for what is now `dev/acceptance/`. Versions 3.3.0 to 3.3.4 came from a series of external code reviews of the previous release; their notes describe the fixes without the reviews' finding numbers.

## 3.3.7

Codex no longer asks to approve the hook on every version. Codex ties the approval of a plugin's hook to the plugin's files, and every new version changes those files. The Codex hook moves out of the plugin into the account's `~/.codex/hooks.json`, with a fixed path through the `atual` link, and Codex keeps its approval by the command text, which does not change between versions.

- New `gatilho-codex` command, which puts the hook in the account's `hooks.json`, keeps a copy of the previous file and leaves the other hooks unchanged. `gatilho-codex --remover` takes out only this plugin's hook.
- When you install, or update from 3.3.6 or older, run `gatilho-codex` once and approve the hook in `/hooks` one last time.
- In exchange, Codex no longer asks you to review the program again when a new version changes it.

## 3.3.6

Does not change the plugin's behavior or installation. The repository root keeps only the plugin, `README.md`, the license, this changelog, `AGENTS.md` and the folders. The spec, the acceptance criteria and the tests move to `dev/`. The Portuguese README and the technical index move to `docs/`. The contributing guide, the security policy and the code of conduct move to `.github/`, each with English and Portuguese in the same file.

## 3.3.5

Does not change the plugin's behavior. The criteria and test examples no longer name the maintainer's machine, accounts and remote access aliases, which now have generic names. The `retomar` command examples now use a library theme.

## 3.3.4

Fixes 6 regressions that the review of 3.3.3 found. 2 fixes of 3.3.3 were withdrawn, because they caused regressions larger than the defects they fixed.

- In Codex code, regular expression reading was removed. A division before a comment no longer makes the example in the comment count as a request. The limit returns: a quote inside a regular expression can hide the next call.
- In the raw output, JSON escapes are undone again as in 3.3.2, and a password written with quotes or a tab as Unicode escapes, or in an address with only 1 escaped slash, is redacted again. An escaped quote inside a value still does not close the value. The limit returns: a literal backslash before `/` may come out different in the diagnostic.
- In Codex, the run copies and clears by the same read, even when another check advances in the middle, and an interrupted turn with no items is copied again.
- In the request command, a hash after an escaped separator does not open a comment, backticks follow the shell escape rule, each `o` in an option group takes 1 argument, and a computed code only invalidates the request when it is the last one.
- A journal from 3.3.0 is only applied in the folder where the summary of its range was already written. A journal from 3.3.2 does not repeat a change already made. A change source that is the item itself is dropped.
- In the Grok Build editor, a position saved by 3.3.2 is valid when the source switches. In acceptance, a message with the `tool` role is not the final answer.

## 3.3.3

Fixes what the review of 3.3.2 found: 14 new defects, and the variants of earlier open items that happen in normal use.

- In the request command, `&>` and `&>>` are redirections, a command substitution is part of the word it appears in, `$'...'` quotes have the bash escapes, and a shell with grouped options, such as `bash -eo pipefail -c`, counts again. Text that quotes the request after a redirection no longer triggers a run. The request arguments count as the program reads them.
- In Codex code, a quote inside a regular expression no longer hides the next command.
- An answer with 2 changes for the same item applies both, in order. In recovery, a change only applies to an item whose block is still the same as before.
- A journal left by 3.3.0 is only applied in the conversation that has its range. A conclusion from another project no longer suppresses the final line of the run.
- In Codex read through the app-server, the copy stops at the item the run itself measured and takes the interruption or failure record of the turn.
- A call identifier shaped like a fingerprint no longer erases another request. A request without an identifier that arrives during the run stays in the queue, and a request for another conversation that left the queue is not dispatched.
- In the Grok Build editor, a database that gets locked and disappears after it had already counted no longer loses what arrived in between.
- Redaction covers a backtick that opens the value after a label already closed, a field name in quotes inside bold, and the escaped quote inside a value in the raw output. A literal backslash before `/` in the raw output stays as it came.
- In acceptance, the checker reads the decision by sentences and clauses, the evaluator does not count a call inside a result and compares folders by identity, and the manual scenario's no-writes step gained a control run.
- The guides say to wait for the runs and checks in progress before updating. The spec records the 2 premises of the remaining limits: the program does not defend against someone who can already write in its folders, and mixed versions do not exist.

## 3.3.2

Fixes what the review of 3.3.1 found: 28 items that were still open through a variant of the failure, and 18 regressions introduced by 3.3.1.

- The request command is now read by a dedicated reader, checked against real execution in bash in 112 cases. A comment after the request no longer pulls the option of the next line into the request, and the command after a comment, with a glued redirection, with a line continued by a backslash and inside `env bash -c` counts again. `$'...'` quotes and arithmetic are read as the shell reads them.
- A run only clears the requests it found in the queue itself. A request that arrives during the run stays for the next check, a failed run does not count as a served request, and a refusal read by the run itself cancels the run.
- A read that loses its turn to another one leaves a mark, and the check reads again what was missing. The same rewrite of the history read twice is counted once.
- The state keeps the fingerprint of each call identifier, not the identifier.
- A journal left by 3.3.0 is applied again after the update. The journal keeps the records of the first and last message of the range and the previous status of each changed item: recovery does not apply the journal of another conversation at the same path, does not repeat a change already made and does not record 2 conclusions.
- Locks also hold the name they had up to 3.3.0, so the earlier version and the new one do not run together during the update.
- The cleanup of hook inputs uses the folder descriptor, and the copy checks the conversation folder again after waiting for the lock.
- The raw output reads the escaped slash and a character in 2 JSON escapes, a value glued to the bold marker, a value in curly quotes or backticks and a value after a label whose marker closes before the colon or that uses double underscores are masked whole, and an output name does not return to another run in the same process.
- The `retomar` command only extends the handoff coverage through a block that is entirely the text of a run without new content, and a document 2 with another code counts as behind.
- The reason of a closing can cite the pending item itself, and 2 new decisions with the same text do not replace each other.
- In the Grok Build editor, a database locked on the first read that disappears before counting no longer loses the volume. In Codex read through the app-server, the copy stops at the last measured item, and a turn without a model stays as not reported.
- In acceptance, the checker reads the decision by clauses and gets both directions of the negation right, the evaluator counts only the call event and uses the same command reader, the reference counter counts the unknown types of Grok Build and Antigravity, and the manual scenario's no-writes step gained a positive proof that the writers cannot create files.
- The guides fix the rule for a stopped conversation, the retention of outputs and the code of 8 or 12 characters or the whole identifier.

## 3.3.1

Fixes what the review of 3.3.0 found: 25 findings of the earlier review that were still open, and 21 new defects.

- The request command is read as the shell reads it, with quotes, escapes, variables, `env` and argument lists. Quoting the command inside quotes is not a request, and `env python3 ...` and a path with an escaped space count again.
- Each request keeps the identifier of its call. A refusal read later removes the request from the queue, a call already served is not repeated when the history is rewritten, and a request for the conversation itself comes back at the end of the turn when the synchronous run fails.
- The copy of a run stops at the position the run measured, and the pending volume is reduced while the run lock is held. A message that arrives in the middle stays for the next check, and a late read neither moves the position back nor counts the volume twice.
- Locks and journals carry the tool in their names, and the journal keeps the folder, the language and the steps already done. Recovery does not apply a journal from another origin, does not repeat the part already written and records a single conclusion, with the models of all parts.
- The `retomar` command only says the documentation is up to date when the handoff belongs to the conversation, cites a message that exists and is not behind a block with relevant content.
- The cleanup of hook inputs deletes only the files the hook created and does not follow a link. The folder lock uses the folder's physical identity, and a conversation folder replaced by a link during the writer's answer receives nothing.
- The model name reported by the tool goes through masking, the error output is masked in full before it is cut, a quoted value after a bold label is masked whole, and the raw output of a run in progress stays out of the rotation and is recreated with mode 0600.
- Validation refuses a reference to an item that does not exist, even with a number below the highest one, and an item replaced by itself. A message that quotes a header with carriage returns does not change the resume.
- In the Grok Build editor, the volume source is chosen on the first read of the conversation. Without the database on some read, the volume moves to the JSONL and does not move back, which avoids losing or repeating lines.
- In Codex, the tokens of each turn go to the model of that turn, and a first history line that is not an object no longer breaks identification.
- A failure to write the date of the last hook no longer removes the hook line from the log, and the invalid-line warning read by the run goes to the run log. The history fingerprint covers the first KiB and the KiB before the position, and the fingerprint written by 3.3.0 stays valid.
- The guides say the conversation code has 8 or 12 characters or is the whole identifier, that only a fixable problem gets another call and that the run for a stopped conversation comes from another conversation's check.
- Acceptance is stricter: the reference counter counts queued lists and unknown types, the checker verifies the order and code of ranges and the inversion of the decision before and after the color, the trigger evaluator reads the command as the shell does and has tests, the secret search uses the masking sizes, the run-recovery test checks the index and the single conclusion, and each finding has 1 test that fails on 3.3.0.

## 3.3.0

Fixes the 61 findings of an external code review of 3.2.0.

- A request counts only when the call runs the program. An `echo` or a search that quotes the command and Claude Code subagent calls no longer start a run.
- A run on request no longer erases the volume of a message that arrived during it, and the next check does not count again what the run already documented.
- A request that was read stays saved until its run ends, and a check that finds another one in progress leaves a mark for a new read. A request is no longer lost to an interrupted process or during the first-turn copy.
- The documentation folder, the conversations subfolder and each conversation folder cannot be links, and 2 paths to the same folder use the same lock.
- A message header quoted in the conversation no longer changes the anchor of document 2, and a document 2 with CRLF line breaks keeps its earlier bytes.
- The writer's answer goes through masking before any write, and the raw output is read without JSON escapes. Masking also covers `hf_` and `npm_` keys and the value of a bold label that is only the field name.
- Validation requires the whole status form and a message from the new segment in the source of each new item, and checks the identifiers in the subject.
- A run's journal stays until the index is rewritten, and a failure in a later part says how far the run got.
- In Codex, the hook answers `{}`, as Stop asks, and the conversation identifier comes from the first line of the history when the file name does not carry it.
- The `retomar` command counts the "no relevant new content" block of document 3 as coverage and checks the handoff's code and conversation.
- A collision of the 12-character code uses the whole identifier, and the copy checks the conversation of document 2 before appending.
- Minor fixes: volume of queued commands written as a list and of unknown block types, change of volume source in the Grok Build editor, Codex reads without rereading the first MiB, invalid history lines in the reason, invalid time zone, unknown name in `executaveis`, a search without a match that created the data folder, raw outputs in their own file with mode 0600, tool targets in JSON and with carriage return, text that quotes a task notification, last hook date kept across log rotation and a relative data folder path.
- The acceptance tests and the GitHub check are stricter: inverted decision and conversation without a writer in the script, whole source and status in the checker, tags and modes of the criteria, required executor tests and secret search in the whole text.

## 3.2.0

- New read-only `retomar` command. It shows the conversation in the folder with the newest last message, or the one given by `--conversa <code>`, with its subject, current state, next step and the path of its handoff, and lists the other conversations. It says whether the handoff covers the last message and, when it does not, tells the AI to run `pedido --conversa <code>` before it continues. It writes nothing and does not call a model.
- The skill runs `retomar` when the user asks to continue or resume the work of an earlier conversation or session, as in "let's continue" or "where did we stop?". Asking to go on with a task already in progress in this conversation does not trigger the skill.

## 3.1.0

- Masking also covers `glpat-`, `rk_live_`, `rk_test_` and `xapp-` keys, Slack webhooks and addresses with a password and no user, such as `redis://` followed by `:password@`. The writer's raw outputs kept in the data folder go through the same masking, including a key right after a line break written in JSON.
- A message with a block tag of the writer's input, such as `</trecho_novo>`, no longer closes the block.
- A large item that does not fit the cap of the lists sent to the writer stays out, and the queue moves on to the next ones.
- In English mode, a source written as `M3-<code> to M7-<code>` counts as the range `M3-<code> a M7-<code>`.
- In Antigravity, the hook answers `{"decision": "stop"}`, as the hooks documentation asks.
- In the 1st turn of a conversation, the check already copies it to document 2 and lists it in document 1, without the model.
- A conversation stopped for 30 minutes with pending volume gets 1 round in the check of any conversation in the account. With 5 thousand estimated tokens or more, the round calls the model; below that, it only copies. A turn of that conversation that ends during this round waits for it, so the turn's request is not lost.
- `pedido --conversa <code>` documents the other conversation before it answers and returns the path of its handoff.
- Copying a long conversation no longer grows with the square of its size.

## 3.0.0

- 1 plugin, with 1 skill, replaces `hopper-documentation-anth` 2.1.0, `hopper-documentation-openai` 2.1.0 and `hopper-documentation` 0.1.1. It runs in Claude Code, Codex, Grok Build (terminal and editor) and Antigravity.
- 1 package, `hopper-documentation/`, for both languages. The documents are in English, or in Portuguese with `"idioma": "pt-br"` in `config.json`. A folder that already has documents keeps their language.
- Each conversation is documented in 7 documents in the project's `docs-by-hopper-documentation/` folder. Documents 1, 4, 5 and 6 belong to the folder and gather the conversations from every tool. Documents 2, 3 and 7 live in 1 folder per conversation.
- Each tool's end-of-turn hook replaces the `PreCompact` hook. It starts a check in a separate process, and a run happens when the pending volume goes over 150 thousand estimated tokens.
- A request through the skill answers with 1 line and does not wait. The run happens at the end of the response. A request can also document another conversation by its index code. The skill triggers only when the user explicitly asks to document the conversation, save progress or write a handoff.
- The model from the same vendor as the tool writes documents 3 to 7. The defaults are `claude-sonnet-5-5`, `gpt-6-luna` and `grok-4.6`, with `high` effort, and `gemini-4-hydrogen-high`. The `redatores` field in `config.json` changes each tool's model and effort. The handoff's "Writer" line says which model wrote it and warns when the tool reports another model.
- In large folders, the decisions, functions and pending items sent to the model have a character cap, with priority for the most recently moved items. Items beyond the cap stay in the documents.
- 1 shared data folder, in `~/.local/state/hopper-documentation/`, with `config.json` (`idioma`, `limite_tokens`, `limites_por_pasta`, `executaveis` and `redatores`) and the check and run logs. The `config` command shows the date of each tool's last hook.
- Version 2.x folders keep the same files and numbering. A Codex conversation documented in `docs-by-hopper-documentation-openai/` gets a new folder in `docs-by-hopper-documentation/`.
- The acceptance criteria are frozen in `aceite/`, and the GitHub check runs the tests in both languages, on Linux and macOS, with Python 3.9 and 3.13.
- Removed the version 0.1.1 program, hooks, documentation and tests.

## 2.x

Versions 2.x lived in the `jonathanpah/hopper-documentation-anth` and `jonathanpah/hopper-documentation-openai` repositories, each with its own changelog.

## 0.1.1

Plugin display name fixed to `hopper-documentation`, matching the skill name and CLI identifier. No changes to the skill, program, or hooks.

## 0.1.0

First version, with handoffs in `docs-by-hopper-documentation` and the `PreCompact` hook shared by Claude Code and Codex.
