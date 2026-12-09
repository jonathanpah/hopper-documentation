# English package index

- [README](README.md): what the plugin writes, how it runs, requirements, installation, configuration, privacy, limits and tests.
- [Skill](skills/hopper-documentation/SKILL.md): when the skill triggers and the `pedido` command it runs.
- [Writing rules](skills/hopper-documentation/writing-rules.md) and [document templates](skills/hopper-documentation/templates.md): what the model receives to write documents 3 to 7.
- [Skill interface in Codex](skills/hopper-documentation/agents/openai.yaml).
- [Program](skills/hopper-documentation/scripts/hopper_documentation.py): hook, check, copy to document 2, secret redaction, model call, validation, writing and index.
- Adapters, 1 per tool, with history reading and the model call: [Claude Code](skills/hopper-documentation/scripts/claude_code.py), [Codex](skills/hopper-documentation/scripts/codex.py), [Grok Build](skills/hopper-documentation/scripts/grok_build.py) and [Antigravity](skills/hopper-documentation/scripts/antigravity.py).
- End-of-turn hooks: [Claude Code and Grok Build terminal](hooks/claude-code.json), [Codex](hooks/codex.json), [Grok Build editor](hooks/grok-build-editor.json) and [Antigravity](hooks.json).
- Plugin manifests: [Claude Code](.claude-plugin/plugin.json), [Codex](.codex-plugin/plugin.json), [Grok Build editor](.cursor-plugin/plugin.json) and [Antigravity](.antigravity-plugin/plugin.json).
- Marketplaces: [Claude Code](.claude-plugin/marketplace.json) and [Codex](.agents/plugins/marketplace.json).
- [Contributing](../CONTRIBUTING.md), [security policy](../SECURITY.md), [code of conduct](../CODE_OF_CONDUCT.md) and [MIT license](LICENSE).
- [Repository index](../index.md), with the specification, the tests and the changelog.

- [Português (Brasil)](../hopper-documentation-pt-br/index.md): the same plugin, with Portuguese texts, in the same version.
