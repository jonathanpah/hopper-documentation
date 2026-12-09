# Índice do pacote em português

- [README](README.md): o que o plugin grava, como roda, requisitos, instalação, configuração, privacidade, limites e testes.
- [Skill](skills/hopper-documentation/SKILL.md): quando a skill aciona e o comando `pedido` que ela roda.
- [Regras de escrita](skills/hopper-documentation/regras-de-escrita.md) e [modelos dos documentos](skills/hopper-documentation/modelos.md): o que o modelo recebe para escrever os documentos 3 a 7.
- [Interface da skill no Codex](skills/hopper-documentation/agents/openai.yaml).
- [Programa](skills/hopper-documentation/scripts/hopper_documentation.py): gatilho, verificação, cópia para o documento 2, ocultação de segredos, chamada ao modelo, validação, gravação e índice.
- Adaptadores, 1 por ferramenta, com a leitura do histórico e a chamada ao modelo: [Claude Code](skills/hopper-documentation/scripts/claude_code.py), [Codex](skills/hopper-documentation/scripts/codex.py), [Grok Build](skills/hopper-documentation/scripts/grok_build.py) e [Antigravity](skills/hopper-documentation/scripts/antigravity.py).
- Gatilhos de fim de turno: [Claude Code e Grok Build, terminal e editor](hooks/claude-code.json), [Codex](hooks/codex.json) e [Antigravity](hooks.json). O [gatilho do plugin próprio do editor do Grok Build](hooks/grok-build-editor.json) fica para quem instala o pacote direto no editor. A instalação pelo Claude Code não o usa.
- Manifestos do plugin: [Claude Code e Grok Build](.claude-plugin/plugin.json), [Codex](.codex-plugin/plugin.json), [plugin próprio do editor do Grok Build](.cursor-plugin/plugin.json) e [Antigravity](.antigravity-plugin/plugin.json).
- Catálogos: [Claude Code](.claude-plugin/marketplace.json) e [Codex](.agents/plugins/marketplace.json).
- [Como contribuir](CONTRIBUTING.md), [política de segurança](SECURITY.md), [código de conduta](CODE_OF_CONDUCT.md) e [licença MIT](LICENSE).
- [Índice do repositório](../index.md), com a especificação, os testes e o registro de mudanças.

- [English](../hopper-documentation-en/index.md): o mesmo plugin, com textos em inglês, na mesma versão.
