# Registro de mudanças / Changelog

## 3.0.0

### Português

- 1 plugin, com 1 skill, substitui o `hopper-documentation-anth` 2.1.0, o `hopper-documentation-openai` 2.1.0 e o `hopper-documentation` 0.1.1. Ele roda no Claude Code, no Codex, no Grok Build (terminal e editor) e no Antigravity.
- 1 pacote só, `hopper-documentation/`, para os 2 idiomas. Os documentos saem em inglês, ou em português com `"idioma": "pt-br"` em `config.json`. Uma pasta que já tem documentos mantém o idioma deles.
- Cada conversa fica documentada em 7 documentos na pasta `docs-by-hopper-documentation/` do projeto. Os documentos 1, 4, 5 e 6 são da pasta e reúnem as conversas de todas as ferramentas. Os documentos 2, 3 e 7 ficam em 1 pasta por conversa.
- O gatilho de fim de turno de cada ferramenta substitui o gatilho `PreCompact`. Ele inicia uma verificação em processo separado, e a rodada roda quando o volume pendente passa de 150 mil tokens estimados.
- O pedido pela skill responde com 1 linha e não espera. A rodada roda no fim da resposta. O pedido também documenta outra conversa pelo código do índice. A skill dispara só quando o usuário pede de forma explícita para documentar a conversa, salvar o progresso ou fazer um handoff.
- O modelo do mesmo fabricante da ferramenta escreve os documentos 3 a 7. Os padrões são `claude-sonnet-5-5`, `gpt-6-luna` e `grok-4.6`, com esforço `high`, e `gemini-4-hydrogen-high`. O campo `redatores` de `config.json` troca o modelo e o esforço de cada ferramenta. A linha "Redator" do handoff diz qual modelo escreveu e avisa quando a ferramenta informa outro modelo.
- Em pastas grandes, as decisões, as funções e as pendências enviadas ao modelo têm um teto de caracteres, com prioridade para os itens movidos mais recentemente. Os itens fora do teto continuam nos documentos.
- 1 pasta de dados comum, em `~/.local/state/hopper-documentation/`, com `config.json` (`idioma`, `limite_tokens`, `limites_por_pasta`, `executaveis` e `redatores`) e os registros de verificações e rodadas. O comando `config` mostra a data do último gatilho de cada ferramenta.
- As pastas da versão 2.x continuam com os mesmos arquivos e a mesma numeração. Uma conversa do Codex documentada em `docs-by-hopper-documentation-openai/` ganha uma pasta nova em `docs-by-hopper-documentation/`.
- Os critérios de aceite ficam congelados em `aceite/`, e a verificação do GitHub roda os testes nos 2 idiomas, em Linux e macOS, com Python 3.9 e 3.13.
- Removidos o programa, os gatilhos, a documentação e os testes da versão 0.1.1.

### English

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

As versões 2.x ficaram nos repositórios `jonathanpah/hopper-documentation-anth` e `jonathanpah/hopper-documentation-openai`, cada um com o próprio registro de mudanças.

Versions 2.x lived in the `jonathanpah/hopper-documentation-anth` and `jonathanpah/hopper-documentation-openai` repositories, each with its own changelog.

## 0.1.1

Nome de exibição do plugin fixado em `hopper-documentation`, igual ao nome da skill e ao identificador usado nas CLIs. Sem alterações na skill, no programa ou nos hooks.

Plugin display name fixed to `hopper-documentation`, matching the skill name and CLI identifier. No changes to the skill, program, or hooks.

## 0.1.0

Primeira versão, com handoffs em `docs-by-hopper-documentation` e o gatilho `PreCompact` compartilhado pelo Claude Code e pelo Codex.

First version, with handoffs in `docs-by-hopper-documentation` and the `PreCompact` hook shared by Claude Code and Codex.
