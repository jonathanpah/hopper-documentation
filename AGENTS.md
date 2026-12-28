# AGENTS.md

Instructions for people and AI coding assistants who change this repository. Read [dev/SPEC.md](dev/SPEC.md) before changing behavior: it is the source of truth, and each requirement there names how it is verified.

## Layout

- `hopper-documentation/` is the plugin package and holds only what an installation uses: the 4 manifests (`.claude-plugin/`, `.codex-plugin/`, `.cursor-plugin/` and `.antigravity-plugin/`), the Claude Code and Codex marketplaces, the hooks in `hooks/` and `hooks.json` (Antigravity), the skill in `skills/hopper-documentation/` and `install.sh`, the installer (SPEC, R64). It also holds a short `README.md`, a copy of the security policy, `.codexignore` and the Codex listing images in `assets/`, which plugin directories and scanners look for in the package (SPEC, C38).
  - The Codex manifest declares no hook. The `codex-hook` command copies the group in `hooks/codex.json` to the account's `hooks.json`, so that Codex does not ask for approval on every version (SPEC, C35).
  - The Grok Build terminal and editor load the Claude Code plugin. `.cursor-plugin/` and `hooks/grok-build-editor.json` exist only for a direct install in the editor.
- The skill holds `SKILL.md`, its license, `agents/openai.yaml`, the writing rules and templates in English (`writing-rules.md`, `templates.md`) and Portuguese (`writing-rules.pt-br.md`, `templates.pt-br.md`), and the program in `scripts/`: the core, `hopper_documentation.py`, and one adapter per tool, `claude_code.py`, `codex.py`, `grok_build.py` and `antigravity.py`.
- The document language comes from the `language` key of `config.json`, `en` by default. An existing documentation folder keeps its language. The fixed texts of both languages are in `TEXTS`, in the core.
- `.agents/plugins/marketplace.json` is the Codex marketplace and points at the package.
- `dev/` holds what building and testing need and an installation does not:
  - `dev/SPEC.md`, the specification.
  - `dev/acceptance/`, the acceptance tests, the documentation checker, the test cases, the trigger evals, the manual scenario and `MANIFEST.sha256`. `tests/harness.py` runs the program with shorter waits, lower limits and injected interruptions, so the program carries no test code.
  - `dev/tests/`, the unit tests. `load.py` loads the package in the language of `HOPPER_DOCUMENTATION_LANGUAGE` (`en` by default).
  - `dev/HISTORY.md`, the detailed notes of every release up to 3.3.7.
- `.github/` holds CI, the Dependabot settings for the GitHub Actions, the issue and pull request templates, and the contributing guide, security policy and code of conduct. `hopper-documentation/SECURITY.md` is a copy of `.github/SECURITY.md`, and a test keeps them equal.
- `docs/` holds the Portuguese README, the repository map (`docs/index.md`) and the README demo, `demo.gif`, with the [VHS](https://github.com/charmbracelet/vhs) tape that records it, `demo.tape`.
- The root holds only the package, `README.md`, `LICENSE`, `CHANGELOG.md`, this file, `.gitignore`, `ruff.toml` (ruff settings) and the folders above. A new file goes in the folder for its purpose, never in the root.

## Rules

- **Pinned files.** `dev/SPEC.md`, `dev/acceptance/` and `.github/workflows/ci.yml` are pinned by `dev/acceptance/MANIFEST.sha256` (SPEC, section 11). After changing any of them, regenerate the manifest with the command in that section. When an acceptance test fails, fix the program, not the test. A test changes only when its requirement changes or the test itself is wrong, and the pull request says which.
- **Merging and releases.** Contributors open pull requests; only the maintainer merges and tags. The maintainer's own AI assistants, working under the maintainer's account, have a standing authorization: once the maintainer has approved a piece of work, they may change the pinned files to implement it, regenerate the manifest, squash-merge the pull request into `main` once CI passes, push the release tag and publish the release with `hopper-documentation/install.sh` attached as the `install.sh` asset, without asking again. Anything destructive outside this flow, or a change of direction, needs the maintainer's decision.
- **Tests.** Before each commit, run the unit tests and the acceptance tests in both languages (`HOPPER_DOCUMENTATION_LANGUAGE=en` and `pt-br`), as in the Development section of the README.
- **Data.** The repository is public. Use only synthetic data, including captures of test conversations, which are sanitized before they are committed (SPEC, C29). Real histories, diagnostics and evidence stay out of Git. `test_repository.py` scans every tracked file for email addresses, IP addresses, home paths with a user name and secrets.
- **Identity.** Use your own git identity. Commits made for the maintainer, by the maintainer's assistants, use the name `Jonathan Honorio` and the maintainer's GitHub no-reply email, never a personal address. Machines, accounts and SSH aliases appear only with generic names.
- **Public text.** The changelog, release notes, commit messages and pull requests are for readers who do not know this repository. They carry no links to AI conversations and no internal codes, such as requirement or decision numbers. A work branch is deleted once its pull request is merged.
- **Language.** Code, comments, tests, commit messages and repository documents are in English. Portuguese appears only in the Portuguese fixed texts, writing rules and templates, in `docs/README.pt-br.md`, and in test data that exercises Portuguese documents.
- A `docs-by-hopper-documentation/` folder in the root, when present, is written by the plugin, stays out of Git and is never edited by hand.
- Do not create `CLAUDE.md`. Repository instructions live in this file.

The program, the checker and the tests use Python 3.9 or newer and only the standard library.
