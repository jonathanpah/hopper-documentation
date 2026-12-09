# Verificações

Só acréscimos (decisão C21). Cada linha resume uma execução de verificador, com o total de verificações rodadas, aprovadas, reprovadas e bloqueadas.

| Data | Unidade | Verificador | Rodadas | Aprovadas | Reprovadas | Bloqueadas | Observação |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-08 | U2 | Testes de aceite no programa nulo, rascunho sem os casos de U1, pacotes pt-br e en, Python 3.13, Linux | 88 testes em cada pacote | 6 (os 6 do conferidor, que não usam o programa) | 80, todos na asserção do requisito, sem erro | 2 pulados por rodar como root (T01 e T06, casos de pasta sem permissão de gravação) | T15 e T48 passavam e ganharam a asserção positiva de G04. A linha por teste fica para a rodada final de U2, com os casos de U1. |
| 2026-12-08 | U2 | T55 em cópia temporária do repositório com 1 arquivo a mais (G04) | 1 | 0 | 1 | 0 | Os 5 padrões do arquivo acrescentado aparecem: e-mail, IP, 2 caminhos com nome de usuário e valor que a ocultação trocaria. Um banco SQLite com e-mail em registro apagado também reprova. |
| 2026-12-08 | U2 | T54 na branch de trabalho (G04) | 1 | 0 | 1 | 0 | Reprova pelos arquivos da 0.1.1, que saem em U8. |
| 2026-12-08 | U1 | Canal de C29, lote 0 (SHA-256 do arquivo montado) | 2 | 2 | 0 | 0 | `b5-stop-session-title.json` (9ff1aafc…facc5) e `redator_u1-stream-json.diff` (e71d8c19…b3bdf) montaram com o SHA-256 informado. O diff entrou em `sonda/redator_u1.py`, e a entrada virou o caso B5 `claude-session-title.json`. |
| 2026-12-08 | U1 | T55 no repositório com o caso B5 novo | 1 | 0 | 1 | 0 | O caso novo passa. Os achados restantes são só dos arquivos da 0.1.1 nos pacotes, que saem em U8. |
