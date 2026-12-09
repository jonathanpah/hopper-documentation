# Estado da execução da 3.0.0

Registro durável da execução da spec (`SPEC.md`, decisão C21). Só dados sintéticos, versões e resumos. As evidências reais ficam na pasta de aceite do MacBook e do Linux.

- Spec aprovada por Jonathan em 2026-12-08 01:52 UTC, com o "sim" aos 3 itens da seção 15 (aprovação, instalação nas contas e janela do Antigravity ligada ao Linux).
- Commit da spec aprovada: f281e29.
- Branch de trabalho: `claude/project-thread-7tig6e`.

## Unidades

| Unidade | Situação | Observação |
| --- | --- | --- |
| U1 | em andamento | Sessão do MacBook ativa na pasta de aceite desde 2026-12-08 22:53 UTC. Itens 1 a 5 feitos: regras provadas, sem resíduo, terminal e janelas provados nas 6 superfícies com a sonda 1 vez por turno. Item 6: redatores anthropic, openai e google provados (google em stream-json, revisão por G15). Lote 1 do canal de C29 recebido (14 arquivos). Faltam o redator xai, os moldes de envelope de cada fabricante, a recaptura isolada de S1 a S3 e os históricos limpos de S3 a S5 (lote 2). Registro no Mac em `u1/RESULTADO-U1.md` da pasta de aceite. |
| U2 | em andamento | Rascunhos independentes de U1 prontos: testes de aceite T01 a T57, conferidor e casos, roteiro, avaliações, verificação do GitHub e `volume.py`. Faltam os valores e os casos de U1 (S3 a S5, volume de S1 e S2, envelopes reais), o manifesto, a marca, a prova de C18 e a revisão de C22. |
| U3 | não iniciada | Depende de U2. |
| U4 | não iniciada | Depende de U3. |
| U5 | não iniciada | Depende de U4. |
| U6 | não iniciada | Depende de U4. |
| U7 | não iniciada | Depende de U4. |
| U8 | não iniciada | Depende de U5, U6 e U7. |
| U9 | não iniciada | Depende de U8. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Receber o lote 2 do canal de C29 e completar U2 com os valores e os casos de U1. Depois, rodar U1, item 9 (limpeza da sonda), e apagar `sonda/`.

## Pendências para a U10

- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.

## Bloqueios

Nenhum.
