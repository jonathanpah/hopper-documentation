# Document index / Índice documental

- [README](README.md) and [README em português](README.pt-br.md): what the plugin writes, how it runs, requirements, installation, configuration, privacy, limits and tests / o que o plugin grava, como roda, requisitos, instalação, configuração, privacidade, limites e testes.
- [Plugin](hopper-documentation/): the 4 manifests, the 2 marketplaces, the end-of-turn hooks and the skill / os 4 manifestos, os 2 catálogos, os gatilhos de fim de turno e a skill.
- [Skill](hopper-documentation/skills/hopper-documentation/SKILL.md): when the skill triggers and the `pedido` and `retomar` commands it runs / quando a skill dispara e os comandos `pedido` e `retomar` que ela roda.
- What the model receives to write documents 3 to 7 / o que o modelo recebe para escrever os documentos 3 a 7: [writing rules](hopper-documentation/skills/hopper-documentation/writing-rules.md) and [templates](hopper-documentation/skills/hopper-documentation/templates.md); [regras de escrita](hopper-documentation/skills/hopper-documentation/regras-de-escrita.md) e [modelos](hopper-documentation/skills/hopper-documentation/modelos.md).
- [Program / Programa](hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py) and its adapters, 1 per tool / e os adaptadores, 1 por ferramenta: [Claude Code](hopper-documentation/skills/hopper-documentation/scripts/claude_code.py), [Codex](hopper-documentation/skills/hopper-documentation/scripts/codex.py), [Grok Build](hopper-documentation/skills/hopper-documentation/scripts/grok_build.py) and [Antigravity](hopper-documentation/skills/hopper-documentation/scripts/antigravity.py).
- [Specification / Especificação](SPEC.md): requirements, decisions and acceptance criteria of version 3.0.0, in Portuguese / requisitos, decisões e critérios de aceite da versão 3.0.0.
- [Repository map / Mapa do repositório](AGENTS.md): instructions for people and agents who change this repository, in Portuguese / instruções para quem altera este repositório.
- [Changelog / Registro de mudanças](CHANGELOG.md).
- [Executor tests / Testes do executor](tests/): adapters, core and commands, without calling any model / adaptadores, núcleo e comandos, sem chamar nenhum modelo.
- [Frozen acceptance tests / Testes de aceite congelados](aceite/testes/), [checker / conferidor](aceite/conferir.py), [acceptance script / roteiro de aceite](aceite/roteiro.json), [trigger evaluations / avaliações de acionamento](aceite/avaliacoes.py), [expected volume of a history / volume esperado de um histórico](aceite/volume.py), [U1 environment / ambiente de U1](aceite/ambiente-u1.json), [synthetic cases / casos sintéticos](aceite/casos/) and [checksums / somas de conferência](aceite/MANIFESTO.sha256).
- [GitHub check / Verificação do GitHub](.github/workflows/verificar.yml).
- [Bug report](.github/ISSUE_TEMPLATE/bug-report.yml), [change proposal](.github/ISSUE_TEMPLATE/change-proposal.yml) and [pull request template](.github/pull_request_template.md): shared GitHub templates / modelos do GitHub.
- [Contributing](CONTRIBUTING.md), [Security Policy](SECURITY.md), [Code of Conduct](CODE_OF_CONDUCT.md) and [MIT License](LICENSE). Em português: [como contribuir](CONTRIBUTING.pt-br.md), [política de segurança](SECURITY.pt-br.md) e [código de conduta](CODE_OF_CONDUCT.pt-br.md).

The tests use synthetic data only. Real histories and evidence stay out of the repository. The index of the documentation the plugin writes lives in each documented project, apart from this technical index.

Os testes usam só dados sintéticos. Históricos e evidências reais ficam fora do repositório. O índice da documentação que o plugin grava fica em cada projeto documentado, separado deste índice técnico.
