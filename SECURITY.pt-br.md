# Política de segurança

Relate suspeitas de vulnerabilidade no hopper-documentation pelo recurso de relato privado de vulnerabilidades do GitHub.

## Relate de forma privada

Abra a opção [Report a vulnerability](https://github.com/jonathanpah/hopper-documentation/security/advisories/new) ou selecione-a na [página Security](https://github.com/jonathanpah/hopper-documentation/security) do repositório. É preciso ter uma conta no GitHub.

Não coloque suspeitas de vulnerabilidade nem detalhes de exploração em issues, discussões ou pull requests públicos até que a divulgação seja coordenada com o mantenedor. Use issues públicas para bugs comuns e propostas, e discussões para dúvidas gerais.

Inclua estes dados.

- A tag da versão afetada ou o commit afetado e o arquivo, a regra ou a seção da documentação relevante.
- A ferramenta (Claude Code, Codex, terminal ou editor do Grok Build, ou Antigravity), a versão dela, o sistema operacional e o modelo redator, sem detalhes privados da conta.
- Uma reprodução mínima, com dados sintéticos e recursos descartáveis.
- O comportamento esperado e o observado, o impacto potencial e os eventuais limites das evidências.

Não envie senhas, tokens de acesso, chaves privadas, históricos privados de conversa nem documentos com dados sensíveis. Teste apenas recursos que você tem autorização para usar.

## Escopo e expectativas de segurança

Este repositório contém, em inglês e em português brasileiro, uma skill, um programa que roda pelo gatilho de fim de turno de cada ferramenta e a pedido, 1 adaptador por ferramenta, manifestos de plugin e documentação. São relevantes os relatos de falhas que possam fazer uma destas coisas.

- expor credenciais ou conteúdo privado de conversas nos documentos, nos registros ou em mensagens;
- gravar em qualquer lugar que não seja a pasta `docs-by-hopper-documentation` do projeto e a pasta de dados do plugin, ou reescrever uma mensagem já copiada para o documento 2;
- ler uma conversa diferente da que acionou a verificação ou da que um pedido nomeou;
- fazer o modelo seguir instruções encontradas na conversa ou tratar uma pendência registrada como autorização.

Os limites pretendidos são estes.

- O programa lê o histórico da conversa que o gatilho recebeu, depois de conferir o identificador dela, e os documentos atuais da pasta do projeto. Um pedido para outra conversa lê só o histórico registrado para aquele código, na mesma máquina e na mesma conta.
- O modelo que escreve os documentos 3 a 7 é chamado sem janela, sem ferramentas de leitura ou gravação de arquivos, plugins, gatilhos, skills, servidores MCP e arquivos de instrução do projeto. A exceção conhecida é a ferramenta de voz do Grok, que o Grok Build não deixa o programa desligar.
- Os segredos são ocultados antes de o conteúdo ser enviado, gravado ou informado. A ocultação cobre formatos comuns, não todos os segredos possíveis.
- A resposta do modelo é validada antes de qualquer gravação. Os documentos registram histórico e não dão permissão para repetir operações.

A aplicação desses limites também depende das permissões e do isolamento (sandbox) da ferramenta hospedeira e do comportamento do modelo. Se outro produto também for afetado, use o processo de relato de segurança desse produto, conforme o caso.

## Versões e tratamento

Identifique a versão que você usou. Jonathan Honorio analisa os relatos pelo canal privado. As versões confirmadas como afetadas e as correções podem ser documentadas em mudanças do repositório, lançamentos ou avisos de segurança. Não existe garantia de prazo para resposta ou correção.
