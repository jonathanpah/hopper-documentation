# Security Policy / Política de segurança

**English** | [Português (Brasil)](#português)

## English

Report suspected vulnerabilities in hopper-documentation through GitHub's private vulnerability reporting.

### Report privately

Open [Report a vulnerability](https://github.com/jonathanpah/hopper-documentation/security/advisories/new), or select that option on the repository's [Security page](https://github.com/jonathanpah/hopper-documentation/security). A GitHub account is required.

Keep suspected vulnerabilities and exploit details out of public issues, discussions and pull requests until disclosure is coordinated with the maintainer. Use public issues for ordinary bugs and proposals, and discussions for general questions.

Include:

- The affected release tag or commit and the relevant file, rule or documentation section.
- The tool (Claude Code, Codex, Grok Build terminal or editor, or Antigravity), its version, the operating system and the writer model, without private account details.
- A minimal reproduction with synthetic data and disposable resources.
- Expected and observed behavior, potential impact and any limits of the evidence.

Do not submit passwords, access tokens, private keys, private conversation histories or documents with sensitive data still in them. Test only resources you are authorized to use.

### Scope and security expectations

This repository contains, in English and Brazilian Portuguese, a skill, a program that runs from each tool's end-of-turn hook and on request, 1 adapter per tool, plugin manifests and documentation. Relevant reports include flaws that could:

- expose credentials or private conversation content in the documents, logs or messages;
- write anywhere other than the project's `docs-by-hopper-documentation` folder and the plugin's data folder, or rewrite a message already copied to document 2;
- read a conversation other than the one that triggered the check or the one named in a request;
- make the model follow instructions found in the conversation, or treat a recorded pending item as an authorization.

The intended boundaries are:

- The program reads the history of the conversation the hook received, after checking its identifier, and the current documents of the project folder. A request for another conversation reads only the history recorded for that code on the same machine and account.
- The model that writes documents 3 to 7 is called without a window, without file read or write tools, plugins, hooks, skills, MCP servers or the project's instruction files. The known exception is the Grok voice tool, which Grok Build does not let the program turn off.
- Secrets are masked before content is sent, written or reported. Masking covers common formats, not every possible secret.
- The model's answer is validated before anything is written. The documents record history and do not grant permission to repeat operations.

Enforcement also depends on the host tool's permissions, sandbox and model behavior. If another product is also affected, use that product's security reporting process as appropriate.

### Versions and handling

Identify the version you used. Jonathan Honorio reviews reports through the private reporting channel. Confirmed affected versions and fixes can be documented in repository changes, releases or security advisories. No response or remediation deadline is guaranteed.

## Português

Relate suspeitas de vulnerabilidade no hopper-documentation pelo recurso de relato privado de vulnerabilidades do GitHub.

### Relate de forma privada

Abra a opção [Report a vulnerability](https://github.com/jonathanpah/hopper-documentation/security/advisories/new) ou selecione-a na [página Security](https://github.com/jonathanpah/hopper-documentation/security) do repositório. É preciso ter uma conta no GitHub.

Não coloque suspeitas de vulnerabilidade nem detalhes de exploração em issues, discussões ou pull requests públicos até que a divulgação seja coordenada com o mantenedor. Use issues públicas para bugs comuns e propostas, e discussões para dúvidas gerais.

Inclua estes dados.

- A tag da versão afetada ou o commit afetado e o arquivo, a regra ou a seção da documentação relevante.
- A ferramenta (Claude Code, Codex, terminal ou editor do Grok Build, ou Antigravity), a versão dela, o sistema operacional e o modelo redator, sem detalhes privados da conta.
- Uma reprodução mínima, com dados sintéticos e recursos descartáveis.
- O comportamento esperado e o observado, o impacto potencial e os eventuais limites das evidências.

Não envie senhas, tokens de acesso, chaves privadas, históricos privados de conversa nem documentos com dados sensíveis. Teste apenas recursos que você tem autorização para usar.

### Escopo e expectativas de segurança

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

### Versões e tratamento

Identifique a versão que você usou. Jonathan Honorio analisa os relatos pelo canal privado. As versões confirmadas como afetadas e as correções podem ser documentadas em mudanças do repositório, lançamentos ou avisos de segurança. Não existe garantia de prazo para resposta ou correção.
