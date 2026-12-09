# Document index / Índice documental

- [README](README.md): language selection / escolha do idioma.
- [English package](hopper-documentation-en/index.md) and [pacote em português](hopper-documentation-pt-br/index.md): plugin, installation, use, configuration, privacy and limits / plugin, instalação, uso, configuração, privacidade e limites.
- [Specification / Especificação](SPEC.md): requirements, decisions and acceptance criteria of version 3.0.0, in Portuguese / requisitos, decisões e critérios de aceite da versão 3.0.0.
- [Repository map / Mapa do repositório](AGENTS.md): instructions for people and agents who change this repository, in Portuguese / instruções para quem altera este repositório.
- [Changelog / Registro de mudanças](CHANGELOG.md).
- [Package check / Conferência dos pacotes](scripts/build.py): inventory, identical code in both packages, manifests and JSON files / inventário, código igual nos 2 pacotes, manifestos e arquivos JSON.
- [Executor tests / Testes do executor](tests/): adapters, core, commands and package check, without calling any model / adaptadores, núcleo, comandos e conferência dos pacotes, sem chamar nenhum modelo.
- [Frozen acceptance tests / Testes de aceite congelados](aceite/testes/), [checker / conferidor](aceite/conferir.py), [acceptance script / roteiro de aceite](aceite/roteiro.json), [trigger evaluations / avaliações de acionamento](aceite/avaliacoes.py), [expected volume of a history / volume esperado de um histórico](aceite/volume.py), [U1 environment / ambiente de U1](aceite/ambiente-u1.json), [synthetic cases / casos sintéticos](aceite/casos/) and [checksums / somas de conferência](aceite/MANIFESTO.sha256).
- [GitHub check / Verificação do GitHub](.github/workflows/verificar.yml).
- [Bug report](.github/ISSUE_TEMPLATE/bug-report.yml), [change proposal](.github/ISSUE_TEMPLATE/change-proposal.yml) and [pull request template](.github/pull_request_template.md): shared GitHub templates / modelos do GitHub.
- [Contributing](CONTRIBUTING.md), [Security Policy](SECURITY.md), [Code of Conduct](CODE_OF_CONDUCT.md) and [MIT License](LICENSE). No pacote em português ficam [como contribuir](hopper-documentation-pt-br/CONTRIBUTING.md), [política de segurança](hopper-documentation-pt-br/SECURITY.md) e [código de conduta](hopper-documentation-pt-br/CODE_OF_CONDUCT.md).

The tests use synthetic data only. Real histories and evidence stay out of the repository. The index of the documentation the plugin writes lives in each documented project, apart from this technical index.

Os testes usam só dados sintéticos. Históricos e evidências reais ficam fora do repositório. O índice da documentação que o plugin grava fica em cada projeto documentado, separado deste índice técnico.
