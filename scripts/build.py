#!/usr/bin/env python3
"""Confere os 2 pacotes do hopper-documentation (SPEC.md, Anexo C, R48 e R50).

Confere que os 2 pacotes têm os arquivos do inventário, inclusive os 3 que só o pacote em português tem, que os
arquivos de `scripts/` são iguais nos 2 pacotes exceto a linha `LANGUAGE`, que os 4 manifestos de cada pacote têm o
nome `hopper-documentation` e a versão `3.0.0` e que os arquivos JSON do repositório são válidos. Sai com código 0 quando tudo confere e com código 1 quando algo falha, com a
lista do que falhou. Só biblioteca padrão, Python 3.9 ou mais novo.
"""
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NOME = "hopper-documentation"
VERSAO = "3.0.0"
PACOTES = (("hopper-documentation-pt-br", "regras-de-escrita.md", "modelos.md"),
           ("hopper-documentation-en", "writing-rules.md", "templates.md"))
INVENTARIO_DO_PACOTE = (
    ".agents/plugins/marketplace.json",
    ".antigravity-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "hooks.json",
    "hooks/claude-code.json",
    "hooks/codex.json",
    "hooks/grok-build-editor.json",
    "LICENSE",
    "README.md",
    "index.md",
    "skills/hopper-documentation/LICENSE",
    "skills/hopper-documentation/SKILL.md",
    "skills/hopper-documentation/agents/openai.yaml",
    "skills/hopper-documentation/<regras>",
    "skills/hopper-documentation/<modelos>",
    "skills/hopper-documentation/scripts/hopper_documentation.py",
    "skills/hopper-documentation/scripts/claude_code.py",
    "skills/hopper-documentation/scripts/codex.py",
    "skills/hopper-documentation/scripts/grok_build.py",
    "skills/hopper-documentation/scripts/antigravity.py",
)
# O Anexo C põe estes 3 arquivos só no pacote em português; os do pacote em inglês são os da raiz.
SO_DO_PT_BR = ("CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "SECURITY.md")
MANIFESTOS = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", ".cursor-plugin/plugin.json",
              ".antigravity-plugin/plugin.json")
SCRIPTS = "skills/hopper-documentation/scripts"
LINHA_DO_IDIOMA = re.compile(r'^LANGUAGE = "[a-z-]+"$')
FORA_DA_BUSCA = {".git", "__pycache__"}


def arquivos_faltando():
    falhas = []
    for pacote, regras, modelos in PACOTES:
        for caminho in INVENTARIO_DO_PACOTE:
            caminho = caminho.replace("<regras>", regras).replace("<modelos>", modelos)
            if not (RAIZ / pacote / caminho).is_file():
                falhas.append(f"{pacote}/{caminho}: arquivo ausente")
    for caminho in SO_DO_PT_BR:
        if not (RAIZ / PACOTES[0][0] / caminho).is_file():
            falhas.append(f"{PACOTES[0][0]}/{caminho}: arquivo ausente")
    return falhas


def scripts_diferentes():
    """R48: os arquivos de `scripts/` são os mesmos nos 2 pacotes, exceto a linha `LANGUAGE` do programa."""
    falhas = []
    pastas = [RAIZ / pacote / SCRIPTS for pacote, _, _ in PACOTES]
    nomes = [sorted(str(p.relative_to(pasta)) for p in pasta.rglob("*")
                    if p.is_file() and "__pycache__" not in p.relative_to(pasta).parts) if pasta.is_dir() else []
             for pasta in pastas]
    if nomes[0] != nomes[1]:
        falhas.append(f"{SCRIPTS}: arquivos diferentes nos 2 pacotes ({nomes[0]} e {nomes[1]})")
    for nome in sorted(set(nomes[0]) & set(nomes[1])):
        linhas = [(pasta / nome).read_text(encoding="utf-8").split("\n") for pasta in pastas]
        if len(linhas[0]) != len(linhas[1]):
            falhas.append(f"{SCRIPTS}/{nome}: número de linhas diferente nos 2 pacotes")
            continue
        for numero, (a, b) in enumerate(zip(*linhas), 1):
            if a != b and not (nome == "hopper_documentation.py" and LINHA_DO_IDIOMA.match(a)
                               and LINHA_DO_IDIOMA.match(b)):
                falhas.append(f"{SCRIPTS}/{nome}:{numero}: linha diferente nos 2 pacotes")
    return falhas


def manifestos_errados():
    """R50: os 4 manifestos de cada pacote têm o nome e a versão da entrega."""
    falhas = []
    for pacote, _, _ in PACOTES:
        for manifesto in MANIFESTOS:
            caminho = RAIZ / pacote / manifesto
            try:
                valor = json.loads(caminho.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(valor, dict):
                falhas.append(f"{pacote}/{manifesto}: o manifesto não é um objeto JSON")
                continue
            if valor.get("name") != NOME:
                falhas.append(f"{pacote}/{manifesto}: nome diferente de {NOME}")
            if valor.get("version") != VERSAO:
                falhas.append(f"{pacote}/{manifesto}: versão diferente de {VERSAO}")
    return falhas


def json_invalidos():
    falhas = []
    for pasta, subpastas, arquivos in os.walk(str(RAIZ)):
        subpastas[:] = sorted(s for s in subpastas if s not in FORA_DA_BUSCA)
        for nome in sorted(arquivos):
            if not nome.endswith(".json"):
                continue
            caminho = Path(pasta) / nome
            try:
                json.loads(caminho.read_text(encoding="utf-8"))
            except (OSError, ValueError) as erro:
                falhas.append(f"{caminho.relative_to(RAIZ)}: JSON inválido ({erro})")
    return falhas


def main():
    falhas = arquivos_faltando() + scripts_diferentes() + manifestos_errados() + json_invalidos()
    if falhas:
        print("Falhas na conferência dos pacotes:")
        for falha in falhas:
            print(f"- {falha}")
        return 1
    print("Pacotes conferidos: inventário, scripts iguais exceto LANGUAGE, 4 manifestos com "
          f"{NOME} {VERSAO} e arquivos JSON válidos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
