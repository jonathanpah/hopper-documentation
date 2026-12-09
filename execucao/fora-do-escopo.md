# Achados fora do escopo da unidade

Decisão C22. Achados de revisão que não pertencem à unidade revisada.

| Data | Unidade | Achado | Destino |
| --- | --- | --- | --- |
| 2026-12-09 | U1 | `aceite/volume.py` conta 3 imagens no caso S4, 1 por linha do bloco `<image_files>`. | U2, corrigido em 0424c97. |
| 2026-12-09 | U1 | T30, T31 e `ORCAMENTOS` seguem revisões do Anexo D que o revisor não viu. | U2, sem mudança: revisões em `execucao/decisoes.md`; teste dos orçamentos em T43. |
| 2026-12-09 | U1 | O `caso.json` de S3, S4 e S5 não tem o campo `volume`. | U2, corrigido em 0424c97. |
| 2026-12-09 | U2 | A limpeza de U1 em S3 trocou conteúdos inteiros, além das 4 trocas de C29. | U1, sem mudança: troca registrada em `execucao/decisoes.md` (C29, 2026-12-08). |
| 2026-12-09 | U3 e U4 | Reprovações de aceite que usam S2 a S5, inclusive a parte do Codex de R17 de outra conversa, R36 e R45. | U5 a U7. |
| 2026-12-09 | U3 e U4 | R50, R54 e R55 reprovam pelos arquivos da 0.1.1, e `<pacote>/hooks/hooks.json` ainda tem o `PreCompact` da 0.1.1. | U8. |
| 2026-12-09 | U3 e U4 | Num documento da versão 2.x cuja âncora sumiu do histórico, a cópia segue pelo minuto do cabeçalho (caso de borda de R20) e pode repetir os registros do meio da última mensagem, porque o documento 2 só guarda o 1º e o último registro de cada mensagem (2ª passada da revisão, achado 2 da 1ª passada). | Sem unidade: risco aceito pelo texto de R20, que manda seguir pela data e hora. Só acontece quando o histórico de uma conversa da versão 2.x perde o registro da âncora. |
| 2026-12-09 | U3 e U4 | A linha "Redator" do documento 7 depois de reaplicar diários (R47) mostra só os modelos das partes feitas no processo atual. | U5, com R47 no Codex. |
| 2026-12-09 | U5 | Os 12 riscos com o Codex real da revisão de U5 (`revisoes/U5.md`): ferramentas do redator, gravações e rede do app-server, caminhos de `-o` e do esquema, métodos experimentais, itens desconhecidos, textos de recusa, subagentes, custo do `.zst`, `AGENTS.md` global, ambiente herdado, turno sem `startedAt` e catálogo com skill quebrada. | U9, nas superfícies com o Codex real. |
| 2026-12-09 | U6 | Os riscos com o Grok Build real da revisão de U6 (`revisoes/U6.md`): SQLite em modo WAL criando `-wal` e `-shm` na pasta do Grok; rowid reaproveitado ou VACUUM mudando a âncora; regravação por conteúdo (`ON CONFLICT REPLACE`) levando uma mensagem ao fim; ordem por rowid diferente da ordem da conversa; trava exclusiva do agent host; saída do redator em várias linhas ou entre cercas e chave de `modelUsage` com sufixo; blocos renomeados (`tool-call`, `toolName`) perdendo linhas de ferramenta e o pedido sem aviso; linha auxiliar nova no JSONL do editor; e o texto de recusa inferido (`decisoes.md`, C09 no Grok Build). | U9, nas superfícies com o Grok Build real. |
| 2026-12-09 | U6 | T47 reprova pelo critério em S4, e em S3 em qualquer dia diferente de 2026-12-09 (D4). | Pergunta 3 de `perguntas.md`. |
| 2026-12-09 | U6 | 2ª passada da revisão de U6, achado 2: uma sessão do Grok Build que já tem mensagens JSON e passa a gravar mensagens numa forma binária nova continua sem aviso, porque nada separa essa mensagem de um blob de arquivo ou de hash. O texto de recusa inferido também pode pegar uma chamada interrompida (`aborted ... user`). | U9, nas superfícies com o Grok Build real. |
