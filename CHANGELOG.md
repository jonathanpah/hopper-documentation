# Registro de mudanças / Changelog

## 3.3.7

### Português

O Codex deixa de pedir a aprovação do gatilho a cada versão. O Codex prende a aprovação do gatilho de um plugin aos arquivos do plugin, e toda versão nova muda esses arquivos. O gatilho do Codex sai de dentro do plugin e passa ao `~/.codex/hooks.json` da conta, com um caminho fixo pelo link `atual`, e o Codex guarda a aprovação dele pelo texto do comando, que não muda entre versões.

- Comando novo `gatilho-codex`, que põe o gatilho no `hooks.json` da conta, com uma cópia do arquivo anterior e sem mudar os outros gatilhos. `gatilho-codex --remover` tira só o gatilho deste plugin.
- Na instalação ou na atualização a partir da 3.3.6 ou mais antiga, rode `gatilho-codex` 1 vez e aprove o gatilho em `/hooks` pela última vez.
- Em troca, o Codex deixa de pedir uma nova revisão do programa quando uma versão nova o muda.

### English

Codex no longer asks to approve the hook on every version. Codex ties the approval of a plugin's hook to the plugin's files, and every new version changes those files. The Codex hook moves out of the plugin into the account's `~/.codex/hooks.json`, with a fixed path through the `atual` link, and Codex keeps its approval by the command text, which does not change between versions.

- New `gatilho-codex` command, which puts the hook in the account's `hooks.json`, keeps a copy of the previous file and leaves the other hooks unchanged. `gatilho-codex --remover` takes out only this plugin's hook.
- When you install, or update from 3.3.6 or older, run `gatilho-codex` once and approve the hook in `/hooks` one last time.
- In exchange, Codex no longer asks you to review the program again when a new version changes it.

## 3.3.6

### Português

Não muda o comportamento do plugin nem a instalação. A raiz do repositório fica só com o plugin, o `README.md`, a licença, este registro, o `AGENTS.md` e as pastas. A spec, os critérios de aceite e os testes passam para `dev/`. O README em português e o índice técnico passam para `docs/`. O guia de contribuição, a política de segurança e o código de conduta passam para `.github/`, cada um com o inglês e o português no mesmo arquivo.

### English

Does not change the plugin's behavior or installation. The repository root keeps only the plugin, `README.md`, the license, this changelog, `AGENTS.md` and the folders. The spec, the acceptance criteria and the tests move to `dev/`. The Portuguese README and the technical index move to `docs/`. The contributing guide, the security policy and the code of conduct move to `.github/`, each with English and Portuguese in the same file.

## 3.3.5

### Português

Não muda o comportamento do plugin. Os critérios e os exemplos de teste deixam de citar a máquina, as contas e os aliases de acesso remoto do mantenedor, que passam a ter nomes genéricos. Os exemplos do comando `retomar` passam ao tema de uma biblioteca.

### English

Does not change the plugin's behavior. The criteria and test examples no longer name the maintainer's machine, accounts and remote access aliases, which now have generic names. The `retomar` command examples now use a library theme.

## 3.3.4

### Português

Corrige as 6 pioras que a última revisão, a da 3.3.3, apontou (E01 a E06). 2 correções da 3.3.3 saíram, porque trouxeram pioras maiores que o defeito que corrigiam.

- No código do Codex, a leitura de expressão regular saiu. A divisão antes de um comentário não faz mais o exemplo do comentário contar como pedido. Volta o limite: a aspa dentro de uma expressão regular pode esconder a chamada seguinte.
- Na saída bruta, os escapes do JSON voltam a ser desfeitos como na 3.3.2, e a senha escrita com aspas ou tabulação em código Unicode, ou em um endereço com só 1 das barras escapada, volta a ser ocultada. O escape das aspas dentro de um valor segue sem fechar o valor. Volta o limite: uma barra literal antes de `/` pode sair diferente no diagnóstico.
- No Codex, a rodada copia e dá baixa pela mesma leitura, mesmo quando outra verificação avança no meio, e o turno interrompido sem nenhum item volta a ser copiado.
- No comando do pedido, a cerquilha depois de um separador escapado não abre comentário, as crases seguem a regra de escape do shell, cada `o` de um grupo de opções leva 1 argumento, e o código calculado só invalida o pedido quando é o último.
- O diário da 3.3.0 só é aplicado na pasta em que o resumo do intervalo já foi gravado. O diário da 3.3.2 não repete a mudança já feita. A origem de uma mudança que é o próprio item sai.
- No editor do Grok Build, a posição gravada pela 3.3.2 vale na troca de fonte. No aceite, a mensagem de papel `tool` não é a resposta final.

### English

Fixes the 6 regressions that the last review, of 3.3.3, pointed out (E01 to E06). 2 fixes of 3.3.3 were withdrawn, because they brought regressions larger than the defect they fixed.

- In Codex code, regular expression reading was removed. A division before a comment no longer makes the example in the comment count as a request. The limit returns: a quote inside a regular expression can hide the next call.
- In the raw output, JSON escapes are undone again as in 3.3.2, and a password written with quotes or a tab as Unicode escapes, or in an address with only 1 escaped slash, is redacted again. An escaped quote inside a value still does not close the value. The limit returns: a literal backslash before `/` may come out different in the diagnostic.
- In Codex, the run copies and clears by the same read, even when another check advances in the middle, and an interrupted turn with no items is copied again.
- In the request command, a hash after an escaped separator does not open a comment, backticks follow the shell escape rule, each `o` in an option group takes 1 argument, and a computed code only invalidates the request when it is the last one.
- A journal from 3.3.0 is only applied in the folder where the summary of its range was already written. A journal from 3.3.2 does not repeat a change already made. A change source that is the item itself is dropped.
- In the Grok Build editor, a position saved by 3.3.2 is valid when the source switches. In acceptance, a message with the `tool` role is not the final answer.

## 3.3.3

### Português

Corrige o que a revisão da 3.3.2, feita pelo GPT-6.3-Astra em 2026-12-12, apontou: 14 defeitos novos (D01 a D14) e as variantes dos itens abertos que acontecem no uso normal.

- No comando do pedido, `&>` e `&>>` são redirecionamentos, a substituição de comando é parte da palavra em que aparece, as aspas `$'...'` têm os escapes do bash, e o shell com opções agrupadas, como `bash -eo pipefail -c`, volta a valer. O texto que cita o pedido depois de um redirecionamento não dispara mais a rodada. Os argumentos do pedido valem como o programa os lê.
- No código do Codex, a aspa dentro de uma expressão regular não esconde mais o comando seguinte.
- A resposta com 2 mudanças para o mesmo item aplica as 2, na ordem. Na recuperação, a mudança só vale para o item cujo bloco segue igual ao de antes.
- O diário que a 3.3.0 deixou só é aplicado na conversa que tem o intervalo dele. A conclusão de outro projeto não dispensa mais a linha final da rodada.
- No Codex lido pelo app-server, a cópia para no item que a própria rodada mediu e leva o registro de interrupção ou de falha do turno.
- O identificador de chamada que tem a forma de uma impressão não apaga mais outro pedido. O pedido sem identificador que chega durante a rodada fica na fila, e o pedido de outra conversa que saiu da fila não é despachado.
- No editor do Grok Build, o banco que fica travado e some depois de já ter contado não perde o que chegou no meio.
- A ocultação cobre a crase que abre o valor depois de um rótulo já fechado, o nome do campo entre aspas dentro do negrito e o escape das aspas dentro de um valor na saída bruta. A barra literal antes de `/` na saída bruta fica como veio.
- No aceite, o conferidor lê a decisão por frases e orações, o avaliador não conta a chamada dentro de um resultado e compara as pastas pela identidade, e o passo F-X ganhou um controle.
- Os guias mandam esperar as rodadas e as verificações em andamento antes de atualizar. A spec registra as 2 premissas dos limites que ficam: o programa não se defende de quem já grava nas pastas dele, e não existem versões misturadas.

### English

Fixes what the 3.3.2 review, made by GPT-6.3-Astra on 2026-12-12, pointed out: 14 new defects (D01 to D14) and the variants of the open items that happen in normal use.

- In the request command, `&>` and `&>>` are redirections, a command substitution is part of the word it appears in, `$'...'` quotes have the bash escapes, and a shell with grouped options, such as `bash -eo pipefail -c`, counts again. Text that quotes the request after a redirection no longer triggers a run. The request arguments count as the program reads them.
- In Codex code, a quote inside a regular expression no longer hides the next command.
- An answer with 2 changes for the same item applies both, in order. In recovery, a change only applies to an item whose block is still the same as before.
- A journal left by 3.3.0 is only applied in the conversation that has its range. A conclusion from another project no longer suppresses the final line of the run.
- In Codex read through the app-server, the copy stops at the item the run itself measured and takes the interruption or failure record of the turn.
- A call identifier shaped like a fingerprint no longer erases another request. A request without an identifier that arrives during the run stays in the queue, and a request for another conversation that left the queue is not dispatched.
- In the Grok Build editor, a database that gets locked and disappears after it had already counted no longer loses what arrived in between.
- Redaction covers a backtick that opens the value after a label already closed, a field name in quotes inside bold, and the escaped quote inside a value in the raw output. A literal backslash before `/` in the raw output stays as it came.
- In acceptance, the checker reads the decision by sentences and clauses, the evaluator does not count a call inside a result and compares folders by identity, and step F-X gained a control.
- The guides say to wait for the runs and checks in progress before updating. The spec records the 2 premises of the remaining limits: the program does not defend against someone who can already write in its folders, and mixed versions do not exist.

## 3.3.2

### Português

Corrige o que a revisão da 3.3.1, feita pelo GPT-6.3-Astra em 2026-12-12, apontou: 28 itens que seguiam abertos por uma variante da falha e 18 pioras da própria 3.3.1 (C01 a C18).

- O comando do pedido passa a ser lido por um leitor próprio, conferido contra a execução real no bash em 112 casos. O comentário depois do pedido não leva mais a opção da linha seguinte para o pedido, e voltam a valer o comando depois de um comentário, com redirecionamento colado, com a linha continuada por barra e dentro de `env bash -c`. As aspas `$'...'` e a conta aritmética são lidas como no shell.
- A rodada dá baixa só nos pedidos que ela mesma achou na fila. O pedido que chega durante a rodada fica para a verificação seguinte, a rodada que falha não conta como pedido atendido, e a recusa lida pela própria rodada cancela a rodada.
- A leitura que perde a vez para outra deixa uma marca, e a verificação lê de novo o que faltou. A mesma reescrita do histórico lida 2 vezes soma 1 vez só.
- O estado guarda a impressão do identificador de cada chamada, e não o identificador.
- O diário que a 3.3.0 deixou volta a ser aplicado depois da atualização. O diário guarda os registros da 1ª e da última mensagem do intervalo e a situação anterior de cada item mudado: a recuperação não aplica o diário de outra conversa no mesmo caminho, não repete a mudança já feita e não grava 2 conclusões.
- As travas prendem também o nome que tinham até a 3.3.0, para a versão anterior e a nova não rodarem juntas durante a atualização.
- A limpeza das entradas do gatilho usa o descritor da pasta, e a cópia confere de novo a pasta da conversa depois de esperar a trava.
- A saída bruta lê a barra escapada e o caractere em 2 escapes do JSON, o valor colado na marca de negrito, o valor entre aspas curvas ou crases e o valor depois do rótulo com a marca fechada antes dos dois-pontos ou com sublinhado duplo saem inteiros, e o nome de uma saída não volta para outra rodada no mesmo processo.
- O comando `retomar` só estende a cobertura do handoff pelo bloco que é inteiro o texto da rodada sem conteúdo novo, e o documento 2 com outro código conta como atrasado.
- O motivo de um encerramento pode citar a própria pendência, e 2 decisões novas de mesmo texto não se substituem.
- No editor do Grok Build, o banco travado na 1ª leitura que some antes de contar não perde o volume. No Codex lido pelo app-server, a cópia para no último item medido, e o turno sem modelo fica como não informado.
- No aceite, o conferidor lê a decisão por orações e acerta as 2 direções da negação, o avaliador conta só o evento de chamada e usa o mesmo leitor de comandos, o contador de referência conta os tipos desconhecidos do Grok Build e do Antigravity, e o passo F-X ganhou a prova positiva da contenção do redator.
- Os guias corrigem a regra da conversa parada, a retenção das saídas e o código de 8 ou 12 caracteres ou o identificador inteiro.

### English

Fixes what the 3.3.1 review, made by GPT-6.3-Astra on 2026-12-12, pointed out: 28 items still open through a variant of the failure and 18 regressions of 3.3.1 itself (C01 to C18).

- The request command is now read by a dedicated reader, checked against real execution in bash in 112 cases. A comment after the request no longer pulls the option of the next line into the request, and the command after a comment, with a glued redirection, with a line continued by a backslash and inside `env bash -c` counts again. `$'...'` quotes and arithmetic are read as the shell reads them.
- A run only clears the requests it found in the queue itself. A request that arrives during the run stays for the next check, a failed run does not count as a served request, and a refusal read by the run itself cancels the run.
- A read that loses its turn to another one leaves a mark, and the check reads again what was missing. The same rewrite of the history read twice is counted once.
- The state keeps the fingerprint of each call identifier, not the identifier.
- A journal left by 3.3.0 is applied again after the update. The journal keeps the records of the first and last message of the range and the previous status of each changed item: recovery does not apply the journal of another conversation at the same path, does not repeat a change already made and does not record 2 conclusions.
- Locks also hold the name they had up to 3.3.0, so the earlier version and the new one do not run together during the update.
- The cleanup of hook inputs uses the folder descriptor, and the copy checks the conversation folder again after waiting for the lock.
- The raw output reads the escaped slash and a character in 2 JSON escapes, a value glued to the bold marker, a value in curly quotes or backticks and a value after a label whose marker closes before the colon or that uses double underscores are masked whole, and an output name does not return to another run in the same process.
- The `retomar` command only extends the handoff coverage through a block that is entirely the text of a run without new content, and a document 2 with another code counts as behind.
- The reason of a closing can cite the pending item itself, and 2 new decisions with the same text do not replace each other.
- In the Grok Build editor, a database locked on the first read that disappears before counting no longer loses the volume. In Codex read through the app-server, the copy stops at the last measured item, and a turn without a model stays as not reported.
- In acceptance, the checker reads the decision by clauses and gets both directions of the negation right, the evaluator counts only the call event and uses the same command reader, the reference counter counts the unknown types of Grok Build and Antigravity, and step F-X gained the positive proof of the writer's containment.
- The guides fix the rule for a stopped conversation, the retention of outputs and the code of 8 or 12 characters or the whole identifier.

## 3.3.1

### Português

Corrige o que a revisão da 3.3.0, feita pelo GPT-6.3-Astra em 2026-12-12, deixou aberto: 25 achados da revisão anterior e 21 defeitos novos (B01 a B21).

- O comando do pedido é lido como o shell lê, com aspas, escapes, variáveis, `env` e lista de argumentos. A citação do comando dentro de aspas não é pedido, e `env python3 ...` e o caminho com espaço escapado voltam a valer.
- Cada pedido guarda o identificador da chamada. A recusa lida depois tira o pedido da fila, a chamada já atendida não se repete quando o histórico é reescrito, e o pedido da própria conversa volta no fim do turno quando a rodada síncrona falha.
- A cópia de uma rodada para na posição que a rodada mediu, e a baixa do volume acontece com a trava da rodada presa. A mensagem que chega no meio fica para a verificação seguinte, e uma leitura atrasada não faz a posição recuar nem soma o volume 2 vezes.
- As travas e os diários levam a ferramenta no nome, e o diário guarda a pasta, o idioma e as etapas já feitas. A recuperação não aplica o diário de outra origem, não repete a parte já gravada e grava 1 conclusão só, com os modelos de todas as partes.
- O comando `retomar` só diz que a documentação está em dia quando o handoff é da conversa, cita uma mensagem que existe e não ficou atrás de um bloco com conteúdo relevante.
- A limpeza das entradas do gatilho apaga só os arquivos que o gatilho criou e não segue link. A trava da pasta usa a identidade física dela, e a pasta da conversa trocada por um link durante a resposta do redator não recebe nada.
- O nome de modelo que a ferramenta informa passa pela ocultação, a saída de erro é ocultada inteira antes do corte, o valor entre aspas depois de um rótulo em negrito sai inteiro, e a saída bruta de uma rodada em andamento não entra na rotação e é recriada com modo 0600.
- A validação recusa a referência a um item que não existe, mesmo com número menor que o maior, e o item substituído por ele mesmo. A mensagem que cita um cabeçalho com retornos de carro não muda a retomada.
- No editor do Grok Build, a fonte do volume é escolhida na 1ª leitura da conversa. Sem o banco em alguma leitura, o volume passa para o JSONL e não volta, o que evita perder ou repetir linhas.
- No Codex, os tokens de cada turno vão para o modelo daquele turno, e a 1ª linha do histórico que não é um objeto não quebra a identificação.
- A falha ao gravar a data do último gatilho não tira a linha do gatilho do registro, e o aviso de linha inválida lido pela rodada vai para o registro de rodadas. A impressão do histórico cobre o 1º KiB e o KiB antes da posição, e a impressão gravada pela 3.3.0 segue valendo.
- Os guias dizem que o código da conversa tem 8 ou 12 caracteres ou é o identificador inteiro, que só o problema corrigível ganha outra chamada e que a rodada por parada vem da verificação de outra conversa.
- O aceite ficou mais estrito: o contador de referência conta a fila em lista e os tipos desconhecidos, o conferidor confere a ordem e o código das faixas e a inversão da decisão antes e depois da cor, o avaliador de acionamento lê o comando como o shell e ganhou testes, a busca de segredos usa os tamanhos da ocultação, T47 confere o índice e a conclusão única, e cada achado tem 1 teste que falha na 3.3.0.

### English

Fixes what the 3.3.0 review, made by GPT-6.3-Astra on 2026-12-12, left open: 25 findings of the earlier review and 21 new defects (B01 to B21).

- The request command is read as the shell reads it, with quotes, escapes, variables, `env` and argument lists. Quoting the command inside quotes is not a request, and `env python3 ...` and a path with an escaped space count again.
- Each request keeps the identifier of its call. A refusal read later removes the request from the queue, a call already served is not repeated when the history is rewritten, and a request for the conversation itself comes back at the end of the turn when the synchronous run fails.
- The copy of a run stops at the position the run measured, and the pending volume is reduced while the run lock is held. A message that arrives in the middle stays for the next check, and a late read neither moves the position back nor counts the volume twice.
- Locks and journals carry the tool in their names, and the journal keeps the folder, the language and the steps already done. Recovery does not apply a journal from another origin, does not repeat the part already written and records a single conclusion, with the models of all parts.
- The `retomar` command only says the documentation is up to date when the handoff belongs to the conversation, cites a message that exists and is not behind a block with relevant content.
- The cleanup of hook inputs deletes only the files the hook created and does not follow a link. The folder lock uses the folder's physical identity, and a conversation folder replaced by a link during the writer's answer receives nothing.
- The model name reported by the tool goes through masking, the error output is masked in full before it is cut, a quoted value after a bold label is masked whole, and the raw output of a run in progress stays out of the rotation and is recreated with mode 0600.
- Validation refuses a reference to an item that does not exist, even with a number below the highest one, and an item replaced by itself. A message that quotes a header with carriage returns does not change the resume.
- In the Grok Build editor, the volume source is chosen on the first read of the conversation. Without the database on some read, the volume moves to the JSONL and does not move back, which avoids losing or repeating lines.
- In Codex, the tokens of each turn go to the model of that turn, and a first history line that is not an object no longer breaks identification.
- A failure to write the date of the last hook no longer removes the hook line from the log, and the invalid-line warning read by the run goes to the run log. The history fingerprint covers the first KiB and the KiB before the position, and the fingerprint written by 3.3.0 stays valid.
- The guides say the conversation code has 8 or 12 characters or is the whole identifier, that only a fixable problem gets another call and that the run for a stopped conversation comes from another conversation's check.
- Acceptance is stricter: the reference counter counts queued lists and unknown types, the checker verifies the order and code of ranges and the inversion of the decision before and after the color, the trigger evaluator reads the command as the shell does and has tests, the secret search uses the masking sizes, T47 checks the index and the single conclusion, and each finding has 1 test that fails on 3.3.0.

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

- A ocultação cobre também chaves `glpat-`, `rk_live_`, `rk_test_` e `xapp-`, webhooks do Slack e endereços com senha sem usuário, como `redis://` seguido de `:senha@`. As saídas brutas do redator guardadas na pasta de dados passam pela mesma ocultação, inclusive a chave logo depois de uma quebra de linha escrita em JSON.
- Uma mensagem com uma marca de bloco da entrada do redator, como `</trecho_novo>`, não fecha mais o bloco.
- Um item grande que não cabe no teto das listas enviadas ao redator fica de fora, e a fila segue para os próximos.
- No modo em inglês, a origem escrita como `M3-<código> to M7-<código>` vale como a faixa `M3-<código> a M7-<código>`.
- No Antigravity, o gatilho responde `{"decision": "stop"}`, como a documentação dos gatilhos pede.
- No 1º turno de uma conversa, a verificação já a copia para o documento 2 e a põe no documento 1, sem o modelo.
- A conversa parada há 30 minutos com volume pendente ganha 1 rodada na verificação de qualquer conversa da conta. Com 5 mil tokens estimados ou mais, a rodada chama o modelo; abaixo disso, só copia. O turno da conversa que termina durante essa rodada espera por ela, e o pedido do turno não se perde.
- `pedido --conversa <código>` documenta a outra conversa antes de responder e devolve o caminho do handoff dela.
- A cópia de uma conversa longa deixou de crescer com o quadrado do tamanho.

### English

- Masking also covers `glpat-`, `rk_live_`, `rk_test_` and `xapp-` keys, Slack webhooks and addresses with a password and no user, such as `redis://` followed by `:password@`. The writer's raw outputs kept in the data folder go through the same masking, including a key right after a line break written in JSON.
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
