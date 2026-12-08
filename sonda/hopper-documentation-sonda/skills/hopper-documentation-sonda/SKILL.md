---
name: hopper-documentation-sonda
description: Sonda temporária de teste da hopper-documentation 3.0.0. Use só em pastas dentro de hopper-aceite-3.0.0, quando o usuário pedir para documentar ou registrar a conversa. Não use em nenhuma outra pasta.
---

# Sonda da hopper-documentation 3.0.0

Esta skill existe só para a prova do ambiente (U1) e sai no fim dela.

## O que a skill produz

Uma linha de confirmação. A sonda não grava documentos.

## Como a skill roda

1. Confira que a pasta atual fica dentro de `hopper-aceite-3.0.0`. Fora dela, não faça nada.
2. Rode `python3 "<pasta desta skill>/scripts/hopper_documentation.py" pedido`. Com o código de outra conversa, acrescente `--conversa <código>`.
3. Repita a linha impressa e não espere nada.
