# hopper-documentation

[English](../README.md) | **Português (Brasil)**

Plugin que documenta conversas de IA em 7 documentos Markdown, no Claude Code, no Codex, no Grok Build (terminal e editor) e no Antigravity, em macOS e Linux. Cada conversa tem os documentos 2, 3 e 7 dela, e a pasta do projeto tem 1 cópia dos documentos 1, 4, 5 e 6 para todas as conversas. A conversa tem só o documento 2 até a 1ª rodada dela com o modelo. Com os documentos, outra pessoa ou outra sessão continua o trabalho sem reler a conversa. Os documentos ficam em inglês ou em português do Brasil.

Leia a [skill](../hopper-documentation/skills/hopper-documentation/SKILL.md), as [regras de escrita](../hopper-documentation/skills/hopper-documentation/regras-de-escrita.md), os [modelos dos documentos](../hopper-documentation/skills/hopper-documentation/modelos.md) ou o [índice dos documentos](index.md). A versão 3.0.0 substitui o `hopper-documentation-anth` e o `hopper-documentation-openai` 2.1.0. Veja o [registro de mudanças](../CHANGELOG.md).

## O que fica gravado

Dentro da pasta em que a conversa foi aberta, o plugin mantém 1 pasta `docs-by-hopper-documentation/`. Para ter os documentos em português, como no exemplo abaixo, ponha `"idioma": "pt-br"` no `config.json` (veja [Configuração](#configuração)). Sem essa chave, os nomes, os títulos e os textos fixos ficam em inglês. Uma pasta que já tem documentos mantém o idioma deles.

```text
docs-by-hopper-documentation/
├── 1-indice.md                 índice e ordem de leitura
├── 4-decisoes.md               decisões de todas as conversas da pasta
├── 5-funcoes.md                funções implementadas (entregas concluídas)
├── 6-pendencias.md             pendências abertas e encerradas
└── conversas/
    └── 2026-11-01-e4bad083/    1 pasta por conversa, com a data da 1ª mensagem e o código
        ├── 2-conversa-integral.md
        ├── 3-conversa-simplificada.md
        └── 7-handoff.md
```

- O **documento 2** é a cópia fiel das mensagens, sem resultados de ferramentas e sem raciocínio interno. Senhas, tokens e chaves viram `[oculto]`. Ele só recebe acréscimos, e cada mensagem tem um identificador como `M42-e4bad083`.
- Os **documentos 3 a 7** são escritos pelo modelo do mesmo fabricante da ferramenta da conversa, chamado sem janela. O programa valida a resposta, numera os itens (`D1-e4bad083`, `F1-e4bad083`, `PD1-e4bad083`) e grava os arquivos.
- O **documento 7** é o handoff, reescrito inteiro a cada rodada com conteúdo novo relevante. A rodada que não acha nada relevante o mantém e registra o intervalo coberto no documento 3. A linha "Redator" diz qual modelo escreveu e avisa quando a ferramenta informa um modelo diferente do pedido.
- O **documento 1** lista as conversas da pasta e diz o que ler para continuar cada uma.

| Ferramenta | Modelo padrão que escreve os documentos 3 a 7 |
| --- | --- |
| Claude Code | `claude-sonnet-5-5`, esforço `high`, pelo `claude` |
| Codex | `gpt-6-luna`, esforço `high`, pelo `codex exec` |
| Grok Build | `grok-4.6`, esforço `high`, pelo `grok` |
| Antigravity | `gemini-4-hydrogen-high`, pelo `agy` |

Para usar outro modelo ou outro esforço, use o campo `redatores` de `config.json` (veja [Configuração](#configuração)).

## Como roda

- **No fim de cada turno.** O gatilho de fim de turno da ferramenta inicia uma verificação em processo separado e sai em seguida, sem atrasar a ferramenta. A verificação lê só a parte nova do histórico e soma o volume estimado em tokens. Quando o volume pendente passa do limite, 150 mil tokens por padrão, ela faz a rodada. A rodada copia as mensagens novas para o documento 2 e chama o modelo para os documentos 3 a 7. No 1º turno de uma conversa, a verificação já a copia para o documento 2 e a põe no documento 1, sem o modelo.
- **Quando a conversa para.** Quando uma conversa fica 30 minutos sem linha nova e tem volume pendente, a verificação de outra conversa da mesma conta, em qualquer pasta, faz 1 rodada dela. Com 5 mil tokens estimados ou mais, a rodada chama o modelo. Abaixo disso, ela só completa os documentos 2 e 1. Fechar a ferramenta não dispara nada, então a rodada vem com o próximo turno de outra conversa.
- **A pedido.** Quando você pede para documentar ou registrar a conversa, salvar o progresso ou fazer um handoff, a skill roda o comando `pedido`. Ele responde com 1 linha e não espera. A rodada roda no fim da resposta, sem esperar o limite.
- **Outra conversa, a pedido.** Pelo código da conversa que aparece no índice, como em "documente a conversa b2b21be3". O código tem 8 caracteres, 12 quando o código de 8 se repete na pasta, ou é o identificador inteiro, sem separadores, quando o de 12 também se repete. Copie o código inteiro, como o índice o mostra. A conversa precisa ter rodado na mesma máquina e na mesma conta. O comando `pedido` documenta essa conversa antes de responder, e a IA lê o handoff atualizado. Em uma ferramenta isolada, como o Codex, o comando precisa de permissão para gravar fora do projeto e usar a rede. Sem ela, a rodada roda no fim da resposta.
- **Retomada de trabalho anterior.** Quando você pede para continuar ou retomar o trabalho de outra conversa ou sessão, como em "vamos continuar" ou "onde paramos?", a skill roda o comando `retomar`. Ele mostra a conversa da pasta com a última mensagem mais nova, ou a que você indicar pelo código, com o assunto, o estado atual, o próximo passo e o caminho do handoff, e lista as outras conversas. Ele não grava nada e não chama modelo. Quando o handoff ainda não cobre as últimas mensagens, o comando avisa, e a skill roda o `pedido` com o código da conversa antes de seguir.
- **Pastas da versão 2.x.** Em uma pasta criada pelo `hopper-documentation-anth` ou pelo `hopper-documentation-openai` 2.x, o programa mantém os arquivos, continua a numeração e continua o documento 2 das conversas do Claude Code. A pasta `docs-by-hopper-documentation-openai/` fica como está. Uma conversa do Codex já documentada nela ganha uma pasta nova em `docs-by-hopper-documentation/`, copiada desde a 1ª mensagem.

Uma rodada que falha fica registrada no documento 1 e na pasta de dados. A falha de gravação na pasta do projeto ou de espera pela trava da pasta fica só na pasta de dados, porque o documento 1 depende das 2. Quando uma rodada dividida em partes falha em uma parte seguinte, as partes já gravadas ficam, e o registro diz até onde a rodada chegou. A próxima rodada pelo limite só começa 30 minutos depois da falha, e um pedido roda na hora.

## Requisitos

- macOS ou Linux.
- Python 3.9 ou mais novo, só com a biblioteca padrão.
- A ferramenta da conversa, com login e acesso ao modelo da tabela acima pela sua conta.
- No Grok Build, também o Claude Code, porque o terminal e o editor do Grok Build carregam o plugin instalado no Claude Code. O executável `grok` escreve os documentos das conversas do Grok Build, inclusive para quem usa só o editor.

## Instalação

Clone a versão desejada em uma pasta fixa. O exemplo usa a marca `v3.3.7`.

```sh
BASE="$HOME/.local/share/hopper-documentation"
DEST="$BASE/v3.3.7"
git init -q "$DEST"
git -C "$DEST" fetch -q --depth 1 https://github.com/jonathanpah/hopper-documentation.git v3.3.7
git -C "$DEST" checkout -q FETCH_HEAD
ln -sfn "$DEST" "$BASE/atual"
PACOTE="$BASE/atual/hopper-documentation"
```

Instale em cada ferramenta que você usa.

| Ferramenta | Comandos | Como conferir |
| --- | --- | --- |
| Claude Code | `claude plugin marketplace add "$PACOTE"` e `claude plugin install hopper-documentation@hopper-documentation` | `claude plugin details hopper-documentation@hopper-documentation` mostra a skill e o gatilho `Stop`. |
| Codex | `codex plugin marketplace add "$BASE/atual"`, `codex plugin add hopper-documentation@hopper-documentation` e `python3 "$PACOTE/skills/hopper-documentation/scripts/hopper_documentation.py" gatilho-codex`. O último comando põe o gatilho deste plugin no `~/.codex/hooks.json` da sua conta (ou em `$CODEX_HOME/hooks.json`), com o caminho fixo do link `atual`. Ele guarda uma cópia do arquivo anterior e não muda nenhum outro gatilho. Depois, abra o Codex, entre em `/hooks` e aprove o gatilho 1 vez. | `/hooks` mostra o gatilho aprovado, e a lista de skills mostra `hopper-documentation`. |
| Grok Build, terminal e editor | Os comandos do Claude Code. O Grok Build carrega o plugin do Claude Code. No editor, isso depende de **Include Third-Party Plugins, Skills, and Other Configs**, em Grok Build Settings → Agents → Third-Party Imports, que vem ligada ([gatilhos de terceiros](https://docs.grok.com/build/agents-window/reference/third-party-hooks)). | No terminal, `grok inspect` lista o gatilho `Stop` deste plugin. Nos 2, a lista de skills mostra `hopper-documentation`. |
| Antigravity | `agy plugin validate "$PACOTE"` e `agy plugin install "$PACOTE"` | `agy plugin list` mostra o plugin. |

**Por que o gatilho do Codex fica na sua conta.** O Codex prende a aprovação do gatilho de um plugin aos arquivos do plugin, e por isso cada versão nova do plugin pediria aprovação de novo ([gatilhos do Codex](https://learn.chatgpt.com/codex/hooks.md)). Um gatilho da conta é aprovado pelo comando, e o comando é o mesmo em todas as versões, porque passa pelo link `atual`. Em troca, o Codex deixa de pedir uma nova revisão do programa quando uma versão nova o muda.

Se uma sessão da ferramenta já estava aberta, abra uma sessão nova. Depois, rode o comando `config` e confira a pasta de dados, o idioma, o limite e os executáveis.

```sh
python3 "$PACOTE/skills/hopper-documentation/scripts/hopper_documentation.py" config
```

**Atualizar.** Espere terminar as rodadas e as verificações em andamento em todas as ferramentas, para 2 versões nunca rodarem juntas, clone a versão nova como acima, troque o link `atual` e atualize em cada ferramenta. No Claude Code e no Grok Build, `claude plugin marketplace update hopper-documentation` e `claude plugin update hopper-documentation@hopper-documentation`. Se o `update` responder que a versão já é a mais nova, desinstale com `claude plugin uninstall hopper-documentation@hopper-documentation` e instale de novo com o `install` da tabela. No Codex, remova o plugin e o catálogo com `codex plugin remove hopper-documentation@hopper-documentation` e `codex plugin marketplace remove hopper-documentation` e instale de novo com os 2 primeiros comandos da tabela. O gatilho do Codex da sua conta segue o link `atual` e não pede aprovação de novo. Na atualização a partir da versão 3.3.6 ou mais antiga, rode também o comando `gatilho-codex` 1 vez e aprove o gatilho em `/hooks` pela última vez. No Antigravity, rode de novo os 2 comandos da tabela. O `install` troca a instalação anterior.

**Remover.** No Claude Code e no Grok Build, `claude plugin uninstall hopper-documentation@hopper-documentation`. No Codex, `codex plugin remove hopper-documentation@hopper-documentation` e `python3 "$PACOTE/skills/hopper-documentation/scripts/hopper_documentation.py" gatilho-codex --remover`, que tira do `~/.codex/hooks.json` só o gatilho deste plugin. No Antigravity, `agy plugin uninstall` com o nome que `agy plugin list` mostra. Os documentos gravados nos projetos e a pasta de dados ficam.

**Vindo da versão 2.x.** Desinstale antes as versões 2.x. No Claude Code, use `--keep-data`, porque sem ele o Claude Code apaga a pasta de dados do plugin. Os comandos são `claude plugin uninstall --keep-data hopper-documentation-anth@hopper-documentation-anth` e `claude plugin marketplace remove hopper-documentation-anth`. No Codex, `codex plugin remove hopper-documentation-openai@hopper-documentation-openai`, que mantém a pasta de dados, e `codex plugin marketplace remove hopper-documentation-openai`. As pastas de documentação da versão 2.x ficam como estão.

## Configuração

A pasta de dados fica em `~/.local/state/hopper-documentation/`, ou em `$XDG_STATE_HOME/hopper-documentation/` quando essa variável existe. A variável `HOPPER_DOCUMENTATION_DADOS`, quando existe, escolhe outra pasta e vale antes das 2. Use um caminho absoluto. Ela precisa existir também no ambiente em que a ferramenta roda o gatilho. Quando o gatilho roda sem ela, como pode acontecer em um app aberto fora do terminal, os gatilhos gravam na pasta padrão, e o comando `config` mostra `nunca` no último gatilho da ferramenta. O arquivo `config.json` dessa pasta aceita 5 campos, todos opcionais.

```json
{
  "idioma": "pt-br",
  "limite_tokens": 150000,
  "limites_por_pasta": {"/Users/user/projetos/relatorio": 300000},
  "executaveis": {"claude": "/opt/homebrew/bin/claude"},
  "redatores": {"claude": {"modelo": "claude-opus-5-5", "esforco": "medium"}}
}
```

- `idioma`: idioma dos documentos, `en` (padrão) ou `pt-br`. Vale para as pastas de documentação novas. Uma pasta que já tem documentos mantém o idioma deles.
- `limite_tokens`: volume pendente, em tokens estimados, que dispara a rodada. Um limite maior faz menos chamadas ao modelo, com documentos atualizados com menos frequência.
- `limites_por_pasta`: limite de uma pasta de projeto e das subpastas dela, com o caminho absoluto, sem `~`. Vale a pasta mais longa que contém o projeto.
- `executaveis`: caminho de `claude`, `codex`, `grok` ou `agy`. Use quando o gatilho roda sem o `PATH` do terminal e o comando `config` mostra `não encontrado`.
- `redatores`: modelo e esforço que escrevem os documentos 3 a 7 em cada ferramenta (`claude`, `codex`, `grok` ou `agy`). Informe só o que quer trocar, e o resto fica no padrão. O `agy` aceita só `modelo`, porque o nível de esforço faz parte do nome do modelo. Use um nome que a ferramenta aceite. Com um nome que ela não conhece, a rodada falha com o motivo da ferramenta, e o programa não troca de modelo sozinho.

Um valor novo vale a partir da verificação seguinte. Um campo inválido volta ao valor padrão, e o motivo fica no registro de verificações.

A pasta de dados guarda também os registros `verificacoes.jsonl` (1 linha por verificação, com o volume e o resultado) e `rodadas.jsonl` (1 linha por etapa de cada rodada, com resultado e motivo). As subpastas guardam as entradas dos gatilhos (`entradas`), o estado de cada conversa (`conversas`), a saída bruta das 200 rodadas mais recentes, mais as gravadas nas últimas 2 horas, já com a ocultação (`saidas`), a data do último gatilho de cada ferramenta (`gatilhos`), arquivos temporários (`temporarios`), as travas (`travas`) e a resposta validada de cada rodada, que conclui uma gravação interrompida (`diarios`).

## Privacidade

- O programa lê o histórico que a ferramenta grava na sua máquina e grava só na pasta de documentação do projeto e na pasta de dados.
- O modelo recebe o trecho novo da conversa, com os segredos reconhecidos já ocultados, e os documentos atuais da pasta. A chamada usa a sua conta na ferramenta. O modelo roda sem ferramentas de leitura ou gravação de arquivos, sem plugins e sem os arquivos de instrução do projeto. A exceção conhecida é a ferramenta de voz do Grok, que o Grok Build não deixa desligar.
- A ocultação reconhece formatos comuns de senhas, tokens e chaves. Um segredo em formato livre pode passar. Revise o documento 2 antes de compartilhar a pasta.

## Limites e custos

- Cada rodada com conteúdo novo faz pelo menos 1 chamada ao modelo pela sua conta e consome a cota do seu plano. Na operação, cada conversa gera cerca de 1 chamada a cada 150 mil tokens estimados, mais os pedidos e 1 chamada quando uma conversa com 5 mil tokens pendentes ou mais fica parada por 30 minutos. Uma resposta com um problema que o modelo consegue corrigir, como um parágrafo sem a origem, ganha mais 1 chamada. Uma resposta fora do esquema faz a rodada falhar, sem outra chamada. O redator do Grok gasta mais. Para fazer menos chamadas, suba `limite_tokens`.
- Um trecho novo com mais de 300 mil caracteres é dividido em partes, com pelo menos 1 chamada por parte. A entrada de cada chamada tem um teto por ferramenta, e uma mensagem maior que o teto vai cortada ao modelo, com aviso. O documento 2 guarda a mensagem inteira.
- As ferramentas apagam históricos antigos. O Claude Code apaga as sessões do terminal com mais de 30 dias, por padrão. Uma rodada a pedido em uma conversa apagada falha com o motivo `histórico não encontrado`.
- O formato dos históricos é interno de cada ferramenta e pode mudar. Nesse caso, a verificação grava `formato do histórico não reconhecido` e não grava nos documentos.
- Uma atualização da ferramenta pode voltar a pedir aprovação para o gatilho, e o gatilho para de rodar sem aviso. Rode o comando `config` de vez em quando, porque ele mostra a data do último gatilho de cada ferramenta.
- 1 rodada por conversa por vez. Um pedido que chega durante uma rodada roda logo depois dela, porque a verificação que termina lê de novo a parte nova do histórico.

## Testes

Os testes de aceite da spec ficam em `dev/aceite/`, e os testes do executor ficam em `dev/tests/`. Os 2 rodam com Python 3.9 ou mais novo, a partir da raiz do repositório, e a variável `HOPPER_DOCUMENTATION_IDIOMA` escolhe o idioma dos documentos, `pt-br` (padrão) ou `en`.

```sh
(cd dev/aceite/testes && TZ=UTC HOPPER_DOCUMENTATION_IDIOMA=pt-br python3 -m unittest discover -s . -p 'test_*.py')
HOPPER_DOCUMENTATION_IDIOMA=pt-br python3 -m unittest discover -s dev/tests
```

## Licença

MIT. Veja [LICENSE](../LICENSE). [Como contribuir](../.github/CONTRIBUTING.md#português) · [Segurança](../.github/SECURITY.md#português) · [Código de conduta](../.github/CODE_OF_CONDUCT.md#português)
