#!/usr/bin/env python3
"""Volume esperado de um histórico pela regra do caso B6 (SPEC.md, Anexo B). Critério congelado de U2.

Uso: python3 dev/aceite/volume.py <histórico> --superficie <superfície> [--desde <posição>] [--ate <posição>]

Superfícies: claude-code, codex, grok-build-terminal (SQLite da sessão), grok-build-editor (JSONL de
`transcript_path`; com um arquivo .sqlite, a linha de S3 vale, como no Anexo B) e antigravity.

A posição é o número de bytes lidos em um histórico JSONL e o último `rowid` lido em um SQLite. Sem `--desde`, a
contagem começa no início; sem `--ate`, vai até o fim. Um JSONL só conta linhas completas, terminadas em quebra de
linha, que acabam até a posição `--ate`.

Imprime 1 objeto JSON com os caracteres, as imagens, o divisor e os tokens estimados, que são os caracteres
divididos pelo divisor de C07, arredondados para cima, mais 5.000 por imagem.

Este programa não importa o programa do plugin (G04). Ele foi escrito a partir da regra de B6, e os nomes de campo
de S2 a S6 vêm das provas 1, 3 e 4, conferidos nos históricos capturados em U1, item 7.
"""
import argparse
import json
import re
import math
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

DIVISORES = {"claude-code": 2.2, "codex": 3.5, "grok-build-terminal": 3.5, "grok-build-editor": 3.5, "antigravity": 3.5}
TOKENS_POR_IMAGEM = 5000


def compacto(valor):
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


class Contagem:
    def __init__(self):
        self.caracteres = 0
        self.imagens = 0

    def texto(self, valor):
        if isinstance(valor, str):
            self.caracteres += len(valor)

    def chamada(self, nome, entrada):
        """Nome mais a entrada em JSON compacto. Uma entrada em texto que é JSON vale pelo valor dela."""
        self.texto(nome or "")
        if isinstance(entrada, str):
            try:
                entrada = json.loads(entrada)
            except ValueError:
                self.texto(entrada)
                return
        if entrada is not None:
            self.texto(compacto(entrada))

    def desconhecido(self, valor):
        """Bloco ou item de tipo desconhecido: cada texto dentro dele conta, em qualquer chave menos `type`, e ele nunca
        conta como imagem (caso de borda de R09)."""
        if isinstance(valor, str):
            self.texto(valor)
        elif isinstance(valor, list):
            for item in valor:
                self.desconhecido(item)
        elif isinstance(valor, dict):
            for chave, item in valor.items():
                if chave != "type":
                    self.desconhecido(item)

    def resultado(self, valor):
        """Texto de um resultado de ferramenta. Imagens dentro dele contam como imagem, sem o conteúdo."""
        if isinstance(valor, str):
            self.texto(valor)
        elif isinstance(valor, list):
            for item in valor:
                self.resultado(item)
        elif isinstance(valor, dict):
            tipo = valor.get("type")
            if tipo in ("image", "input_image") or valor.get("mimeType", "").startswith("image/"):
                self.imagens += 1
            elif "text" in valor and isinstance(valor["text"], str):
                self.texto(valor["text"])
            elif "content" in valor:
                self.resultado(valor["content"])
            elif "output" in valor:
                self.resultado(valor["output"])


# --- JSONL ------------------------------------------------------------------------------------------------

def linhas_jsonl(caminho, desde, ate):
    dados = Path(caminho).read_bytes()
    fim = len(dados) if ate is None else min(ate, len(dados))
    posicao = desde or 0
    while posicao < fim:
        quebra = dados.find(b"\n", posicao)
        if quebra < 0 or quebra + 1 > fim:
            break
        linha = dados[posicao:quebra]
        posicao = quebra + 1
        if linha.strip():
            yield json.loads(linha.decode("utf-8"))


# Blocos do S1 que guardam o arquivo anexado ou o raciocínio cifrado: não contam (linha de S1 do Anexo B).
S1_SEM_CONTAGEM = ("document", "redacted_thinking")


def conteudo_s1(conteudo, c):
    """Conteúdo de uma mensagem do S1, em texto ou em lista de blocos."""
    if isinstance(conteudo, str):
        c.texto(conteudo)
        return
    for bloco in conteudo if isinstance(conteudo, list) else []:
        if not isinstance(bloco, dict):
            continue
        b = bloco.get("type")
        if b == "text":
            c.texto(bloco.get("text"))
        elif b == "thinking":
            c.texto(bloco.get("thinking"))
        elif b == "tool_use":
            c.chamada(bloco.get("name"), bloco.get("input"))
        elif b == "tool_result":
            c.resultado(bloco.get("content"))
        elif b == "image":
            c.imagens += 1
        elif b not in S1_SEM_CONTAGEM:
            c.desconhecido(bloco)


def claude_code(registros, c):
    for r in registros:
        tipo = r.get("type")
        if tipo == "attachment":
            anexo = r.get("attachment") or {}
            if isinstance(anexo, dict) and anexo.get("type") == "queued_command":
                # O `prompt` vem em texto ou em lista de blocos e conta como o conteúdo de uma mensagem.
                conteudo_s1(anexo.get("prompt"), c)
            continue
        if tipo not in ("user", "assistant"):
            continue
        mensagem = r.get("message")
        conteudo_s1(mensagem.get("content") if isinstance(mensagem, dict) else None, c)


def codex(registros, c):
    for r in registros:
        if r.get("type") != "response_item":
            continue
        p = r.get("payload") or {}
        tipo = p.get("type")
        if tipo == "message":
            for item in p.get("content") or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") in ("input_text", "output_text"):
                    c.texto(item.get("text"))
                elif item.get("type") == "input_image":
                    c.imagens += 1
                else:
                    c.desconhecido(item)
        elif tipo == "reasoning":
            for item in (p.get("summary") or []) + (p.get("content") or []):
                if isinstance(item, dict):
                    c.texto(item.get("text"))
        elif tipo == "function_call":
            c.chamada(p.get("name"), p.get("arguments"))
        elif tipo == "custom_tool_call":
            c.chamada(p.get("name"), p.get("input"))
        elif tipo in ("function_call_output", "custom_tool_call_output"):
            c.resultado(p.get("output"))


def grok_build_editor(registros, c):
    for r in registros:
        if r.get("role") not in ("user", "assistant"):
            continue
        mensagem = r.get("message")
        conteudo = mensagem.get("content") if isinstance(mensagem, dict) else None
        if isinstance(conteudo, str):
            c.texto(conteudo)
            c.imagens += imagens_de_image_files(conteudo)
            continue
        for bloco in conteudo if isinstance(conteudo, list) else []:
            if not isinstance(bloco, dict):
                continue
            if bloco.get("type") == "text":
                texto = bloco.get("text") or ""
                c.texto(texto)
                c.imagens += imagens_de_image_files(texto) if isinstance(texto, str) else 0
            elif bloco.get("type") == "tool_use":
                c.chamada(bloco.get("name"), bloco.get("input"))
            else:
                # Bloco de tipo desconhecido: os textos dele contam (caso de borda de R09).
                c.desconhecido(bloco)


def imagens_de_image_files(texto):
    """Cada arquivo listado em um bloco <image_files> é 1 imagem."""
    total, inicio = 0, 0
    while True:
        a = texto.find("<image_files>", inicio)
        if a < 0:
            return total
        b = texto.find("</image_files>", a)
        corpo = texto[a + len("<image_files>"):b if b >= 0 else len(texto)]
        # O bloco traz 1 frase antes e 1 depois da lista; só as linhas numeradas ("1. <caminho>") são arquivos.
        total += sum(1 for linha in corpo.splitlines() if re.match(r"\s*\d+\.\s+\S", linha))
        inicio = b + 1 if b >= 0 else len(texto)


def antigravity(registros, c):
    for r in registros:
        tipo = r.get("type")
        if tipo not in ("USER_INPUT", "PLANNER_RESPONSE", "GENERIC"):
            continue
        for campo in ("content", "thinking") if tipo == "PLANNER_RESPONSE" else ("content",):
            valor = r.get(campo)
            if isinstance(valor, str):
                c.texto(valor)
            elif valor is not None:
                # Campo em forma desconhecida: os textos dele contam (caso de borda de R09).
                c.desconhecido(valor)
        if tipo == "PLANNER_RESPONSE":
            chamadas = r.get("tool_calls")
            for chamada in chamadas if isinstance(chamadas, list) else []:
                if isinstance(chamada, dict):
                    c.chamada(chamada.get("name"), chamada.get("args"))
        midia = r.get("media")
        c.imagens += len(midia) if isinstance(midia, list) else 0


# --- SQLite do Grok Build ----------------------------------------------------------------------------------

def mensagens_sqlite(caminho, desde, ate):
    # A URI leva o caminho absoluto codificado, para `#`, `?` e `%` no nome não cortarem o caminho.
    con = sqlite3.connect("file:" + quote(str(Path(caminho).resolve())) + "?mode=ro", uri=True)
    try:
        sql = "SELECT rowid, value FROM cursorDiskKV WHERE rowid > ?"
        args = [desde or 0]
        if ate is not None:
            sql += " AND rowid <= ?"
            args.append(ate)
        for rowid, valor in con.execute(sql + " ORDER BY rowid", args):
            if isinstance(valor, bytes):
                try:
                    valor = valor.decode("utf-8")
                except UnicodeDecodeError:
                    continue
            if not isinstance(valor, str) or not valor.startswith("{"):
                continue
            try:
                mensagem = json.loads(valor)
            except ValueError:
                continue
            if isinstance(mensagem, dict) and mensagem.get("role") in ("user", "assistant", "tool"):
                yield mensagem
    finally:
        con.close()


def grok_build_terminal(mensagens, c):
    for m in mensagens:
        conteudo = m.get("content")
        if isinstance(conteudo, str):
            c.texto(conteudo)
            continue
        for bloco in conteudo or []:
            if not isinstance(bloco, dict):
                continue
            b = bloco.get("type")
            if b == "text":
                c.texto(bloco.get("text"))
            elif b == "reasoning":
                c.texto(bloco.get("text"))
            elif b == "tool-call":
                c.chamada(bloco.get("toolName"), bloco.get("args", bloco.get("input")))
            elif b == "tool-result":
                c.resultado(bloco.get("result", bloco.get("output")))
                # A imagem lida por uma ferramenta só aparece em `experimental_content`, cujo texto repete `result`.
                for item in bloco.get("experimental_content") or []:
                    if isinstance(item, dict) and item.get("type") == "image":
                        c.imagens += 1
            elif b == "image":
                c.imagens += 1
            else:
                # Bloco de tipo desconhecido: os textos dele contam (caso de borda de R09).
                c.desconhecido(bloco)


# --- execução ----------------------------------------------------------------------------------------------

def contar(caminho, superficie, desde=None, ate=None):
    c = Contagem()
    sqlite = Path(caminho).suffix == ".sqlite"
    if superficie == "grok-build-terminal" or (superficie == "grok-build-editor" and sqlite):
        grok_build_terminal(mensagens_sqlite(caminho, desde, ate), c)
    else:
        leitor = {"claude-code": claude_code, "codex": codex, "grok-build-editor": grok_build_editor,
                  "antigravity": antigravity}[superficie]
        leitor(linhas_jsonl(caminho, desde, ate), c)
    divisor = DIVISORES[superficie]
    tokens = math.ceil(c.caracteres / divisor) + TOKENS_POR_IMAGEM * c.imagens
    return {"superficie": superficie, "caracteres": c.caracteres, "imagens": c.imagens, "divisor": divisor,
            "tokens_estimados": tokens}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("historico")
    ap.add_argument("--superficie", required=True, choices=sorted(DIVISORES))
    ap.add_argument("--desde", type=int)
    ap.add_argument("--ate", type=int)
    args = ap.parse_args()
    print(json.dumps(contar(args.historico, args.superficie, args.desde, args.ate), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
