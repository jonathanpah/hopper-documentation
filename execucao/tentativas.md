# Tentativas e chamadas reais

Limites da decisão C20: até 3 tentativas por falha, até 10 por unidade (em U1 e U9, por superfície), até 2 passadas de revisão por unidade, até 60 chamadas reais aos redatores de U1 a U10, até 2 repetições do roteiro por superfície e até 3 execuções completas das avaliações de acionamento.

## Chamadas reais aos redatores

| Fabricante | Chamadas | Última atualização |
| --- | --- | --- |
| Anthropic | 1 | 2026-12-09 |
| OpenAI | 1 | 2026-12-09 |
| xAI | 2 | 2026-12-09 |
| Google | 4 | 2026-12-09 |
| Total | 8 de 60 | 2026-12-09 |

U1, item 6, pelo registro de chamadas do redator de U1 na pasta de aceite. Anthropic e OpenAI: 1 chamada de 600 mil caracteres cada, no MacBook, que passou. xAI: 2 no MacBook, de 600 mil e de 90 mil caracteres. A de 600 mil não passou. A de 90 mil trouxe o objeto no esquema seguido de `\n}`, que o conferidor estrito do `redator_u1.py` recusou e que a revisão do Anexo D de 2026-12-09 aceita. Google: 3 no MacBook e 1 no Linux `jpah`. A de 600 mil caracteres pela entrada padrão saiu com código 2 antes de chamar o modelo, no MacBook e no Linux, e passaram 1 de 600 mil e 1 de 180 mil caracteres por `stream-json` no MacBook. As 2 chamadas que não chegaram ao modelo entram na conta. Os 8 ensaios sem chamada (`--ensaio`) e as conversas das capturas B1 e de C27 não são chamadas aos redatores.

## Tentativas por unidade

| Unidade | Superfície | Falha | Tentativas |
| --- | --- | --- | --- |
