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
| U3 | concluída | Commit 4e27d5a, com as correções das 2 passadas da revisão de C22 nos commits seguintes (`revisoes/U3-U4.md`). Testes do executor: 42 de 42 nos 2 pacotes. Testes de aceite com S1: todos passam (`verificacoes.md`). |
| U4 | concluída | Mesmos commits e revisão de U3. Avaliações de C27 em 2026-12-09: Codex e `agy` aprovados. Na 2ª execução do Claude Code, depois da correção de D3, 11 de 12; `en/yes-continue-tomorrow` reprovou nas 3 tentativas. Com a autorização da pergunta 2, a descrição da skill ganhou o trecho de sessão nova (commit 9570eb3, marca `criterios-v3.0.0-2`), e a 3ª execução do Claude Code aprovou os 12 casos na 1ª tentativa (`verificacoes.md`). |
| U5 | concluída | Adaptador do Codex, com as correções da revisão de C22 (`revisoes/U5.md`). Testes do executor: 50 de 50 nos 2 pacotes. Testes de aceite: nenhum subteste de S2 reprova (`verificacoes.md`). Os 12 riscos com o Codex real ficam para U9. |
| U6 | concluída | Adaptador do Grok Build, terminal e editor, com as correções das 2 passadas da revisão de C22 (`revisoes/U6.md`). Testes do executor: 71 de 71 nos 2 pacotes. Testes de aceite: fora de S5, só reprova R47 em S4, pelo defeito D4 do critério (pergunta 3 de `perguntas.md`), e R50, R54 e R55, de U8 (`verificacoes.md`). Os riscos com o Grok Build real ficam para U9. |
| U7 | concluída | Adaptador do Antigravity, com as correções das 2 passadas da revisão de C22 (`revisoes/U7.md`). Testes do executor: 87 de 87 nos 2 pacotes. Testes de aceite: todos os subtestes de s5 passam; reprovam só R47 em S4 (D4, pergunta 3 de `perguntas.md`) e R50, R54 e R55, de U8 (`verificacoes.md`). Os riscos com o Antigravity real ficam para U9. |
| U8 | concluída | Pacotes pt-br e en com os 4 manifestos e os catálogos, documentação nos 2 idiomas, `scripts/build.py` e `tests/test_build.py`, com as correções das 2 passadas da revisão de C22 (`revisoes/U8.md`). Testes do executor: 102 de 102 nos 2 pacotes. Testes de aceite (marca `criterios-v3.0.0-3`): 91 de 93 nos 2 pacotes, sem reprovação, com 2 pulados por rodar como root (`verificacoes.md`). |
| U9 | em andamento | Instalação da 3.0.0 feita nas 2 contas pela sessão do MacBook. S1, S2, S3 e S6 aprovados, e S5 aprovado pelo `agy` nos passos F-C e F-V (`verificacoes.md`). Em 2026-12-10, com a autorização escrita de Jonathan (J21), entraram o teto das listas enviadas ao redator (R29, Anexo D), a descrição só com pedido explícito (R18, C27, 8 casos por idioma), o limite de 80 chamadas reais (C20) e o modelo e o esforço de cada redator em `config.json` (C23, J22), para a marca `criterios-v3.0.0-4`. Chamadas reais: 52 de 80 (`tentativas.md`). As avaliações de C27 já rodaram em U9 com a descrição anterior, e a descrição nova vai à execução de U10 (C20). Faltam S4, o restante de S5, o Orca (F-R) e os apps, que dependem dos acessos de tela no MacBook. |
| U10 | não iniciada | Depende de U9. Merge e marca `v3.0.0` pedem novo "sim". |

## Próximo passo

Pela sessão do MacBook: atualizar as instalações pelo Anexo H ("Atualizar durante U9") para o commit da limpeza do código, conferir os arquivos instalados por SHA-256 e seguir com S4, o restante de S5, o Orca e os apps quando os acessos de tela estiverem liberados.

## Pendências para a U10

- C18: a descrição do PR deve citar a marca `criterios-v3.0.0` (objeto 820e9d539a82ff46d9f06bb2711f2e385d1b9530) e o commit de U2 que ela marca, 29f95afd8a598b3095b8d7f78101eab1b3774b2c.
- O commit 2e79f50 gravou em `execucao/decisoes.md` 1 caminho com o nome de usuário real do Mac. O arquivo foi corrigido, mas o commit continua no histórico da branch. A incorporação à `main` deve ser por squash, ou Jonathan decide antes se a branch tem o histórico reescrito.
- Marca `criterios-v3.0.0-1`: autorizada por Jonathan em 2026-12-09 10:00 UTC (pergunta 1) e enviada pela sessão do MacBook (objeto 783bbad38e8d006251f2f599c9044db3b0ef7884, commit 8b61a29aa82df08271e442755c7f93184882c4ce). Vale para U5 a U10, e a descrição do PR deve citá-la junto com `criterios-v3.0.0`.
- A sessão do executor na nuvem não envia marcas (HTTP 403 em 2026-12-09; o envio à branch de trabalho passa). A marca `criterios-v3.0.0` saiu pela sessão do MacBook, com a autorização escrita de Jonathan. A marca `v3.0.0` pode seguir o mesmo caminho, com o "sim" próprio dela.
- Marca `criterios-v3.0.0-2`: autorizada por Jonathan em 2026-12-09 10:37 UTC (pergunta 2), para a descrição da skill, e enviada pela sessão do MacBook (objeto 1c6590effd55d4d9402a46f43d6c3ab987f36307, commit 9570eb39e930ca650c1e8195034bc8079f5560b8). Vale a partir de U6, e a descrição do PR deve citá-la junto com as outras 2.
- Marca `criterios-v3.0.0-3`: autorizada por Jonathan em 2026-12-09 12:51 UTC (pergunta 3), para a data da pasta da conversa em T47 (D4). Enviada pela sessão do MacBook (objeto 544b956b0c60cdee7c53b24073e9e762c6874c0c, commit cdf56e2af95dad528a34836154ec40bf8906ab2f). Vale a partir de U8, e a descrição do PR deve citá-la junto com as outras 3.
- Marca `criterios-v3.0.0-4`: autorizada por Jonathan em 2026-12-10 11:20 UTC, na thread de trabalho (J21), para R18, R29, C20, C23, C27 e o Anexo D. Enviada pela sessão do MacBook (objeto dc0c0f2bde6dfb116652258b49ffdfea6334160b, commit 30faae11bf49cb4bf166ff2045e88b8b767ea20b). A descrição do PR deve citá-la junto com as outras 4.
- R42: o texto de R42 não limita a reutilização do identificador à conversa, e os testes congelados T36 e T45 exigem a reutilização só dentro dela. A entrega segue os testes (G03, decisão de U5 em `decisoes.md`). Na U10, Jonathan decide se o texto de R42 muda.

## Bloqueios

Nenhum.
