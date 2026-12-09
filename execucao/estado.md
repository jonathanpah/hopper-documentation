# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | concluída | Itens 1 a 9 feitos em 2026-12-09, com a sessão do MacBook na pasta de aceite. Regras provadas, sonda nas 6 superfícies, redatores dos 4 fabricantes (12 chamadas reais, 8 no item 6 e 4 na revisão de C22, `tentativas.md`), C27 sem janela, históricos de S1 a S6 recebidos pelo canal de C29, retomada por sessão nova e limpeza da sonda, com 3 diferenças de SHA-256 sem conteúdo da sonda (`verificacoes.md`). Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | concluída | Testes de aceite T01 a T57, conferidor, roteiro, avaliações, verificação do GitHub e `volume.py` prontos, com os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais) e `aceite/ambiente-u1.json`. Revisão de C22 feita em 2 passadas (C20), com os achados tratados em `revisoes/U1.md` e `revisoes/U2.md`. Última rodada no programa nulo em 2026-12-09, depois da 2ª passada: 85 de 93 testes reprovam na asserção em cada pacote, 0 erro (`verificacoes.md`). Commits enviados à branch em 2026-12-09 com o ok de Jonathan. A verificação do GitHub achou 2 defeitos de teste antes da marca (T06 de borda e T30), corrigidos com a autorização de Jonathan (07:56 UTC). Manifesto `aceite/MANIFESTO.sha256` no commit 29f95af, com 313 critérios. Marca `criterios-v3.0.0` (objeto 820e9d5) no commit 29f95af, enviada pela sessão do MacBook em 2026-12-09 com a autorização escrita de Jonathan (08:04 UTC). Prova de C18 feita: as 2 execuções da branch `prova-criterios-c18` reprovaram com "CRITÉRIO ALTERADO" (`verificacoes.md`). A sessão do MacBook apagou a branch de prova e o clone dela depois das 2 execuções (`git ls-remote` só mostra a marca). Na branch de trabalho, o job de critérios passou no commit 0bbc786: "critérios congelados conferem com a marca criterios-v3.0.0". |
| U3 | concluída | Commit 4e27d5a, com as correções da revisão de C22 no commit seguinte (`revisoes/U3-U4.md`). Testes do executor: 37 de 37 nos 2 pacotes. Testes de aceite com S1: todos passam numa cópia com a correção de D1 (`verificacoes.md`). |
| U4 | concluída, com 1 pendência | Mesmos commits e revisão de U3. Avaliações de C27 em 2026-12-09: Codex e `agy` aprovados; o resultado do Claude Code não vale, pelo defeito D3, e as avaliações dele rodam de novo depois da pergunta 1 de `perguntas.md`. |
| U5 | em andamento | Adaptador do Codex escrito e aprovado nos testes de S2, numa cópia com a correção de D1. Falta integrar às correções de U3 e U4, a revisão de C22 e o commit. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Fechar U5 e seguir para U6 e U7. A pergunta 1 de `perguntas.md` (D1, D2 e D3) não bloqueia U5 a U8, que usam uma cópia de `aceite/` com a correção de D1 fora do repositório, mas bloqueia a rodada final dos testes de aceite e as avaliações do Claude Code.

## Pendências para a U10

- C18: a descrição do PR deve citar a marca `criterios-v3.0.0` (objeto 820e9d539a82ff46d9f06bb2711f2e385d1b9530) e o commit de U2 que ela marca, 29f95afd8a598b3095b8d7f78101eab1b3774b2c.
- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.
- Marca `criterios-v3.0.0-1`: autorizada por Jonathan em 2026-12-09 10:00 UTC (pergunta 1), no commit que corrige D1, D2 e D3 em `aceite/` e refaz o manifesto. Vale para U5 a U10.
- A sessão do executor na nuvem não envia marcas (HTTP 403 em 2026-12-09; o envio à branch de trabalho passa). A marca `criterios-v3.0.0` saiu pela sessão do MacBook, com a autorização escrita de Jonathan. A marca `v3.0.0` pode seguir o mesmo caminho, com o "sim" próprio dela.

## Bloqueios

Nenhum.
