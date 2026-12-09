# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | concluída | Itens 1 a 9 feitos em 2026-12-09, com a sessão do MacBook na pasta de aceite. Regras provadas, sonda nas 6 superfícies, redatores dos 4 fabricantes (12 chamadas reais, 8 no item 6 e 4 na revisão de C22, `tentativas.md`), C27 sem janela, históricos de S1 a S6 recebidos pelo canal de C29, retomada por sessão nova e limpeza da sonda, com 3 diferenças de SHA-256 sem conteúdo da sonda (`verificacoes.md`). Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | em andamento | Testes de aceite T01 a T57, conferidor, roteiro, avaliações, verificação do GitHub e `volume.py` prontos, com os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais) e `aceite/ambiente-u1.json`. Revisão de C22 feita em 2 passadas (C20), com os achados tratados em `revisoes/U1.md` e `revisoes/U2.md`. Última rodada no programa nulo em 2026-12-09, depois da 2ª passada: 85 de 93 testes reprovam na asserção em cada pacote, 0 erro (`verificacoes.md`). Commits enviados à branch em 2026-12-09 com o ok de Jonathan. A verificação do GitHub achou 2 defeitos de teste antes da marca (T06 de borda e T30), corrigidos com a autorização de Jonathan (07:56 UTC). Manifesto `aceite/MANIFESTO.sha256` no commit 29f95af, com 313 critérios. Marca `criterios-v3.0.0` (objeto 820e9d5) no commit 29f95af, enviada pela sessão do MacBook em 2026-12-09 com a autorização escrita de Jonathan (08:04 UTC). Prova de C18 feita: as 2 execuções da branch `prova-criterios-c18` reprovaram com "CRITÉRIO ALTERADO" (`verificacoes.md`). Falta apagar a branch de prova. |
| U3 | não iniciada | Depende de U2. |
| U4 | não iniciada | Depende de U3. |
| U5 | não iniciada | Depende de U4. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Apagar a branch `prova-criterios-c18` pela sessão do MacBook, conferir o job de critérios na branch de trabalho e fechar U2. Depois, U3.

## Pendências para a U10

- C18: a descrição do PR deve citar a marca `criterios-v3.0.0` (objeto 820e9d539a82ff46d9f06bb2711f2e385d1b9530) e o commit de U2 que ela marca, 29f95afd8a598b3095b8d7f78101eab1b3774b2c.
- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.

## Bloqueios

- A sessão do executor na nuvem não envia marcas: `git push` de `refs/tags/criterios-v3.0.0` recebeu HTTP 403, e o envio à branch de trabalho passou. O repositório não tem rulesets. Jonathan autorizou em 2026-12-09 07:56 UTC a marca e a prova de C18 pela sessão do MacBook. A marca `v3.0.0` de U10 pode seguir o mesmo caminho, com o "sim" próprio dela.
