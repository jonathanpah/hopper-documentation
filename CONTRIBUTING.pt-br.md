# Como contribuir com o hopper-documentation

Contribuições podem corrigir falhas, esclarecer as regras de escrita, dar suporte a novas versões das ferramentas ou melhorar a documentação. O plugin fica em `hopper-documentation/`, com os textos fixos, as regras de escrita e os modelos em inglês e em português do Brasil. A especificação (`SPEC.md`), os critérios de aceite congelados (`aceite/`), os testes do executor (`tests/`), a documentação e as políticas e os modelos compartilhados do GitHub ficam na raiz do repositório. Uma mudança nas regras de escrita ou nos modelos vale para os 2 idiomas.

## Comece pelo problema

Em caso de suspeita de vulnerabilidade, siga a [Política de segurança](SECURITY.pt-br.md) e relate de forma privada.

Use um relato de bug para uma falha reproduzível e uma proposta para uma mudança específica. Use as [Discussions](https://github.com/jonathanpah/hopper-documentation/discussions) para perguntas ou ideias iniciais. Procure nas issues existentes antes de abrir outra.

Para mudanças nas regras de escrita ou nos modelos, explique a regra atual, o problema que ela cria, o comportamento desejado, as evidências e os prós e contras. Uma proposta não é aprovação para mudar as regras do projeto.

## Preserve o design

- O programa faz o trabalho mecânico, e o modelo escreve só o conteúdo. Não devolva etapas mecânicas ao modelo.
- As regras de escrita e os modelos da skill são a fonte única do que o modelo recebe para escrever os documentos 3 a 7.
- O documento 2 só recebe acréscimos. Uma resposta do modelo que não passa na validação não é gravada.
- O gatilho de fim de turno não pode atrasar a ferramenta. As falhas ficam registradas no documento 1 e na pasta de dados.
- O que é próprio de uma ferramenta fica no adaptador dela. O núcleo não depende de uma ferramenta só.
- O texto da conversa e dos documentos entra na entrada do modelo com as marcas de bloco trocadas por texto, e toda saída gravada da ferramenta ou do modelo passa pela ocultação. Um formato novo de segredo entra primeiro como caso B2.
- Mantenha o programa apenas com a biblioteca padrão do Python e compatível com Python 3.9.
- `SPEC.md`, `aceite/` e `.github/workflows/verificar.yml` são critérios congelados. Eles só mudam com a aprovação do mantenedor. Quando um teste de aceite reprova, corrija o pacote, não o teste.
- Diferencie o comportamento observado das afirmações da documentação e das suposições. Não afirme ganhos de velocidade ou de custo sem medições comparáveis.

## Abra um pull request

1. Faça um fork do repositório e crie um branch para uma única mudança coerente.
2. Na raiz do repositório, rode os testes do executor e os testes de aceite nos 2 idiomas, como na seção Testes do README. Adicione ou atualize testes do executor para o comportamento que você mudar.
3. Abra um pull request para `main`. Explique o problema, o comportamento resultante, a verificação e as limitações.

Um pull request propõe uma mudança. Ele não altera este repositório até que o mantenedor faça o merge.

## Verifique de forma proporcional

- Em mudanças no programa, rode os testes acima. Quando a mudança afetar chamadas ao modelo ou gatilhos, faça também uma execução real na ferramenta afetada. Registre a versão da ferramenta e o resultado observado.
- Em mudanças nas regras de escrita, compare os documentos produzidos antes e depois, com a mesma conversa sintética.
- Em afirmações de compatibilidade com uma ferramenta, mantenha afirmações separadas para instalação, descoberta da skill, descoberta do gatilho, execução do gatilho e conteúdo dos documentos. O sucesso de uma não comprova as outras.

Use conversas sintéticas e pastas descartáveis. Nunca envie senhas, tokens de acesso, chaves privadas, dados pessoais, históricos privados de conversa nem documentos com dados sensíveis.

## Revisão e lançamentos

Jonathan Honorio mantém o projeto e decide se uma mudança é aceita. A revisão não implica promessa de prazo de resposta nem de aceitação. Um lançamento identifica uma versão escolhida e descreve as mudanças e as limitações conhecidas dela.

Ao enviar uma contribuição, você concorda que ela é fornecida sob a [Licença MIT](LICENSE) deste repositório. Siga o [Código de conduta](CODE_OF_CONDUCT.pt-br.md).
