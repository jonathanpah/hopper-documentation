# hopper-documentation

**Handoffs automáticos para o Claude Code, o Codex, o Grok Build e o Antigravity, sem chave de API e sem gastar o contexto da sessão para escrevê-los.**

[English](../README.md) | **Português (Brasil)**

![Uma sessão do Claude Code pede o handoff, e uma sessão nova continua o trabalho a partir dele](demo.gif)

```sh
curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
```

O hopper-documentation transforma cada conversa de programação com IA em 7 documentos Markdown dentro do projeto. Com eles, você, um colega ou outra sessão de IA continua o trabalho sem reler a conversa. Ele roda no Claude Code, no Codex, no Grok Build (terminal e editor) e no Antigravity, em macOS e Linux, com Python 3.9 ou mais novo e sem dependências de terceiros.

- A conversa inteira é copiada sem modelo nenhum, com os segredos ocultos.
- Resumos, decisões, entregas concluídas, pendências e handoff são escritos pelo modelo do mesmo fabricante da ferramenta, pela conta em que você já está logado. Por isso não existe chave de API para configurar. A escrita roda em um processo separado, fora da sessão, e não gasta nada do contexto dela.
- Ele roda sozinho pelo gatilho (hook) de fim de turno de cada ferramenta e também quando você pede, pela skill. Diga "documente a conversa" para escrever o handoff na hora e "onde paramos?" em uma sessão nova para continuar a partir dele.
- Os documentos ficam em inglês (padrão) ou em português do Brasil.

Esta página é a tradução do [README em inglês](../README.md), que é a referência.

## O que fica gravado

Dentro da pasta em que a conversa foi aberta, o plugin mantém 1 pasta `docs-by-hopper-documentation/`. Com `"language": "pt-br"` no `config.json`, os nomes, os títulos e os textos fixos ficam em português, como no exemplo abaixo. Uma pasta que já tem documentos mantém o idioma deles.

```text
docs-by-hopper-documentation/
├── 1-indice.md                 índice e ordem de leitura
├── 4-decisoes.md               decisões de todas as conversas da pasta
├── 5-funcoes.md                funções implementadas (entregas concluídas)
├── 6-pendencias.md             pendências abertas e encerradas
└── conversas/
    └── 2026-11-01-e4bad083/    1 pasta por conversa, com a data da 1ª mensagem e o código da conversa
        ├── 2-conversa-integral.md
        ├── 3-conversa-simplificada.md
        └── 7-handoff.md
```

- O **documento 2** é a cópia fiel das mensagens, sem resultados de ferramentas e sem raciocínio interno. Senhas, tokens e chaves viram `[oculto]`. Ele só recebe acréscimos, e cada mensagem tem um identificador como `M42-e4bad083`.
- Os **documentos 3 a 7** são escritos pelo modelo. O programa valida a resposta, numera os itens (`D1-e4bad083`, `F1-e4bad083`, `PD1-e4bad083`) e grava os arquivos. A conversa tem só o documento 2 até a 1ª rodada dela com o modelo.
- O **documento 7** é o handoff, reescrito inteiro quando existe conteúdo novo relevante. A linha "Redator" diz qual modelo escreveu e avisa quando a ferramenta informa um modelo diferente do pedido.
- O **documento 1** lista as conversas da pasta e diz o que ler para continuar cada uma.

Um trecho de handoff (documento 7) em português:

```markdown
# Handoff · e4bad083

- Conversa: e4bad083-d7c0-5bd0-8e2a-677c1f7fd7b2
- Ferramenta: Claude Code
- Assunto: Exportação em CSV da página de relatórios
- Última mensagem coberta: M85-e4bad083
- Redator: claude-sonnet-5-5, esforço high

## Próximo passo

Ligar o botão de exportação ao endpoint novo `/reports/export` e depois criar o teste do relatório vazio (M83-e4bad083, M85-e4bad083).

## Pendências e compromissos

PD3-e4bad083 (escolher o formato de data do CSV) continua aberta. O usuário prefere ISO 8601, mas ainda não confirmou (M79-e4bad083).
```

| Ferramenta | Modelo redator padrão |
| --- | --- |
| Claude Code | `claude-sonnet-5-5`, esforço `high`, pelo `claude` |
| Codex | `gpt-6-luna`, esforço `high`, pelo `codex exec` |
| Grok Build | `grok-4.6`, esforço `high`, pelo `grok` |
| Antigravity | `gemini-4-hydrogen-high`, pelo `agy` |

Para trocar o modelo ou o esforço de cada ferramenta, use a chave `writers` do `config.json`.

## Como roda

- **No fim de cada turno.** O gatilho de fim de turno da ferramenta inicia uma verificação em um processo separado e termina na hora, sem atrasar a ferramenta. A verificação lê só a parte nova do histórico da conversa e soma o tamanho estimado dela em tokens. Quando o volume pendente passa do limite, 150 mil tokens estimados por padrão, ela inicia uma rodada. A rodada copia as mensagens novas para o documento 2 e chama o modelo para os documentos 3 a 7. O 1º turno da conversa já é copiado para o documento 2 e listado no documento 1, sem o modelo.
- **Quando a conversa para.** Quando a conversa fica 30 minutos sem linha nova e ainda tem volume pendente, a próxima verificação de qualquer outra conversa da mesma conta roda 1 rodada dela. Com 5 mil tokens estimados ou mais, essa rodada chama o modelo. Abaixo disso, ela só atualiza os documentos 2 e 1. Fechar a ferramenta não inicia nada sozinho.
- **Quando você pede.** Quando você pede à IA para documentar a conversa, salvar o progresso ou fazer o handoff, a skill roda o comando `request`. Ele responde com 1 linha e não espera. A rodada acontece no fim da resposta. Para documentar outra conversa, informe o código dela no índice, como em "documente a conversa b2b21be3". Copie o código inteiro, como o índice mostra (8 caracteres, 12 quando o de 8 se repete na pasta, ou o identificador inteiro). A conversa precisa ter rodado na mesma máquina e na mesma conta. Nesse caso, o `request` documenta a outra conversa antes de responder, e a IA lê o handoff atualizado. Em uma ferramenta com sandbox, como o Codex, isso precisa de permissão para gravar fora do projeto e usar a rede. Sem ela, a rodada acontece no fim da resposta.
- **Para retomar o trabalho.** Quando você pede para continuar um trabalho anterior, como em "vamos continuar" ou "onde paramos?", a skill roda o comando `resume`. Ele mostra a conversa com a última mensagem mais nova, ou a que você indicar pelo código, com o assunto, o estado atual, o próximo passo e o caminho do handoff, e lista as outras conversas. Ele não grava nada e não chama modelo. Se o handoff estiver atrasado, a skill roda o `request` dessa conversa antes de continuar.
- **Pastas da versão 2.x.** Em uma pasta criada pelo `hopper-documentation-anth` ou pelo `hopper-documentation-openai` 2.x, o programa mantém os arquivos e a numeração e continua o documento 2 das conversas do Claude Code. A pasta `docs-by-hopper-documentation-openai/` fica como está. Uma conversa do Codex já documentada nela ganha uma pasta nova em `docs-by-hopper-documentation/`.

As falhas ficam registradas no documento 1 e na pasta de dados. Quando não dá para gravar na pasta do projeto ou pegar a trava dela, a falha fica só na pasta de dados. Uma rodada dividida em partes que falha em uma parte posterior mantém as partes já gravadas, e o registro diz até onde ela chegou. Depois de uma falha, a próxima rodada por limite espera 30 minutos. Um pedido roda na hora.

## Requisitos

- macOS ou Linux.
- Python 3.9 ou mais novo, só com a biblioteca padrão.
- A ferramenta da conversa, com login feito e acesso ao modelo redator pela sua conta.
- Para o Grok Build, também o Claude Code, porque o terminal e o editor do Grok Build carregam os plugins instalados no Claude Code. O executável `grok` escreve os documentos das conversas do Grok Build, inclusive para quem usa só o editor.

## Instalação

```sh
curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
```

O [script de instalação](../hopper-documentation/install.sh) baixa a versão mais recente em `~/.local/share/hopper-documentation/<versão>`, aponta o link `current` para ela e instala o plugin em cada ferramenta que encontra (Claude Code, Codex e Antigravity). O terminal e o editor do Grok Build carregam os plugins instalados no Claude Code e por isso também precisam do Claude Code instalado. O script precisa do git e do Python 3.9 ou mais novo. Ele mostra o que fez em cada ferramenta e, quando uma etapa falha, mostra o comando e o erro. Para instalar uma versão específica, termine o comando com `| sh -s -- v3.6.1`.

No Codex, aprove o gatilho 1 vez. Abra o Codex, vá em `/hooks` e aprove. O script avisa quando isso é necessário.

**Por que o gatilho do Codex fica na sua conta.** O Codex prende a aprovação do gatilho de um plugin aos arquivos do plugin, e por isso toda versão nova pediria a aprovação de novo ([Codex hooks](https://learn.chatgpt.com/codex/hooks.md)). O script, pelo comando `codex-hook` do programa, põe o gatilho no `~/.codex/hooks.json` (ou no `$CODEX_HOME/hooks.json`), com um comando que passa pelo link `current` e por isso nunca muda. Ele guarda uma cópia do arquivo anterior e não mexe nos seus outros gatilhos. Em troca, o Codex deixa de pedir que você revise o programa quando uma versão nova o muda.

Abra uma sessão nova em cada ferramenta e confira a instalação.

```sh
python3 ~/.local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py config
```

O comando mostra a pasta de dados, o idioma, o limite, os executáveis e os redatores que vão ser usados e a hora do último gatilho de cada ferramenta. Cada ferramenta também mostra o plugin.

| Ferramenta | Como conferir |
| --- | --- |
| Claude Code | `claude plugin details hopper-documentation@hopper-documentation` mostra a skill e o gatilho `Stop`. |
| Codex | `/hooks` mostra o gatilho aprovado, e a lista de skills mostra `hopper-documentation`. |
| Grok Build (terminal e editor) | No terminal, `grok inspect` lista o gatilho `Stop`. Nos 2, a lista de skills mostra `hopper-documentation`. No editor, isso depende de **Include Third-Party Plugins, Skills, and Other Configs** (Settings → Agents → Third-Party Imports), que vem ligado por padrão ([third-party hooks](https://docs.grok.com/build/agents-window/reference/third-party-hooks)). |
| Antigravity | `agy plugin list` mostra o plugin. |

### Instalação manual

Estes são os passos que o script roda. Clone uma versão dentro de `~/.local/share/hopper-documentation/` e aponte o link `current` para ela. Mantenha exatamente esse local, porque o gatilho do Codex roda o programa por `~/.local/share/hopper-documentation/current`. O exemplo instala a `v3.6.1`.

```sh
BASE="$HOME/.local/share/hopper-documentation"
DEST="$BASE/v3.6.1"
git -c advice.detachedHead=false clone -q --depth 1 --branch v3.6.1 \
  https://github.com/jonathanpah/hopper-documentation.git "$DEST"
ln -sfn "$DEST" "$BASE/current"
PACKAGE="$BASE/current/hopper-documentation"
```

Com o git 2.49 ou mais novo, o clone mostra `warning: refs/tags/v3.6.1 <hash> is not a commit!`. As tags de versão são anotadas, o que faz o git mostrar esse aviso, e o clone fica certo.

Depois, instale em cada ferramenta que você usa.

| Ferramenta | Instalação |
| --- | --- |
| Claude Code, que também serve ao Grok Build | `claude plugin marketplace add "$PACKAGE"` e depois `claude plugin install hopper-documentation@hopper-documentation` |
| Codex | `codex plugin marketplace add "$PACKAGE"`, `codex plugin add hopper-documentation@hopper-documentation` e depois `python3 "$PACKAGE/skills/hopper-documentation/scripts/hopper_documentation.py" codex-hook`. Abra o Codex, vá em `/hooks` e aprove o gatilho 1 vez. |
| Antigravity | `agy plugin validate "$PACKAGE"` e depois `agy plugin install "$PACKAGE"` |

### Atualização

Rode de novo o comando de instalação. O script baixa a versão nova ao lado da instalada, espera não existir rodada de documentação em andamento, para 2 versões nunca rodarem juntas, move o `current` e instala o plugin de novo em cada ferramenta. O gatilho do Codex na sua conta segue o `current` e não pede aprovação de novo.

Para atualizar à mão:

1. Espere não existir rodada nem verificação em andamento em nenhuma ferramenta.
2. Clone a versão nova como na [Instalação manual](#instalação-manual) e aponte o `current` para ela.
3. Atualize cada ferramenta.
   - Claude Code e Grok Build: `claude plugin marketplace update hopper-documentation` e depois `claude plugin update hopper-documentation@hopper-documentation`. Se a resposta disser que a versão já é a mais nova, desinstale e instale de novo.
   - Codex: `codex plugin remove hopper-documentation@hopper-documentation` e `codex plugin marketplace remove hopper-documentation`, e depois os 2 primeiros comandos de instalação.
   - Antigravity: rode de novo os 2 comandos de instalação. O `install` substitui a instalação anterior.

**A partir da 3.3.7 ou mais antiga.** Essas versões usavam o link `atual`, e o script move esse link junto com o `current`. Para atualizar à mão, aponte esse link também para a versão nova (`ln -sfn "$DEST" "$BASE/atual"`). O gatilho do Codex que você já aprovou passa por ele e continua funcionando sem nova aprovação. Se preferir tirar o `atual`, rode o `codex-hook` 1 vez e aprove o gatilho em `/hooks` pela última vez. A partir da 3.3.6 ou mais antiga, rode o `codex-hook` e aprove o gatilho 1 vez de qualquer jeito. A pasta de dados e o `config.json` são atualizados no lugar, e os nomes antigos de comandos e opções continuam funcionando.

**Pastas em inglês da 3.4.0 ou mais antiga.** Na próxima gravação, o programa renomeia o documento 5 de `5-functions.md` para `5-completed-work.md`, e o texto novo escreve os intervalos com `to` e o comentário de registros com `records`. O texto já gravado mantém as formas antigas, e o programa lê as 2. Pastas em português não mudam. Atualize os seus próprios links para `5-functions.md`.

### Remoção

- Claude Code e Grok Build: `claude plugin uninstall hopper-documentation@hopper-documentation`.
- Codex: `codex plugin remove hopper-documentation@hopper-documentation` e depois `python3 ~/.local/share/hopper-documentation/current/hopper-documentation/skills/hopper-documentation/scripts/hopper_documentation.py codex-hook --remove`, que tira do `hooks.json` só o gatilho deste plugin.
- Antigravity: `agy plugin uninstall` com o nome que o `agy plugin list` mostra.

Os documentos dos seus projetos e a pasta de dados continuam onde estão. Para apagar também as versões baixadas, apague a pasta `~/.local/share/hopper-documentation/`.

**Vindo da 2.x.** Desinstale antes os plugins 2.x. No Claude Code, use `--keep-data`, porque sem ele o Claude Code apaga a pasta de dados do plugin. Os comandos são `claude plugin uninstall --keep-data hopper-documentation-anth@hopper-documentation-anth` e `claude plugin marketplace remove hopper-documentation-anth`. No Codex, `codex plugin remove hopper-documentation-openai@hopper-documentation-openai` e `codex plugin marketplace remove hopper-documentation-openai`. As pastas de documentação da 2.x continuam como estão.

## Configuração

A pasta de dados é `~/.local/state/hopper-documentation/`, ou `$XDG_STATE_HOME/hopper-documentation/` quando essa variável existe. A variável `HOPPER_DOCUMENTATION_DATA` escolhe outra pasta e vale mais que as 2. Use um caminho absoluto e defina a variável também no ambiente em que a ferramenta roda os gatilhos. Quando o gatilho roda sem ela, como pode acontecer em um app aberto fora do terminal, os gatilhos usam a pasta padrão, e o `config` mostra `never` (ou `nunca`, com os documentos em português) como último gatilho da ferramenta.

O `config.json` da pasta de dados aceita 5 chaves, todas opcionais.

```json
{
  "language": "pt-br",
  "token_limit": 150000,
  "folder_limits": {"/Users/user/projetos/relatorio": 300000},
  "executables": {"claude": "/opt/homebrew/bin/claude"},
  "writers": {"claude": {"model": "claude-opus-5-5", "effort": "medium"}}
}
```

| Chave | Significado |
| --- | --- |
| `language` | Idioma das pastas de documentação novas, `en` (padrão) ou `pt-br`. Uma pasta que já tem documentos mantém o idioma deles. |
| `token_limit` | Volume pendente, em tokens estimados, que inicia uma rodada. Um limite maior faz menos chamadas ao modelo, com documentos atualizados com menos frequência. |
| `folder_limits` | Limite de uma pasta de projeto e das subpastas dela, pelo caminho absoluto, sem `~`. Vale a pasta mais longa que contém o projeto. |
| `executables` | Caminho do `claude`, do `codex`, do `grok` ou do `agy`, para quando o gatilho roda sem o `PATH` do terminal e o `config` mostra `not found` (ou `não encontrado`). |
| `writers` | `model` e `effort` do redator do `claude`, do `codex`, do `grok` ou do `agy`. Informe só o que quer mudar. O `agy` aceita só `model`, porque o nível de esforço faz parte do nome do modelo. Com um modelo que a ferramenta não conhece, a rodada falha com o motivo da ferramenta, e o programa não troca de modelo sozinho. |

Um valor novo vale a partir da próxima verificação. Um valor inválido volta ao padrão, e o motivo vai para o registro das verificações. O `config.json` gravado pela 3.3.7 ou mais antiga, com as chaves em português, continua sendo lido.

A pasta de dados também guarda o `checks.jsonl` (1 linha por verificação, com o volume e o resultado), o `runs.jsonl` (1 linha por etapa de cada rodada, com o resultado e o motivo) e estas subpastas: `conversations/` (estado de cada conversa), `inputs/` (entradas dos gatilhos), `outputs/` (saída bruta do redator nas 200 rodadas mais recentes, mais as das últimas 2 horas, já com os segredos ocultos), `hooks/` (hora do último gatilho de cada ferramenta), `journals/` (resposta validada de cada rodada, que completa uma gravação interrompida), `locks/` e `tmp/`. Nas máquinas com Antigravity, o `agy-rules.json` guarda as regras que bloqueiam as ferramentas do redator.

## Privacidade

- O programa lê o histórico que cada ferramenta já guarda na sua máquina e grava só na pasta de documentação do projeto e na pasta de dados.
- O modelo redator recebe a parte nova da conversa, com os segredos reconhecidos já ocultos, e os documentos atuais da pasta, pela sua conta na ferramenta. Ele roda sem ferramentas de arquivo, sem plugins e sem os arquivos de instrução do projeto. A exceção conhecida é a ferramenta de voz do Grok, que o Grok Build não deixa desligar.
- O ocultamento cobre formatos comuns de senhas, tokens e chaves. Um segredo em texto livre pode passar. Revise o documento 2 antes de compartilhar a pasta.

## Limites e custos

- Cada rodada com conteúdo novo faz pelo menos 1 chamada ao modelo pela sua conta e usa a cota do seu plano. Na prática, cada conversa faz cerca de 1 chamada a cada 150 mil tokens estimados, mais os pedidos e 1 chamada quando uma conversa com 5 mil tokens pendentes ou mais fica parada por 30 minutos. Uma resposta com um problema que o modelo consegue corrigir, como um parágrafo sem a fonte, ganha mais 1 chamada. Uma resposta fora do esquema faz a rodada falhar, sem outra chamada. O redator do Grok pode gastar mais, porque o Grok Build mantém ferramentas que não podem ser desligadas. Nas primeiras medições, o tempo e os tokens de 1 chamada variaram até 4,5 vezes. Para fazer menos chamadas, aumente o `token_limit`.
- Um trecho novo com mais de 300 mil caracteres é dividido em partes, com pelo menos 1 chamada por parte. A entrada de cada ferramenta tem um teto, e uma mensagem maior que o teto chega cortada ao modelo, com um aviso. O documento 2 sempre guarda a mensagem inteira.
- As ferramentas apagam históricos antigos. O Claude Code apaga as sessões de terminal com mais de 30 dias, por padrão. Um pedido para uma conversa apagada falha com o motivo `history not found` (ou `histórico não encontrado`).
- O formato do histórico é interno de cada ferramenta e pode mudar. Quando isso acontece, o registro das verificações mostra `history format not recognized` (esse valor do registro fica sempre em inglês), e nada é gravado nos documentos.
- Uma atualização da ferramenta pode pedir de novo a aprovação do gatilho, e o gatilho para de rodar sem aviso. Rode o `config` de vez em quando, porque ele mostra quando o gatilho de cada ferramenta rodou pela última vez.
- 1 rodada por conversa de cada vez. Um pedido que chega durante uma rodada roda logo depois dela.

## Desenvolvimento

O comportamento está especificado em [dev/SPEC.md](../dev/SPEC.md), em inglês, e cada requisito diz como é verificado. A maioria tem testes de aceite automáticos. Rode as 2 suítes a partir da raiz do repositório, com Python 3.9 ou mais novo. A variável `HOPPER_DOCUMENTATION_LANGUAGE` escolhe o idioma dos documentos (`en` por padrão, ou `pt-br`), e os testes de aceite esperam `TZ=UTC`.

```sh
(cd dev/acceptance/tests && TZ=UTC python3 -m unittest discover -s . -p 'test_*.py')
python3 -m unittest discover -s dev/tests
```

A CI roda as 2 suítes nos 2 idiomas, em Ubuntu e macOS, com Python 3.9 e 3.15, além da checagem de formatação e lint com o [ruff](https://docs.astral.sh/ruff/). Leia o [CONTRIBUTING](../.github/CONTRIBUTING.md) antes de abrir um pull request e o [docs/index.md](index.md) para o mapa do repositório.

Este é um projeto pessoal, mantido no meu tempo livre. Relatos de bugs e pull requests são bem-vindos, e as respostas podem levar alguns dias.

## Licença

[MIT](../LICENSE). Veja também a [política de segurança](../.github/SECURITY.md) e o [código de conduta](../.github/CODE_OF_CONDUCT.md).
