# Mapa do repositório

- `hopper-documentation/` é o pacote do plugin e tem só o que a instalação usa: os 4 manifestos (`.claude-plugin/`, `.codex-plugin/`, `.cursor-plugin/` e `.antigravity-plugin/`), os catálogos do Claude Code e do Codex, os gatilhos em `hooks/` e em `hooks.json` (Antigravity) e a skill em `skills/hopper-documentation/`. O manifesto do Codex não aponta gatilho. O comando `gatilho-codex` copia o grupo de `hooks/codex.json` para o `hooks.json` da conta, para que o Codex não peça aprovação a cada versão (C35). O terminal e o editor do Grok Build carregam o plugin do Claude Code. O manifesto `.cursor-plugin/` e `hooks/grok-build-editor.json` servem só à instalação direta no editor.
- A skill contém `SKILL.md`, licença, `agents/openai.yaml`, as regras de escrita e os modelos nos 2 idiomas e os programas em `scripts/`. O núcleo é `hopper_documentation.py`, e os adaptadores, 1 por ferramenta, são `claude_code.py`, `codex.py`, `grok_build.py` e `antigravity.py`.
- O idioma dos documentos vem da chave `idioma` de `config.json`, com padrão `en`. Uma pasta de documentação que já existe mantém o idioma dela. Os textos fixos dos 2 idiomas ficam em `TEXTOS`, no núcleo.
- `.agents/plugins/marketplace.json` na raiz é o catálogo do Codex e aponta o pacote.
- `dev/` guarda o material de construção e verificação, que a instalação não usa: `dev/SPEC.md`, `dev/aceite/` e `dev/tests/`.
- `dev/tests/` contém os testes do executor, com dados sintéticos e sem chamada a modelos. `dev/tests/carregar.py` carrega o pacote e usa o idioma de `HOPPER_DOCUMENTATION_IDIOMA`, com padrão `pt-br`.
- `dev/SPEC.md` define os requisitos, as decisões e o inventário, escritos para a versão 3.0.0 e atualizados a cada versão seguinte. `dev/aceite/` contém os testes congelados, o conferidor, os casos de teste (escritos à mão ou capturados de conversas de teste e saneados, C29), as avaliações de acionamento, o roteiro e o manifesto de integridade. `dev/aceite/testes/executar.py` roda o programa nos testes com as esperas, os limites e as interrupções trocados, sem código de teste no programa.
- `.github/` contém o guia de contribuição, a política de segurança e o código de conduta, cada um com os 2 idiomas no mesmo arquivo, os modelos de issue e de PR e a verificação do GitHub, que roda os testes nos 2 idiomas.
- `README.md` explica o plugin em inglês, e `docs/README.pt-br.md`, em português. `docs/index.md` reúne a documentação técnica.
- Na raiz ficam só o pacote, `README.md`, `LICENSE`, `CHANGELOG.md`, este arquivo, o `.gitignore` e as pastas `.agents/`, `.github/`, `dev/` e `docs/`. Um arquivo novo vai para a pasta da função dele, nunca para a raiz.

## Regras

- `dev/SPEC.md`, `dev/aceite/` e `.github/workflows/verificar.yml` são critérios congelados. Eles só mudam com autorização escrita do proprietário, com o `dev/aceite/MANIFESTO.sha256` refeito e uma marca `criterios-v3.0.0-<n>` nova. Diante de um teste de aceite que reprova, corrija o pacote, nunca o teste.
- Autorização permanente do proprietário, de 2026-12-11: já estão autorizadas as mudanças em `dev/SPEC.md`, `dev/aceite/` e `.github/workflows/verificar.yml` que implementam um pedido dele, com o manifesto refeito e a marca `criterios-v3.0.0-<n>` nova. Depois que o aceite passa, também estão autorizados incorporar o PR à `main` por squash e enviar a marca da versão. Qualquer outra ação no GitHub continua pedindo autorização, e a regra de corrigir o pacote, nunca o teste, continua valendo.
- Antes de cada commit, rode os testes do executor e os testes de aceite nos 2 idiomas, como na seção de testes do `README.md`.
- O repositório é público. Use só dados sintéticos, inclusive nas capturas de conversas de teste, saneadas antes do commit (C29). Históricos, diagnósticos e evidências reais ficam fora do Git, e o teste T55 procura e-mails, endereços IP, caminhos com nome de usuário e segredos.
- Os commits e as marcas usam o nome `Jonathan Honorio` e o e-mail privado do GitHub, que o comando `gh api user --jq '"\(.id)+\(.login)" + "@users.noreply.github.com"'` mostra. A incorporação por squash feita pelo GitHub usa o e-mail definido nas configurações de e-mail da conta, e `gh pr merge --author-email` recusa o e-mail privado. Nomes de máquinas, contas e aliases de SSH aparecem só com nomes genéricos, como o MacBook de teste e as contas A e B do Linux.
- A pasta `docs-by-hopper-documentation/` na raiz, quando existe, é gravada pelo plugin, fica fora do Git e não se edita à mão.
- Não crie `CLAUDE.md`. As instruções do repositório ficam neste arquivo.

O programa, o conferidor e os testes usam Python 3.9 ou mais novo e só a biblioteca padrão.
