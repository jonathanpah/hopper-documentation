# Sonda de U1

Plugin temporário da prova do ambiente (U1) da spec `SPEC.md` (Anexo G). Tem a estrutura do Anexo C, com o nome `hopper-documentation-sonda`, para não se confundir com os plugins das versões 2.x e 0.1.x.

- O gatilho grava a entrada, a hora, o `PATH`, os nomes das variáveis de ambiente e a pasta de trabalho em `<pasta de dados>/sonda/`, inicia um processo separado que espera 30 segundos e grava a hora, e sai com código 0 e saída vazia.
- O gatilho só age quando a entrada ou a pasta de trabalho citam `hopper-aceite-3.0.0`. Nas outras conversas, ele sai sem gravar nada.
- O comando `pedido` imprime a linha fixa do Anexo E.
- Os manifestos seguem as referências lidas em 2026-12-08: `.cursor-plugin/plugin.json` aponta o arquivo de gatilho pelo campo `hooks` ([plugins do editor](https://docs.grok.com/build/agents-window/reference/plugins)); `.antigravity-plugin/plugin.json` não aceita campo de gatilho, e o Antigravity lê o `hooks.json` da raiz ([plugins do Antigravity](https://antigravity.google/docs/build-plugins)).

O programa `redator_u1.py` faz a chamada real a cada redator de U1, item 6, com as opções do Anexo D. A entrada é sintética: as regras de escrita e os modelos da versão 2.1.0 (pasta `material/`, iguais no anth e no openai) e um trecho novo feito de parágrafos deste `SPEC.md`, no formato do documento 2, com exatamente 600 mil caracteres. O programa confere a resposta contra o esquema, a pasta temporária vazia e a pasta do projeto de teste sem mudança, e conta as chamadas reais (C20). `python3 sonda/redator_u1.py --help` mostra os comandos.

O executor apaga esta pasta no fim de U1.
