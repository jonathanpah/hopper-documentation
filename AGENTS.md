# Mapa do repositório

- `hopper-documentation-pt-br/` e `hopper-documentation-en/` contêm os 2 pacotes completos do plugin. Os programas Python são iguais nos 2 pacotes, exceto a linha `LANGUAGE` de `hopper_documentation.py`.
- Cada pacote contém os 4 manifestos (`.claude-plugin/`, `.codex-plugin/`, `.cursor-plugin/` e `.antigravity-plugin/`), os catálogos do Claude Code e do Codex, os gatilhos em `hooks/` e em `hooks.json` (Antigravity) e a skill em `skills/hopper-documentation/`. O terminal e o editor do Grok Build carregam o plugin do Claude Code. O manifesto `.cursor-plugin/` e `hooks/grok-build-editor.json` servem só à instalação direta no editor.
- A skill contém `SKILL.md`, licença, `agents/openai.yaml`, regras de escrita, modelos e os programas em `scripts/`. O núcleo é `hopper_documentation.py`, e os adaptadores, 1 por ferramenta, são `claude_code.py`, `codex.py`, `grok_build.py` e `antigravity.py`.
- `.agents/plugins/marketplace.json` na raiz é o catálogo do Codex e aponta o pacote em português.
- `scripts/build.py` confere o inventário dos 2 pacotes, os programas iguais, os manifestos e os arquivos JSON. Ele não gera arquivos. `tests/test_build.py` testa o conferidor.
- `tests/` contém os testes do executor, com dados sintéticos e sem chamada a modelos. `tests/carregar.py` carrega o pacote escolhido por `HOPPER_DOCUMENTATION_PACOTE`.
- `SPEC.md` define os requisitos, as decisões e o inventário da versão 3.0.0. `aceite/` contém os testes congelados, o conferidor, os casos sintéticos, as avaliações de acionamento, o roteiro e o manifesto de integridade.
- `.github/` contém os modelos de contribuição e a verificação do GitHub, que roda os testes nos 2 pacotes.
- `README.md` escolhe o idioma, e `index.md` reúne a documentação técnica.

## Regras

- `SPEC.md`, `aceite/` e `.github/workflows/verificar.yml` são critérios congelados. Eles só mudam com autorização escrita do proprietário, com o `aceite/MANIFESTO.sha256` refeito e uma marca `criterios-v3.0.0-<n>` nova. Diante de um teste de aceite que reprova, corrija o pacote, nunca o teste.
- Toda mudança de código vale para os 2 pacotes. Mude o pacote em português e copie os programas para o pacote em inglês, trocando só a linha `LANGUAGE`.
- Antes de cada commit, rode `python3 scripts/build.py`, os testes do executor e os testes de aceite nos 2 pacotes, como no `README.md` de cada pacote.
- O repositório é público. Use só dados sintéticos. Históricos, diagnósticos e evidências reais ficam fora do Git, e o teste T55 procura e-mails, endereços IP, caminhos com nome de usuário e segredos.
- A pasta `docs-by-hopper-documentation/` na raiz, quando existe, é gravada pelo plugin, fica fora do Git e não se edita à mão.
- Não crie `CLAUDE.md`. As instruções do repositório ficam neste arquivo.

O programa, o conferidor e os testes usam Python 3.9 ou mais novo e só a biblioteca padrão.
