# Repository map

## For users

- [README](../README.md) ([Português](README.pt-br.md)): what the plugin writes, how it runs, installation, configuration, privacy and limits.
- [CHANGELOG](../CHANGELOG.md): release notes.
- [Install script](../hopper-documentation/install.sh): installs or upgrades the plugin in every supported tool with 1 command.
- [Demo](demo.gif) shown at the top of the README, recorded with [VHS](https://github.com/charmbracelet/vhs) from [demo.tape](demo.tape).
- [Skill](../hopper-documentation/skills/hopper-documentation/SKILL.md): when the skill triggers and the `request` and `resume` commands it runs.
- What the writer model receives for documents 3 to 7: [writing rules](../hopper-documentation/skills/hopper-documentation/writing-rules.md) and [templates](../hopper-documentation/skills/hopper-documentation/templates.md), and their Portuguese versions, [writing-rules.pt-br.md](../hopper-documentation/skills/hopper-documentation/writing-rules.pt-br.md) and [templates.pt-br.md](../hopper-documentation/skills/hopper-documentation/templates.pt-br.md).

## Code

- [Plugin package](../hopper-documentation/): the 4 manifests, the 2 marketplaces, the end-of-turn hooks, the skill, the [package README](../hopper-documentation/README.md) and the Codex listing images.
- [Core](../hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py) and one adapter per tool: [Claude Code](../hopper-documentation/skills/hopper-documentation/scripts/claude_code.py), [Codex](../hopper-documentation/skills/hopper-documentation/scripts/codex.py), [Grok Build](../hopper-documentation/skills/hopper-documentation/scripts/grok_build.py) and [Antigravity](../hopper-documentation/skills/hopper-documentation/scripts/antigravity.py).

## Specification and tests

- [Specification](../dev/SPEC.md): requirements, design decisions, formats and how each requirement is tested.
- [Acceptance tests](../dev/acceptance/tests/), one or more per requirement, with the [test cases](../dev/acceptance/cases/) they use.
- [Documentation checker](../dev/acceptance/checker.py), [trigger evals](../dev/acceptance/evals.py), [expected volume of a history](../dev/acceptance/volume.py), [manual scenario](../dev/acceptance/scenario.json) and [test environment](../dev/acceptance/environment.json).
- [Manifest of pinned files](../dev/acceptance/MANIFEST.sha256).
- [Unit tests](../dev/tests/): adapters, core and command parsing, without calling any model.
- [Release history](../dev/HISTORY.md): detailed notes of every release up to 3.3.7.

## Project

- [AGENTS.md](../AGENTS.md): layout and rules for anyone, person or AI assistant, who changes the repository.
- [CI workflow](../.github/workflows/ci.yml) and [Dependabot settings](../.github/dependabot.yml).
- [Contributing](../.github/CONTRIBUTING.md), [security policy](../.github/SECURITY.md), [code of conduct](../.github/CODE_OF_CONDUCT.md) and [MIT license](../LICENSE).
- [Bug report](../.github/ISSUE_TEMPLATE/bug-report.yml), [change proposal](../.github/ISSUE_TEMPLATE/change-proposal.yml) and [pull request](../.github/pull_request_template.md) templates.

All test data is synthetic: cases written by hand and histories captured from test conversations with fixed messages, sanitized before they are committed. Real histories and evidence stay out of the repository.
