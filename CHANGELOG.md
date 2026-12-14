# Changelog

Notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html). The full notes of every release up to 3.3.7 are in [dev/HISTORY.md](dev/HISTORY.md).

## [3.6.2] - 2026-12-14

Listing fixes: documentation runs work as in 3.6.1.

### Added

- The Codex manifest has the listing fields OpenAI's plugin submission asks for: an icon and logo, a screenshot, and the website, privacy policy and terms URLs. Its short description now fits the 30-character limit (SPEC, R50 and C38).
- The Antigravity manifest names the same icon, so Antigravity no longer shows a generic one.
- The package folder has a short `README.md`, a copy of the security policy and `.codexignore`, which plugin lists look for there.
- Dependabot proposes new hashes for the pinned GitHub Actions once a month.

### Changed

- The ruff settings moved from `pyproject.toml` to `ruff.toml`. The repository never was a Python package and has no dependencies, and a `pyproject.toml` without a lockfile counted against it in the scanner of the awesome-codex-plugins list.

### Upgrade notes

- Nothing to do. To upgrade, run the install command again.

## [3.6.1] - 2026-12-13

Installer fix: documentation runs work as in 3.6.0.

### Fixed

- `install.sh` no longer prints `warning: refs/tags/v3.6.0 <hash> is not a commit!` with git 2.49 or newer. git prints it when it clones an annotated tag, as every release tag is, and the installation was right. git's messages now show only when the download fails (SPEC, R64).

### Upgrade notes

- Nothing to do: an installation of 3.6.0 is correct. To upgrade, run the install command again.

## [3.6.0] - 2026-12-13

Installing and upgrading now take 1 command. Documentation runs work as in 3.5.1.

### Added

- `install.sh` installs the latest release, or the version given, and adds the plugin to every supported tool it finds: Claude Code (also loaded by the Grok Build terminal and editor), Codex and Antigravity. Running it again upgrades: it downloads the new release next to the installed one, waits while a documentation run is in progress, moves the `current` link (and `atual`, from 3.3.7 installations) and installs the plugin again in each tool. The Codex hook in your account stays as it is, so Codex asks for no new approval (SPEC, R64).
  ```sh
  curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
  ```
- The README opens with what sets the plugin apart, a short demo and the install command.

### Changed

- CI also checks `install.sh` with shellcheck.
- CI pins each GitHub Action to a commit hash instead of a moving major tag (`actions/checkout` v6.1.0, `actions/setup-python` v6.3.0).

### Upgrade notes

- Run the install command above. The manual steps in [Upgrading](README.md#upgrading) still work.

## [3.5.1] - 2026-12-13

Test-only release: the program behaves as in 3.5.0.

### Changed

- The hook time test (R06) and the `resume` time test (R61) now check the median of repeated runs against their limits, 300 ms and 1 second, instead of the slowest run. Every run must still finish within 5 seconds. Short pauses of the shared macOS CI machines made single runs miss the limit, and CI failed although the program was fine (SPEC, C37).

## [3.5.0] - 2026-12-13

English documents now read as English. Portuguese documents do not change.

### Changed

- English ranges use "to", as in `M3-e4bad083 to M7-e4bad083`, instead of the Portuguese "a".
- The records comment in English document 2 is `<!-- records: … -->` instead of `<!-- registros: … -->`.
- English document 5 is now `5-completed-work.md`, titled "Completed work", instead of `5-functions.md` ("Implemented functions"). Item IDs keep the `F` prefix.
- The writer input block for document 5 is `<completed_work>`.

### Upgrade notes

- On its next write, an English documentation folder renames `5-functions.md` to `5-completed-work.md` and updates its title. Text already written keeps the old forms, and the program reads both, so a folder from 3.4.0 or older keeps working. Update any link of your own that points to `5-functions.md`.
- Update each tool as described in [Upgrading](README.md#upgrading).

## [3.4.0] - 2026-12-13

The project now uses English throughout: commands, options, configuration keys, data folder, logs, specification and tests. Documents are still available in Portuguese with `"language": "pt-br"`. Documentation runs work as before. The names listed below changed, and an installation set up with 3.3.7 keeps working without changes.

### Changed

- Commands and options are now `hook`, `check --input`, `request --conversation`, `resume --conversation`, `config --folder` and `codex-hook --remove`. The previous names (`gatilho`, `verificar`, `pedido`, `retomar`, `gatilho-codex`, `--entrada`, `--conversa`, `--pasta`, `--remover`) still work, so hooks you already approved keep running.
- `config.json` keys are now `language`, `token_limit`, `folder_limits`, `executables` and `writers` (with `model` and `effort`). Files with the previous Portuguese keys are still read.
- The data folder uses English names (`conversations/`, `inputs/`, `outputs/`, `hooks/`, `journals/`, `locks/`, `tmp/`, `checks.jsonl`, `runs.jsonl`), and its JSON keys and the fixed values of the logs (`stage`, `kind`, `triggering` and the check results) are in English. Run results keep following the document language, as document 1 shows them. The first 3.4.0 process renames existing files in place.
- `HOPPER_DOCUMENTATION_DATA` replaces `HOPPER_DOCUMENTATION_DADOS`, which still works.
- The install link is now `current`. The Codex hook installed by 3.3.7 goes through the old `atual` link and keeps working while that link points at the installed version.
- The Portuguese writing rules and templates are now `writing-rules.pt-br.md` and `templates.pt-br.md`.
- CI verifies the pinned specification and acceptance files against `dev/acceptance/MANIFEST.sha256` instead of release-criteria tags.
- CI also checks formatting and lint with ruff, and tests Python 3.9 and 3.15.
- The skill's request examples include English phrases next to the Portuguese ones.

### Fixed

- The Grok Build editor reader closes its database connection when the schema check fails.

### Upgrade notes

Point both `current` and `atual` at the new version, then update each tool as described in [Upgrading](README.md#upgrading).

## [3.3.7] - 2026-12-13

The fix releases 3.3.0 to 3.3.7, published between 2026-12-12 and 2026-12-13 after a series of external code reviews, are summarized together here. [dev/HISTORY.md](dev/HISTORY.md) has the notes of each one.

### Fixed

- The `request` command is recognized only when the AI actually runs the program. The check parses the command the way a POSIX shell does, verified against bash in more than 150 cases, so quoting or searching for the command no longer starts a run.
- Requests survive interrupted processes, concurrent checks and history rewrites, and are cleared only by the run that served them.
- Interrupted runs resume from a journal without repeating or losing changes.
- Redaction covers more key formats and applies to the writer's response before anything is written.
- Documentation and conversation folders that are links are refused.

### Changed

- The Codex hook moved to the account's `hooks.json`, so Codex no longer asks for approval on every update (3.3.7).

## [3.2.0] - 2026-12-12

### Added

- `resume` command (`retomar` at the time): shows where earlier work stopped, with subject, current state, next step and handoff path, without writing anything or calling a model. The skill runs it when you ask to continue earlier work.

## [3.1.0] - 2026-12-11

### Added

- A conversation idle for 30 minutes with pending volume is documented by the next check of any conversation in the account.
- The first turn of a conversation is copied to document 2 right away, without the model.
- `request --conversation <code>` documents the other conversation before it answers.

### Changed

- Redaction covers more key formats, Slack webhooks and passwords in URLs without a user.
- Copying a long conversation no longer grows with the square of its size.

## [3.0.0] - 2026-12-10

### Changed

- One plugin and one skill replace `hopper-documentation-anth` 2.1.0, `hopper-documentation-openai` 2.1.0 and `hopper-documentation` 0.1.1, for Claude Code, Codex, Grok Build and Antigravity.
- Each conversation is documented in 7 documents in `docs-by-hopper-documentation/`, in English or Portuguese.
- The end-of-turn hook replaces the `PreCompact` hook, and runs start when pending volume passes 150,000 estimated tokens.
- The model of the tool's own vendor writes documents 3 to 7, configurable per tool.
- Version 2.x documentation folders are continued in place.

## 2.x

Versions 2.x were released from [hopper-documentation-anth](https://github.com/jonathanpah/hopper-documentation-anth) and [hopper-documentation-openai](https://github.com/jonathanpah/hopper-documentation-openai), each with its own changelog.

## [0.1.1] - 2026-09-29

### Fixed

- Plugin display name set to `hopper-documentation`.

## [0.1.0] - 2026-09-29

First release: handoffs in `docs-by-hopper-documentation/`, from the `PreCompact` hook shared by Claude Code and Codex.

[3.6.2]: https://github.com/jonathanpah/hopper-documentation/compare/v3.6.1...v3.6.2
[3.6.1]: https://github.com/jonathanpah/hopper-documentation/compare/v3.6.0...v3.6.1
[3.6.0]: https://github.com/jonathanpah/hopper-documentation/compare/v3.5.1...v3.6.0
[3.5.1]: https://github.com/jonathanpah/hopper-documentation/compare/v3.5.0...v3.5.1
[3.5.0]: https://github.com/jonathanpah/hopper-documentation/compare/v3.4.0...v3.5.0
[3.4.0]: https://github.com/jonathanpah/hopper-documentation/compare/v3.3.7...v3.4.0
[3.3.7]: https://github.com/jonathanpah/hopper-documentation/compare/v3.2.0...v3.3.7
[3.2.0]: https://github.com/jonathanpah/hopper-documentation/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/jonathanpah/hopper-documentation/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/jonathanpah/hopper-documentation/releases/tag/v3.0.0
[0.1.1]: https://github.com/jonathanpah/hopper-documentation/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/jonathanpah/hopper-documentation/releases/tag/v0.1.0
