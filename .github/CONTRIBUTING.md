# Contributing to hopper-documentation / Como contribuir com o hopper-documentation

**English** | [Português (Brasil)](#português)

## English

Contributions can fix failures, clarify the writing rules, support new tool versions or improve the documentation. The plugin is in `hopper-documentation/`, with the fixed texts, writing rules and templates in English and Brazilian Portuguese. The specification (`dev/SPEC.md`), the frozen acceptance criteria (`dev/aceite/`) and the executor tests (`dev/tests/`) stay in `dev/`. The Portuguese README and the technical index stay in `docs/`, and the shared GitHub policies and templates stay in `.github/`. A change to the writing rules or templates applies to both languages.

### Start with the problem

For suspected vulnerabilities, follow the [Security Policy](SECURITY.md) and report privately.

Use a bug report for a reproducible failure and a proposal for a specific change. Use [Discussions](https://github.com/jonathanpah/hopper-documentation/discussions) for questions or early ideas. Search existing issues before opening another one.

For changes to the writing rules or templates, explain the current rule, the problem it creates, the desired behavior, evidence and tradeoffs. A proposal is not approval to change the project's rules.

### Preserve the design

- The program does the mechanical work, and the model writes only the content. Do not move mechanical steps back to the model.
- The skill's writing rules and templates are the single source of what the model receives to write documents 3 to 7.
- Document 2 only receives additions. An answer from the model that fails validation is not written.
- The end-of-turn hook must not delay the tool. Failures are recorded in document 1 and in the data folder.
- What is specific to one tool stays in its adapter. The core does not depend on a single tool.
- Text from the conversation and from the documents enters the model input with its block tags turned into text, and every saved output of a tool or of the model goes through masking. A new secret format first enters as a B2 case.
- Keep the program on the Python standard library, compatible with Python 3.9.
- `dev/SPEC.md`, `dev/aceite/` and `.github/workflows/verificar.yml` are frozen criteria. They change only with the maintainer's approval. When an acceptance test fails, fix the package, not the test.
- Distinguish observed behavior from documentation claims and assumptions. Do not claim speed or cost improvements without comparable measurements.

### Open a pull request

1. Fork the repository and create a branch for one coherent change.
2. From the repository root, run the executor tests and the acceptance tests in both languages, as in the [Tests section of the README](../README.md#tests). Add or update executor tests for the behavior you change.
3. Open a pull request to `main`, explaining the problem, the resulting behavior, the verification and the limitations.

A pull request proposes a change. It does not change this repository until the maintainer merges it.

### Verify proportionately

- For program changes, run the tests above and, when the change affects model calls or hooks, one real run in the affected tool. Record the tool version and the observed result.
- For writing rule changes, compare the documents produced before and after on the same synthetic conversation.
- For tool compatibility claims, keep separate claims for installation, skill discovery, hook discovery, hook execution and document content. Passing one does not establish the others.

Use synthetic conversations and disposable folders. Never submit passwords, access tokens, private keys, personal data, private conversation histories or documents with sensitive data still in them.

### Review and releases

Jonathan Honorio maintains the project and decides whether a change is accepted. Review does not imply a promised response time or acceptance. A release identifies a selected version and describes its changes and known limitations.

By submitting a contribution, you agree that it is provided under this repository's [MIT License](../LICENSE). Follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Português

Contribuições podem corrigir falhas, esclarecer as regras de escrita, dar suporte a novas versões das ferramentas ou melhorar a documentação. O plugin fica em `hopper-documentation/`, com os textos fixos, as regras de escrita e os modelos em inglês e em português do Brasil. A especificação (`dev/SPEC.md`), os critérios de aceite congelados (`dev/aceite/`) e os testes do executor (`dev/tests/`) ficam em `dev/`. O README em português e o índice técnico ficam em `docs/`, e as políticas e os modelos compartilhados do GitHub ficam em `.github/`. Uma mudança nas regras de escrita ou nos modelos vale para os 2 idiomas.

### Comece pelo problema

Em caso de suspeita de vulnerabilidade, siga a [Política de segurança](SECURITY.md#português) e relate de forma privada.

Use um relato de bug para uma falha reproduzível e uma proposta para uma mudança específica. Use as [Discussions](https://github.com/jonathanpah/hopper-documentation/discussions) para perguntas ou ideias iniciais. Procure nas issues existentes antes de abrir outra.

Para mudanças nas regras de escrita ou nos modelos, explique a regra atual, o problema que ela cria, o comportamento desejado, as evidências e os prós e contras. Uma proposta não é aprovação para mudar as regras do projeto.

### Preserve o design

- O programa faz o trabalho mecânico, e o modelo escreve só o conteúdo. Não devolva etapas mecânicas ao modelo.
- As regras de escrita e os modelos da skill são a fonte única do que o modelo recebe para escrever os documentos 3 a 7.
- O documento 2 só recebe acréscimos. Uma resposta do modelo que não passa na validação não é gravada.
- O gatilho de fim de turno não pode atrasar a ferramenta. As falhas ficam registradas no documento 1 e na pasta de dados.
- O que é próprio de uma ferramenta fica no adaptador dela. O núcleo não depende de uma ferramenta só.
- O texto da conversa e dos documentos entra na entrada do modelo com as marcas de bloco trocadas por texto, e toda saída gravada da ferramenta ou do modelo passa pela ocultação. Um formato novo de segredo entra primeiro como caso B2.
- Mantenha o programa apenas com a biblioteca padrão do Python e compatível com Python 3.9.
- `dev/SPEC.md`, `dev/aceite/` e `.github/workflows/verificar.yml` são critérios congelados. Eles só mudam com a aprovação do mantenedor. Quando um teste de aceite reprova, corrija o pacote, não o teste.
- Diferencie o comportamento observado das afirmações da documentação e das suposições. Não afirme ganhos de velocidade ou de custo sem medições comparáveis.

### Abra um pull request

1. Faça um fork do repositório e crie um branch para uma única mudança coerente.
2. Na raiz do repositório, rode os testes do executor e os testes de aceite nos 2 idiomas, como na [seção Testes do README](../docs/README.pt-br.md#testes). Adicione ou atualize testes do executor para o comportamento que você mudar.
3. Abra um pull request para `main`. Explique o problema, o comportamento resultante, a verificação e as limitações.

Um pull request propõe uma mudança. Ele não altera este repositório até que o mantenedor faça o merge.

### Verifique de forma proporcional

- Em mudanças no programa, rode os testes acima. Quando a mudança afetar chamadas ao modelo ou gatilhos, faça também uma execução real na ferramenta afetada. Registre a versão da ferramenta e o resultado observado.
- Em mudanças nas regras de escrita, compare os documentos produzidos antes e depois, com a mesma conversa sintética.
- Em afirmações de compatibilidade com uma ferramenta, mantenha afirmações separadas para instalação, descoberta da skill, descoberta do gatilho, execução do gatilho e conteúdo dos documentos. O sucesso de uma não comprova as outras.

Use conversas sintéticas e pastas descartáveis. Nunca envie senhas, tokens de acesso, chaves privadas, dados pessoais, históricos privados de conversa nem documentos com dados sensíveis.

### Revisão e lançamentos

Jonathan Honorio mantém o projeto e decide se uma mudança é aceita. A revisão não implica promessa de prazo de resposta nem de aceitação. Um lançamento identifica uma versão escolhida e descreve as mudanças e as limitações conhecidas dela.

Ao enviar uma contribuição, você concorda que ela é fornecida sob a [Licença MIT](../LICENSE) deste repositório. Siga o [Código de conduta](CODE_OF_CONDUCT.md#português).
