#!/usr/bin/env python3
"""Programa nulo de U2 (SPEC.md, C31). Implementa só a interface fixa para os testes, sem comportamento.

Os testes de aceite reprovam na asserção de cada requisito, e não por arquivo ou comando ausente (G04).
U3 troca este arquivo pelo programa da 3.0.0.
"""
import sys

sys.dont_write_bytecode = True

import argparse

LANGUAGE = "pt-br"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hopper_documentation.py")
    sub = ap.add_subparsers(dest="comando", required=True)
    sub.add_parser("gatilho")
    verificar = sub.add_parser("verificar")
    verificar.add_argument("--entrada", required=True)
    pedido = sub.add_parser("pedido")
    pedido.add_argument("--conversa")
    config = sub.add_parser("config")
    config.add_argument("--pasta")
    ap.parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
