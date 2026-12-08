#!/usr/bin/env python3
"""Sonda da unidade U1 da hopper-documentation 3.0.0 (SPEC.md, Anexo G).

Temporária. O executor apaga esta pasta no fim de U1.

Comandos:
  gatilho              lê a entrada do gatilho pela entrada padrão e grava a prova
  vivo <id>            processo separado: espera 30 s e grava a hora
  pedido [--conversa]  imprime a linha fixa do Anexo E

Só age quando a entrada cita a pasta de aceite (hopper-aceite-3.0.0), para
não gravar nada nas conversas reais de quem usa a máquina.
"""
import time

INICIO = time.monotonic()

import sys

sys.dont_write_bytecode = True

import json
import os
import subprocess
from datetime import datetime, timezone

MARCA_DA_PASTA = "hopper-aceite-3.0.0"
LINHA_PEDIDO = "Pedido registrado. A documentação desta conversa roda no fim desta resposta."
LINHA_PEDIDO_CONVERSA = "Pedido registrado para a conversa {codigo}. A documentação roda no fim desta resposta."
VARIAVEIS_DE_PASTA = ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT", "CURSOR_PLUGIN_ROOT", "CLAUDE_PLUGIN_DATA", "PLUGIN_DATA")


def agora():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")


def pasta_de_dados():
    base = os.environ.get("HOPPER_DOCUMENTATION_DADOS")
    if not base:
        estado = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
        base = os.path.join(estado, "hopper-documentation")
    pasta = os.path.join(base, "sonda")
    os.makedirs(pasta, mode=0o700, exist_ok=True)
    return pasta


def acrescentar(caminho, registro):
    with open(caminho, "a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


def gatilho():
    bruto = sys.stdin.buffer.read()
    texto = bruto.decode("utf-8", "replace")
    if MARCA_DA_PASTA not in texto and MARCA_DA_PASTA not in os.getcwd():
        return 0
    dados = pasta_de_dados()
    ident = "%s-%d" % (datetime.now().strftime("%Y%m%d-%H%M%S-%f"), os.getpid())
    entradas = os.path.join(dados, "entradas")
    os.makedirs(entradas, mode=0o700, exist_ok=True)
    arquivo_entrada = os.path.join(entradas, ident + ".json")
    with open(arquivo_entrada, "wb") as arquivo:
        arquivo.write(bruto)
    try:
        campos = sorted(json.loads(texto).keys())
    except (ValueError, AttributeError):
        campos = None
    subprocess.Popen(
        [sys.executable, os.path.abspath(__file__), "vivo", ident],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=dados,
        start_new_session=True,
    )
    acrescentar(os.path.join(dados, "gatilhos.jsonl"), {
        "data": agora(),
        "id": ident,
        "argv": sys.argv,
        "programa": os.path.abspath(__file__),
        "python": sys.executable,
        "pasta_de_trabalho": os.getcwd(),
        "PATH": os.environ.get("PATH", ""),
        "variaveis": sorted(os.environ.keys()),
        "variaveis_de_pasta": {nome: os.environ.get(nome) for nome in VARIAVEIS_DE_PASTA},
        "HOPPER_DOCUMENTATION_RUN": os.environ.get("HOPPER_DOCUMENTATION_RUN"),
        "campos_da_entrada": campos,
        "entrada": arquivo_entrada,
        "duracao_ms": round((time.monotonic() - INICIO) * 1000, 1),
    })
    return 0


def vivo(ident):
    inicio = agora()
    time.sleep(30)
    acrescentar(os.path.join(pasta_de_dados(), "vivo.jsonl"), {"id": ident, "inicio": inicio, "fim": agora()})
    return 0


def pedido(argumentos):
    if "--conversa" in argumentos:
        posicao = argumentos.index("--conversa")
        codigo = argumentos[posicao + 1] if posicao + 1 < len(argumentos) else ""
        print(LINHA_PEDIDO_CONVERSA.format(codigo=codigo))
    else:
        print(LINHA_PEDIDO)
    return 0


def main(argumentos):
    comando = argumentos[0] if argumentos else ""
    try:
        if comando == "gatilho":
            return gatilho()
        if comando == "vivo" and len(argumentos) > 1:
            return vivo(argumentos[1])
        if comando == "pedido":
            return pedido(argumentos[1:])
    except Exception:  # a sonda nunca bloqueia a ferramenta
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
