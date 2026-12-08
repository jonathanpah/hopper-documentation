# Revisões de decisões de como

Garantia G15. O executor revê uma decisão de como só entre unidades, com o motivo e a evidência. Trocar C17, C18 ou o conferidor exige o "sim" de Jonathan.

| Data | Unidade | Decisão | Mudança | Motivo e evidência |
| --- | --- | --- | --- | --- |
| 2026-12-08 | U1 | Anexo D, chamada do Google | Em prova: a entrada passa por `--input-format stream-json` com `--output-format stream-json`, com as demais opções do Anexo D. Se a prova falhar, o modo argumento vale, e o orçamento do google passa a ser o maior tamanho provado. | O `agy` 1.5.25 e o 1.5.26 leem `-p` como opção com valor e recusam `agy -p --model …` com código 2, sem gasto de cota. O Anexo D manda rever por G15 quando a ferramenta não lê a entrada padrão. Resultado da prova a registrar em `execucao/verificacoes.md`. |

## Aplicações de regras da spec (G07)

Casos em que a spec tem regra e o executor registra como a aplicou.

| Data | Unidade | Regra | Aplicação |
| --- | --- | --- | --- |
| 2026-12-08 | U2 | Anexo C, padrões proibidos de T55, "exceto o próprio teste" | O próprio teste são `aceite/testes/test_repositorio.py` e `aceite/testes/ocultacao_de_referencia.py`, a cópia sem mudança da ocultação do anth 2.1.0 (C30) que só T55 usa. "Valor que a ocultação trocaria" é a linha que essa cópia muda, com `[hidden]` lido como `[oculto]`. Os bancos SQLite são lidos pelos valores das tabelas e pelos bytes do arquivo, que guardam registros apagados. A mensagem de falha traz arquivo, linha e tipo, nunca o valor. |
| 2026-12-08 | U2 | R55, valor sintético só em `aceite/casos/**` e `aceite/roteiro.json` | Os testes leem o valor sintético do caso B2 e não o escrevem no código. O roteiro guarda o texto esperado no documento 2 com o marcador literal `[oculto]`, que o conferidor troca pelo do idioma, como no passo F-A. |
| 2026-12-08 | U2 | Anexo E, comando `config`, "na ordem da tabela" | A ordem das superfícies é a da tabela do registro de verificações: `claude-code`, `codex`, `grok-build-terminal`, `grok-build-editor`, `antigravity`. No pacote em inglês, T57 confere os valores na mesma ordem, porque o texto fixo é tradução. |
| 2026-12-08 | U2 | Anexo I, executáveis, itens 4 a 6 | T56 não cria caminhos do sistema. Quando a máquina tem um deles, o teste espera esse caminho no lugar de `não encontrado`. Em `aceite/ambiente-u1.json`, `executaveis` liga cada nome a uma lista de caminhos, e `~/` é a pasta pessoal. |
| 2026-12-08 | U2 | C27, histórico das avaliações | Só contam os textos de comando das chamadas de ferramenta, para que a leitura do SKILL.md, que traz o comando, não conte em um caso negativo. No Antigravity, o Anexo I dá só o fim do caminho, e a busca percorre `~/.gemini`. |
| 2026-12-08 | U2 | C18, critérios congelados | O manifesto cobre os arquivos versionados de `aceite/`, `.github/workflows/verificar.yml` e `SPEC.md`, como no anth 2.1.0. Vale a marca mais nova entre `criterios-v3.0.0` e `criterios-v3.0.0-<n>`. |
| 2026-12-08 | U1 | C29, limpeza dos casos capturados | Os históricos reais de S1, S2 e S3 trazem dados pessoais que as 4 trocas de C29 não cobrem (resumo de memória do Codex, descrições de skills pessoais, instruções globais e lista de servidores MCP), e o banco do S3 guarda valores em protobuf. A sessão do MacBook recaptura S1, S2 e S3 com isolamento (sem memória, sem instruções globais, sem skills pessoais e sem servidores MCP, com as ferramentas do Anexo B ligadas) e procura esses dados antes de enviar. Os históricos antigos ficam só no Mac. |
| 2026-12-08 | U1 | Anexo I, executáveis, item 6 | O `grok` do MacBook fica em `~/.grok/bin/grok`, fora dos itens 1 a 5. O caminho entra na lista `executaveis.grok` de `aceite/ambiente-u1.json`. |
| 2026-12-08 | U1 | Contas de instalação | A conta `jonathan` do Linux está desativada desde 10/11/2026 (`getent` dá `/nonexistent` e `nologin`). Os itens dessa conta ficam "não se aplica", e o Linux conta só com a conta `jpah`. |
