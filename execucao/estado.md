# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | concluída | Itens 1 a 9 feitos em 2026-12-09, com a sessão do MacBook na pasta de aceite. Regras provadas, sonda nas 6 superfícies, redatores dos 4 fabricantes (12 chamadas reais, 8 no item 6 e 4 na revisão de C22, `tentativas.md`), C27 sem janela, históricos de S1 a S6 recebidos pelo canal de C29, retomada por sessão nova e limpeza da sonda, com 3 diferenças de SHA-256 sem conteúdo da sonda (`verificacoes.md`). Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | em andamento | Testes de aceite T01 a T57, conferidor, roteiro, avaliações, verificação do GitHub e `volume.py` prontos, com os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais) e `aceite/ambiente-u1.json`. Revisão de C22 feita em 2 passadas (C20), com os achados tratados em `revisoes/U1.md` e `revisoes/U2.md`. Última rodada no programa nulo em 2026-12-09, depois da 2ª passada: 85 de 93 testes reprovam na asserção em cada pacote, 0 erro (`verificacoes.md`). Commits enviados à branch em 2026-12-09 com o ok de Jonathan. Manifesto `aceite/MANIFESTO.sha256` no commit 9b178a6, com 313 critérios. Faltam a marca `criterios-v3.0.0` nesse commit e a prova de C18 (Bloqueios). |
| U3 | não iniciada | Depende de U2. |
| U4 | não iniciada | Depende de U3. |
| U5 | não iniciada | Depende de U4. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Criar a marca `criterios-v3.0.0` no commit 9b178a6 e fazer a prova de C18 na branch `prova-criterios-c18`, pelo canal que Jonathan escolher (Bloqueios). Depois, fechar U2 e seguir para U3.

## Pendências para a U10

- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.

## Bloqueios

- U2 · bloqueado · o envio da marca `criterios-v3.0.0` foi recusado com HTTP 403. O repositório não tem regras que barrem marcas (`gh api repos/jonathanpah/hopper-documentation/rulesets` devolve `[]`). Inferência: a sessão do executor só envia à própria branch de trabalho, e a branch `prova-criterios-c18` de C18 cai na mesma regra, sem teste · `git push --atomic origin claude/project-thread-7tig6e refs/tags/criterios-v3.0.0` saiu com "error: RPC failed; HTTP 403 curl 22", e o envio só da branch de trabalho passou (421bb23..9b178a6) · na sessão do executor, criar uma marca anotada e enviá-la com `git push origin refs/tags/<marca>`.
- U2 · bloqueado · 2 defeitos nos critérios do manifesto 9b178a6, antes da marca. O T06 de borda (`test_R06_pasta_de_dados_sem_gravacao`) passa no programa nulo fora de root, contra G04. O T55 acusa a linha 438 de `aceite/testes/test_redator.py`, com o token sintético literal da 2ª passada, e reprovaria depois de U8, o que trava a U10 por C19. O modo automático recusou a correção sem a autorização de Jonathan · execução 48254883770 da verificação do GitHub e a busca de T55 local (105 achados, 1 fora das pastas da 0.1.1) · rodar `test_gatilho` sem root e `test_repositorio` em `aceite/testes`. Correção proposta: controle positivo em ambiente separado no T06, como em T03, T15 e T31, e o valor sintético em constante no T30; depois, manifesto novo e a marca nesse commit.
