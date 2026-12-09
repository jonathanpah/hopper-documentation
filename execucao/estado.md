# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | concluída | Itens 1 a 9 feitos em 2026-12-09, com a sessão do MacBook na pasta de aceite. Regras provadas, sonda nas 6 superfícies, redatores dos 4 fabricantes (8 chamadas reais), C27 sem janela, históricos de S1 a S6 recebidos pelo canal de C29, retomada por sessão nova e limpeza da sonda, com 3 diferenças de SHA-256 sem conteúdo da sonda (`verificacoes.md`). Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | em andamento | Testes de aceite T01 a T57, conferidor, roteiro, avaliações, verificação do GitHub e `volume.py` prontos, com os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais) e `aceite/ambiente-u1.json`. Revisão de C22 feita em 2 passadas (C20), com os achados tratados em `revisoes/U1.md` e `revisoes/U2.md`. Última rodada no programa nulo em 2026-12-09, depois da 2ª passada: 85 de 93 testes reprovam na asserção em cada pacote, 0 erro (`verificacoes.md`). Faltam o manifesto, a marca e a prova de C18, que dependem do envio à branch. |
| U3 | não iniciada | Depende de U2. |
| U4 | não iniciada | Depende de U3. |
| U5 | não iniciada | Depende de U4. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Enviar à branch os commits locais de U1 e U2, que o modo automático bloqueou. Depois, gerar `aceite/MANIFESTO.sha256`, criar a marca `criterios-v3.0.0` e fazer a prova de C18 na branch `prova-criterios-c18`. A revisão de C22 de U1 e U2 terminou nas 2 passadas.

## Pendências para a U10

- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.

## Bloqueios

- O modo automático da sessão do executor recusou o envio dos commits de U2 à branch de trabalho (casos de aceite e ajuste das avaliações antes da marca). Espera a mensagem de Jonathan que autoriza o envio. Os commits ficam também em `u1/git/branch-pendente.bundle`, nos arquivos do projeto.
