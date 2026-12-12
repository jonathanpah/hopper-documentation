# Registro de mudanças / Changelog

## 3.3.0

### Português

Corrige os 61 achados da revisão da 3.2.0 feita pelo GPT-6.3-Astra em 2026-12-12.

- O pedido conta só quando a chamada roda o programa. Um `echo` ou uma busca que cita o comando e as chamadas de subagentes do Claude Code não disparam rodada.
- Uma rodada a pedido não apaga mais o volume de uma mensagem que chegou durante ela, e a verificação seguinte não soma de novo o que a rodada já documentou.
- O pedido lido fica guardado até a rodada dele terminar, e uma verificação que acha outra em andamento deixa uma marca para a releitura. Assim, um pedido não se perde com um processo interrompido nem durante a cópia do 1º turno.
- A pasta de documentação, a subpasta de conversas e a pasta de cada conversa não podem ser links, e 2 caminhos da mesma pasta usam a mesma trava.
- Um cabeçalho de mensagem citado na conversa não muda mais a âncora do documento 2, e o documento 2 com quebras CRLF mantém os bytes anteriores.
- A resposta do redator passa pela ocultação antes de qualquer gravação, e a saída bruta é lida sem os escapes do JSON. A ocultação cobre também chaves `hf_` e `npm_` e o valor de um rótulo em negrito que é só o nome do campo.
- A validação exige a forma inteira da situação e uma mensagem do trecho novo na origem de cada item novo, e confere os identificadores do assunto.
- O diário de uma rodada fica até o índice ser reescrito, e a falha em uma parte seguinte diz até onde a rodada gravou.
- No Codex, o gatilho responde `{}`, como o Stop pede, e o identificador da conversa vem da 1ª linha do histórico quando o nome do arquivo não o traz.
- O comando `retomar` conta como cobertura o bloco "sem conteúdo novo relevante" do documento 3 e confere o código e a conversa do handoff.
- A colisão do código de 12 caracteres usa o identificador inteiro, e a cópia confere a conversa do documento 2 antes de acrescentar.
- Correções menores: volume de comandos na fila em lista e de tipos desconhecidos, troca de fonte do volume no editor do Grok Build, leitura do Codex sem reler o 1º MiB, linhas inválidas do histórico no motivo, fuso inválido, nome desconhecido em `executaveis`, busca sem resultado que criava a pasta de dados, saídas brutas em arquivo próprio com modo 0600, alvo de ferramenta em JSON e com retorno de carro, texto que cita uma notificação de tarefa, data do último gatilho preservada na rotação e pasta de dados em caminho relativo.
- Os testes de aceite e a verificação do GitHub ficaram mais estritos: decisão invertida e conversa sem redator no roteiro, origem e situação inteiras no conferidor, marcas e modos dos critérios, testes do executor obrigatórios e procura de segredos no texto inteiro.

### English

Fixes the 61 findings of the 3.2.0 review made by GPT-6.3-Astra on 2026-12-12.

- A request counts only when the call runs the program. An `echo` or a search that quotes the command and Claude Code subagent calls no longer start a run.
- A run on request no longer erases the volume of a message that arrived during it, and the next check does not count again what the run already documented.
- A request that was read stays saved until its run ends, and a check that finds another one in progress leaves a mark for a new read. A request is no longer lost to an interrupted process or during the first-turn copy.
- The documentation folder, the conversations subfolder and each conversation folder cannot be links, and 2 paths to the same folder use the same lock.
- A message header quoted in the conversation no longer changes the anchor of document 2, and a document 2 with CRLF line breaks keeps its earlier bytes.
- The writer's answer goes through masking before any write, and the raw output is read without JSON escapes. Masking also covers `hf_` and `npm_` keys and the value of a bold label that is only the field name.
- Validation requires the whole status form and a message from the new segment in the source of each new item, and checks the identifiers in the subject.
- A run's journal stays until the index is rewritten, and a failure in a later part says how far the run got.
- In Codex, the hook answers `{}`, as Stop asks, and the conversation identifier comes from the first line of the history when the file name does not carry it.
- The `retomar` command counts the "no relevant new content" block of document 3 as coverage and checks the handoff's code and conversation.
- A collision of the 12-character code uses the whole identifier, and the copy checks the conversation of document 2 before appending.
- Minor fixes: volume of queued commands written as a list and of unknown block types, change of volume source in the Grok Build editor, Codex reads without rereading the first MiB, invalid history lines in the reason, invalid time zone, unknown name in `executaveis`, a search without a match that created the data folder, raw outputs in their own file with mode 0600, tool targets in JSON and with carriage return, text that quotes a task notification, last hook date kept across log rotation and a relative data folder path.
- The acceptance tests and the GitHub check are stricter: inverted decision and conversation without a writer in the script, whole source and status in the checker, tags and modes of the criteria, required executor tests and secret search in the whole text.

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
