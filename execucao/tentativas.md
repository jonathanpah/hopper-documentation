# Tentativas e chamadas reais

Limites da decisão C20: até 3 tentativas por falha, até 10 por unidade (em U1 e U9, por superfície), até 2 passadas de revisão por unidade, até 80 chamadas reais aos redatores de U1 a U10 (60 até a marca `criterios-v3.0.0-4`, J21), até 2 repetições do roteiro por superfície e até 3 execuções completas das avaliações de acionamento.

## Chamadas reais aos redatores

| Fabricante | Chamadas | Última atualização |
| --- | --- | --- |
| Anthropic | 15 | 2026-12-09 |
| OpenAI | 21 | 2026-12-09 |
| xAI | 8 | 2026-12-10 |
| Google | 8 | 2026-12-09 |
| Total | 52 de 80 | 2026-12-10 |

U1, item 6, pelo registro de chamadas do redator de U1 na pasta de aceite. Anthropic e OpenAI: 1 chamada de 600 mil caracteres cada, no MacBook, que passou. xAI: 2 no MacBook, de 600 mil e de 90 mil caracteres. A de 600 mil não passou. A de 90 mil trouxe o objeto no esquema seguido de `\n}`, que o conferidor estrito do `redator_u1.py` recusou e que a revisão do Anexo D de 2026-12-09 aceita. Google: 3 no MacBook e 1 no Linux `jpah`. A de 600 mil caracteres pela entrada padrão saiu com código 2 antes de chamar o modelo, no MacBook e no Linux, e passaram 1 de 600 mil e 1 de 180 mil caracteres por `stream-json` no MacBook. As 2 chamadas que não chegaram ao modelo entram na conta. Os 8 ensaios sem chamada (`--ensaio`) e as conversas das capturas B1 e de C27 não são chamadas aos redatores.

## Tentativas por unidade

| Unidade | Superfície | Falha | Tentativas |
| --- | --- | --- | --- |
| U9 | S1 | F3: identificadores de item na lista de origem do documento 3 | 1 (repetição 1 do roteiro, aprovada) |
| U9 | S2 | F3: linhas de assunto extras sem origem no documento 3 | 1 (repetição 1 do roteiro, F3 aprovada) |
| U9 | S2 | F7: 5 de 43 frases acima de 25 palavras no handoff | 1 (repetição 2 do roteiro, a última de C20, aprovada) |

Revisão de U1 (C22), achado 10: mais 4 chamadas anthropic de 20 mil caracteres no MacBook, para medir as variáveis herdadas (chamadas A a D em `execucao/verificacoes.md`). As 4 passaram. A 1ª tentativa da chamada D parou no limite da sonda antes de chamar o modelo e não entra na conta. As sessões `claude -p` que dispararam o gatilho não são chamadas aos redatores.

U9: anthropic 10 (4 em S1, 4 na repetição 1 de S1 e 2 no Claude Code do Linux), openai 20 (4 em S2, 5 na repetição 1 de S2, 1 delas 2ª tentativa, 6 na repetição 2 e 5 no Codex do Linux, 1 delas 2ª tentativa) google 4 (1 em S5 e 3 em S6 pelo `agy`) e xai 6 (S3 pelo terminal do Grok Build), pelo relato da sessão do MacBook. A rodada do Linux que parou em "documentos grandes demais para o redator" (pergunta 4 de `perguntas.md`) não chamou o redator e não entra na conta.
