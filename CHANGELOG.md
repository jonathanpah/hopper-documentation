# Registro de mudanças / Changelog

## 3.2.0

### Português

- Comando `retomar`, só de leitura. Ele mostra a conversa da pasta com a última mensagem mais nova, ou a indicada por `--conversa <código>`, com o assunto, o estado atual, o próximo passo e o caminho do handoff, e lista as outras conversas. Ele diz se o handoff cobre a última mensagem e, quando não cobre, manda rodar `pedido --conversa <código>` antes de seguir. Ele não grava nada e não chama modelo.
- A skill roda o `retomar` quando o usuário pede para continuar ou retomar o trabalho de outra conversa ou sessão, como em "vamos continuar" ou "onde paramos?". Pedir para seguir uma tarefa em andamento na própria conversa não dispara a skill.

### English

- New read-only `retomar` command. It shows the conversation in the folder with the newest last message, or the one given by `--conversa <code>`, with its subject, current state, next step and the path of its handoff, and lists the other conversations. It says whether the handoff covers the last message and, when it does not, tells the AI to run `pedido --conversa <code>` before it continues. It writes nothing and does not call a model.
- The skill runs `retomar` when the user asks to continue or resume the work of an earlier conversation or session, as in "let's continue" or "where did we stop?". Asking to go on with a task already in progress in this conversation does not trigger the skill.

## 3.1.0

### Português

- A ocultação cobre também chaves `glpat-`, `rk_live_`, `rk_test_` e `xapp-`, webhooks do Slack e endereços com senha sem usuário, como `redis://:senha@`. As saídas brutas do redator guardadas na pasta de dados passam pela mesma ocultação, inclusive a chave logo depois de uma quebra de linha escrita em JSON.
- Uma mensagem com uma marca de bloco da entrada do redator, como `</trecho_novo>`, não fecha mais o bloco.
- Um item grande que não cabe no teto das listas enviadas ao redator fica de fora, e a fila segue para os próximos.
- No modo em inglês, a origem escrita como `M3-<código> to M7-<código>` vale como a faixa `M3-<código> a M7-<código>`.
- No Antigravity, o gatilho responde `{"decision": "stop"}`, como a documentação dos gatilhos pede.
- No 1º turno de uma conversa, a verificação já a copia para o documento 2 e a põe no documento 1, sem o modelo.
- A conversa parada há 30 minutos com volume pendente ganha 1 rodada na verificação de qualquer conversa da conta. Com 5 mil tokens estimados ou mais, a rodada chama o modelo; abaixo disso, só copia. O turno da conversa que termina durante essa rodada espera por ela, e o pedido do turno não se perde.
- `pedido --conversa <código>` documenta a outra conversa antes de responder e devolve o caminho do handoff dela.
- A cópia de uma conversa longa deixou de crescer com o quadrado do tamanho.

### English

- Masking also covers `glpat-`, `rk_live_`, `rk_test_` and `xapp-` keys, Slack webhooks and addresses with a password and no user, such as `redis://:password@`. The writer's raw outputs kept in the data folder go through the same masking, including a key right after a line break written in JSON.
- A message with a block tag of the writer's input, such as `</trecho_novo>`, no longer closes the block.
- A large item that does not fit the cap of the lists sent to the writer stays out, and the queue moves on to the next ones.
- In English mode, a source written as `M3-<code> to M7-<code>` counts as the range `M3-<code> a M7-<code>`.
- In Antigravity, the hook answers `{"decision": "stop"}`, as the hooks documentation asks.
- In the 1st turn of a conversation, the check already copies it to document 2 and lists it in document 1, without the model.
- A conversation stopped for 30 minutes with pending volume gets 1 round in the check of any conversation in the account. With 5 thousand estimated tokens or more, the round calls the model; below that, it only copies. A turn of that conversation that ends during this round waits for it, so the turn's request is not lost.
- `pedido --conversa <code>` documents the other conversation before it answers and returns the path of its handoff.
- Copying a long conversation no longer grows with the square of its size.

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
