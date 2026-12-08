# Revisões de decisões de como

Garantia G15. O executor revê uma decisão de como só entre unidades, com o motivo e a evidência. Trocar C17, C18 ou o conferidor exige o "sim" de Jonathan.

| Data | Unidade | Decisão | Mudança | Motivo e evidência |
| --- | --- | --- | --- | --- |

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
