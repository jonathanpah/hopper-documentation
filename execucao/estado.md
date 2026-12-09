# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | em andamento | Sessão do MacBook ativa na pasta de aceite desde 2026-12-08 22:53 UTC. Itens 1 a 7 feitos: regras provadas, terminal e janelas nas 6 superfícies, redatores dos 4 fabricantes (o xai pela chamada de 90 mil caracteres), C27 sem janela e históricos de S1 a S6 recebidos pelo canal de C29 (lotes 0 a 2). Falta a retomada (item 8) e a limpeza da sonda (item 9), que a sessão do MacBook está fazendo. Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | em andamento | Testes de aceite T01 a T57, conferidor, roteiro, avaliações, verificação do GitHub e `volume.py` prontos, com os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais) e `aceite/ambiente-u1.json`. Faltam a rodada no programa nulo, o manifesto, a marca, a prova de C18 e a revisão de C22. |
| U3 | não iniciada | Depende de U2. |
| U4 | não iniciada | Depende de U3. |
| U5 | não iniciada | Depende de U4. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Enviar à branch os 2 commits locais de U2, que o modo automático bloqueou. Fechar U1 com a retomada (item 8) e a limpeza da sonda (item 9), e apagar `sonda/`. Depois, rodar os testes no programa nulo, gerar o manifesto e criar a marca `criterios-v3.0.0`.

## Pendências para a U10

- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.

## Bloqueios

- O modo automático da sessão do executor recusou o envio dos commits de U2 à branch de trabalho (casos de aceite e ajuste das avaliações antes da marca). Espera a mensagem de Jonathan que autoriza o envio. Os commits ficam também em `u1/git/branch-pendente.bundle`, nos arquivos do projeto.
