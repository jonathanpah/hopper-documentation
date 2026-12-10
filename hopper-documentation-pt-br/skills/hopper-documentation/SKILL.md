---
name: hopper-documentation
description: Documenta a conversa atual em 7 documentos (índice, conversa integral, conversa simplificada, decisões, funções implementadas, pendências e handoff) na pasta docs-by-hopper-documentation do projeto, no Claude Code, no Codex, no Grok Build e no Antigravity. Use só quando o usuário pedir de forma explícita para documentar ou registrar a conversa ou a sessão, salvar o progresso, fazer um handoff ou deixar o necessário para continuar em uma sessão nova. Não use quando a mensagem só citar documentação, para documentar código nem para explicar, revisar ou editar esta skill.
---

# hopper-documentation

## O que a skill produz

A skill registra a conversa em 7 documentos Markdown na pasta `docs-by-hopper-documentation` do projeto. Cada conversa tem 1 subpasta, com a data da primeira mensagem e o código da conversa. Os documentos 1, 4, 5 e 6 ficam na raiz da pasta e valem para todas as conversas do projeto, de qualquer ferramenta.

- O índice traz a ordem de leitura e 1 linha por conversa, com a ferramenta, a última rodada e o assunto.
- A conversa integral recebe as mensagens por acréscimo. O programa oculta segredos e resume cada uso de ferramenta em 1 linha.
- A conversa simplificada reescreve cada trecho em frases curtas, com a origem de cada parágrafo.
- As decisões, as funções implementadas e as pendências têm identificador, origem e situação. Funções implementadas incluem qualquer entrega concluída.
- O handoff reúne objetivo, estado atual, próximo passo, decisões, restrições, descobertas, pendências, lacunas e como retomar.

O programa copia a conversa integral sem usar IA. Os documentos 3 a 7 vêm do redator do fabricante da ferramenta, chamado sem ferramentas e seguindo [regras-de-escrita.md](regras-de-escrita.md) e [modelos.md](modelos.md). O programa confere a resposta, numera os itens e grava os documentos.

## Como a skill roda

A documentação roda sozinha no fim de cada resposta da IA, pelo gatilho de fim de turno do plugin. O gatilho só mede o volume novo da conversa. O redator entra quando esse volume passa do limite ou quando o usuário pede.

Quando o usuário pedir para documentar ou registrar a conversa, salvar o progresso, fazer um handoff ou deixar o necessário para continuar em uma sessão nova:

1. Rode o comando abaixo, com `<pasta desta skill>` trocado pela pasta que contém este `SKILL.md`.

   ```sh
   python3 "<pasta desta skill>/scripts/hopper_documentation.py" pedido
   ```

   Para documentar outra conversa, acrescente `--conversa <código>` com o código que o usuário indicar, como em "documente a conversa 57f1a26f". O código tem 8 ou 12 caracteres e aparece na tabela do índice da pasta. A outra conversa precisa ter rodado nesta mesma máquina e nesta mesma conta.

2. Repita ao usuário a linha que o comando imprimir, sem mudar o texto.
3. Siga a resposta normalmente, sem esperar a documentação. Ela roda no fim desta resposta, e o resultado aparece no índice da pasta.

Deixe a gravação dos documentos a cargo do programa e não edite os documentos à mão. Um pedido para explicar, revisar ou editar esta skill, ou para explicar o que é um handoff, pede só essa análise ou alteração, sem rodar o comando.
