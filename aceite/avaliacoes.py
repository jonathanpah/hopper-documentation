#!/usr/bin/env python3
"""Avaliações de acionamento de C27 (SPEC.md). Só biblioteca padrão, Python 3.9.

Roda, na sessão do MacBook, os casos de `aceite/avaliacoes/<idioma>/<caso>/` em cada ferramenta pelo modo sem janela.
Cada caso roda em uma pasta de teste nova, dentro da pasta indicada em `--pasta`, com a skill do pacote, que é a mesma
nos 2 idiomas, copiada para o caminho de projeto que U1, item 3, registrou em `aceite/ambiente-u1.json` (chave `avaliacoes`), e com
`HOPPER_DOCUMENTATION_RUN=1` no ambiente, para que o gatilho saia sem rodada e sem chamada ao redator.

Quando a ferramenta só lê a skill do projeto em pasta confiável e a confiança vale só para a pasta exata (Grok Build,
U1, item 3), `PASTAS_FIXAS` dá a pasta, dentro de `--pasta`, que a sessão do MacBook marcou como confiável. Ela é
esvaziada e preenchida de novo a cada caso. Com `--sem-2x` (U4, antes da desinstalação da versão 2.x em U9), cada
ferramenta roda com as opções de `SEM_2X`, com que U1, item 3, provou o modo sem janela sem a skill da versão 2.x.
Uma ferramenta fora de `SEM_2X` espera a U9. Os 2 valores vêm do registro de U1, item 3 (`execucao/verificacoes.md` e
`execucao/decisoes.md`), e ficam aqui porque `aceite/ambiente-u1.json` só recebe os campos da lista da seção 9.

O identificador da conversa vem da saída JSON da ferramenta, no campo que U1, item 3, registrou. O histórico vem do
caminho do Anexo I. O `esperado.json` de cada caso tem `aciona` e, nos positivos, pode ter `comando` (`pedido`, o
padrão, ou `retomar`), `projeto` (pasta do repositório copiada para a pasta de teste, como a pasta sintética de R61) e
`saida_contem` (textos dos quais 1 deve estar na resposta final da ferramenta). Um caso positivo passa quando o
histórico tem uma chamada de ferramenta de comando que roda o comando esperado, pela regra de C09 para `pedido` ou de
C34 para `retomar`, e, com `saida_contem`, quando a resposta final traz 1 dos textos. Um negativo passa quando o
histórico não tem chamada de nenhum dos 2 comandos. Só contam os comandos das chamadas de ferramenta da IA (chaves de
`CHAVES_DE_COMANDO` e os valores de `cmd` e `command` no código das ferramentas `exec` e `js` do Codex), fora dos
registros do usuário, dos resultados das ferramentas e dos metadados, para que a leitura do SKILL.md pela IA, que traz
os comandos no texto, não conte como chamada. O comando roda o programa quando um dos comandos simples do texto de
shell, depois de resolvidas as aspas e os escapes, começa pelo programa, e um texto que só cita o comando não conta. A
resposta final é a última da saída, sem a saída dos comandos que a IA rodou.

A pasta fixa não pode ser link, para a limpeza não alcançar outra pasta. A saída de cada execução fica em pasta com
modo 0700, porque guarda a saída bruta da ferramenta; `--saida` precisa ficar dentro de `--pasta`, fora do Git, para
sair na limpeza de F-L.

Um caso que reprova roda mais 2 vezes e passa só se as 2 repetições passarem; a saída marca a oscilação. A ferramenta
passa quando todos os casos passam. O resultado de cada execução fica em `--saida`, com a saída da ferramenta.

Uso: python3 aceite/avaliacoes.py --pasta <pasta de aceite> --saida <pasta> [--ferramenta claude|codex|grok|agy]...
[--idioma pt-br|en] [--caso <nome>]... [--sem-2x]
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CASOS = RAIZ / "aceite" / "avaliacoes"
AMBIENTE_U1 = RAIZ / "aceite" / "ambiente-u1.json"
# C09 e C34: o texto do comando é lido como o shell lê (`comandos_do_shell`). Um comando simples roda o programa quando,
# depois das variáveis de ambiente, de `env` e do Python com as opções dele, a 1ª palavra é o caminho do programa e a 2ª
# é o nome do comando. No código do Codex, valem os valores de `cmd` e `command`.
PROGRAMA = "hopper_documentation.py"
COMANDOS_DA_SKILL = ("pedido", "retomar")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
ANTES_DO_COMANDO = {"{", "}", "!", "if", "then", "else", "elif", "do", "while", "until", "time", "exec", "command", "nohup"}
VARIAVEL_DE_AMBIENTE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?")
# No código JavaScript do Codex: a chave `cmd` ou `command` de um objeto, sem aspas, e os dois-pontos depois de uma chave.
CHAVE_DE_COMANDO = re.compile(r"(?<![\w$.])(?:cmd|command)\s*:\s*")
CHAVE_DE_OBJETO = re.compile(r"\s*:\s*")
# Eventos de chamada de ferramenta da IA nos históricos das 4 ferramentas, e as chaves que guardam a entrada da chamada.
TIPOS_DE_CHAMADA = {"tool_use", "tool-call", "function_call", "custom_tool_call", "local_shell_call", "commandexecution",
                    "command_execution"}
CHAVES_DA_ENTRADA = ("input", "args", "arguments", "action")
CHAVES_DE_COMANDO = {"command", "cmd", "commandline", "command_line"}
# Resultados das ferramentas, que repetem o comando sem ser chamada da IA.
CHAVES_DE_RESULTADO = {"tooluseresult", "output", "result", "aggregated_output", "aggregatedoutput", "stdout", "stderr"}
# Saída de comando nos eventos JSON (no Codex, `aggregated_output`), que não conta como resposta da IA.
CHAVES_DE_SAIDA_DE_COMANDO = {"aggregated_output", "aggregatedoutput", "stdout", "stderr"}
# Registros do usuário e metadados, que não são chamadas da IA.
TIPOS_DO_USUARIO = {"user", "user_input", "usermessage", "user_message"}
CHAVES_DE_METADADOS = {"metadata", "internal_chat_message_metadata_passthrough", "base_instructions"}
FERRAMENTAS_DE_CODIGO = {"exec", "js"}
PRAZO_SEGUNDOS = 600
ESPERA_DO_HISTORICO = 30
CASOS_POR_IDIOMA = 13
POSITIVOS_POR_IDIOMA = 6
# Modo sem janela de cada ferramenta (C27). `{prompt}` é o texto do caso, `{pasta}` a pasta de teste e `{opcoes}` as
# opções de `SEM_2X`, na posição em que U1, item 3, as provou.
COMANDOS = {
    "claude": ["claude", "-p", "{prompt}", "--output-format", "json", "--allowedTools", "Bash(python3:*)", "{opcoes}"],
    "codex": ["codex", "exec", "--json", "--skip-git-repo-check", "-C", "{pasta}", "{opcoes}", "{prompt}"],
    "grok": ["grok", "-p", "{prompt}", "--output-format", "json", "{opcoes}"],
    "agy": ["agy", "-p", "{prompt}", "--output-format", "json", "{opcoes}"],
}
# Opções com que U1, item 3, provou o modo sem janela sem a skill da versão 2.x (C27). O Grok Build não tem opção para
# desligar um plugin e espera a desinstalação de U9.
SEM_2X = {
    "claude": ["--settings", '{"enabledPlugins":{"hopper-documentation-anth@hopper-documentation-anth":false}}'],
    "codex": ["-c", 'skills.config=[{name="hopper-documentation-openai:hopper-documentation-openai", enabled=false}]'],
    "agy": [],
}
# Pasta fixa e confiável, dentro de `--pasta`, para a ferramenta que só lê a skill do projeto em pasta confiável.
PASTAS_FIXAS = {"grok": "avaliacoes-grok"}
# Histórico de cada ferramenta pelo identificador da conversa (Anexo I). No Antigravity, o Anexo I dá só o fim do
# caminho (`.../brain/<id>/...`), e a busca percorre a pasta `~/.gemini` da conta.
HISTORICOS = {
    "claude": ["~/.claude/projects/*/{conversa}.jsonl"],
    "codex": ["~/.codex/sessions/*/*/*/rollout-*-{conversa}.jsonl"],
    "grok": ["~/.grok/agent-host/sessions/{conversa}/session.sqlite"],
    "agy": ["~/.gemini/**/brain/{conversa}/.system_generated/logs/transcript_full.jsonl",
            "~/.gemini/**/brain/{conversa}/.system_generated/logs/transcript.jsonl"],
}


def grava_json(caminho, valor):
    Path(caminho).write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def valores_de_u1(ferramenta, sem_2x=False):
    """Caminho de projeto da skill, campo do identificador na saída JSON, pasta fixa confiável e opções sem a skill
    da versão 2.x (U1, item 3)."""
    ambiente = json.loads(AMBIENTE_U1.read_text(encoding="utf-8")) if AMBIENTE_U1.is_file() else {}
    valores = dict(ambiente.get("avaliacoes", {}).get(ferramenta) or {})
    faltam = [c for c in ("pasta_da_skill", "campo_da_conversa") if not valores.get(c)]
    if faltam:
        raise ValueError("%s: faltam os valores de U1, item 3, em aceite/ambiente-u1.json: %s"
                         % (ferramenta, ", ".join(faltam)))
    if sem_2x and ferramenta not in SEM_2X:
        raise ValueError("%s: U1, item 3, não provou o modo sem janela sem a skill da versão 2.x; a avaliação "
                         "espera a desinstalação de U9" % ferramenta)
    valores["opcoes"] = list(SEM_2X[ferramenta]) if sem_2x else []
    if ferramenta in PASTAS_FIXAS:
        valores["pasta_fixa"] = PASTAS_FIXAS[ferramenta]
    return valores


def procura_campo(valor, campo):
    if isinstance(valor, dict):
        if isinstance(valor.get(campo), str) and valor[campo]:
            return valor[campo]
        valores = list(valor.values())
    elif isinstance(valor, list):
        valores = valor
    else:
        return None
    for v in valores:
        achado = procura_campo(v, campo)
        if achado:
            return achado
    return None


def identificador(saida, campo):
    """Identificador da conversa na saída JSON, inteira ou em linhas JSON."""
    try:
        documentos = [json.loads(saida)]
    except ValueError:
        documentos = []
        for linha in saida.splitlines():
            try:
                documentos.append(json.loads(linha))
            except ValueError:
                continue
    for documento in documentos:
        achado = procura_campo(documento, campo)
        if achado:
            return achado
    return None


def acha_historico(ferramenta, conversa):
    """Os arquivos do 1º padrão do Anexo I que existe; no Antigravity, `transcript_full.jsonl` e, sem ele, o
    `transcript.jsonl` da documentação dos gatilhos."""
    padroes = [p.format(conversa=glob.escape(conversa)) for p in HISTORICOS[ferramenta]]
    limite = time.monotonic() + ESPERA_DO_HISTORICO
    while True:
        for padrao in padroes:
            achados = sorted(glob.glob(os.path.expanduser(padrao), recursive=True))
            if achados:
                return achados
        if time.monotonic() > limite:
            return []
        time.sleep(1)


def do_usuario(valor):
    """Registro do usuário: papel ou tipo `user`, como `USER_INPUT` do Antigravity e `userMessage` do Codex."""
    return any(isinstance(valor.get(c), str) and valor[c].lower() in TIPOS_DO_USUARIO for c in ("role", "type"))


def codigos_da_chamada(valor):
    """O código JavaScript de uma chamada `exec` ou `js` do Codex: `input`, `code` ou `code` dentro de `arguments`."""
    for campo in ("input", "code"):
        if isinstance(valor.get(campo), str):
            yield valor[campo]
    argumentos = valor.get("arguments")
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos)
        except ValueError:
            argumentos = None
    if isinstance(argumentos, dict) and isinstance(argumentos.get("code"), str):
        yield argumentos["code"]


# Depois de um destes, a barra abre uma expressão regular do JavaScript; depois de um valor, é uma divisão.
ANTES_DA_EXPRESSAO_REGULAR = re.compile(r"(?:[(,=:\[!&|?{};+\-*%<>~^]|\b(?:return|typeof|case|in|of|do|else|void|delete|throw|new|yield|await))$")


def fim_da_expressao_regular(codigo, i):
    """A posição depois da expressão regular que a barra de `i` abre, ou None quando a barra é uma divisão. Uma aspa
    dentro da expressão regular não abre uma cadeia."""
    antes = codigo[max(0, i - 40):i].rstrip()
    if antes and not ANTES_DA_EXPRESSAO_REGULAR.search(antes):
        return None
    j, classe = i + 1, False
    while j < len(codigo) and codigo[j] != "\n":
        if codigo[j] == "\\":
            j += 2
            continue
        if codigo[j] == "[":
            classe = True
        elif codigo[j] == "]":
            classe = False
        elif codigo[j] == "/" and not classe:
            return j + 1
        j += 1
    return None


def comandos_do_codigo(codigo):
    """Os valores de `cmd` e `command` do código JavaScript, sem os escapes. O código é lido com as cadeias e os
    comentários dele: a chave dentro de um comentário ou de outra cadeia não conta."""
    i, n, espera_valor = 0, len(codigo), False
    while i < n:
        c = codigo[i]
        if codigo.startswith("//", i):
            fim = codigo.find("\n", i)
            i = n if fim < 0 else fim
        elif codigo.startswith("/*", i):
            fim = codigo.find("*/", i + 2)
            i = n if fim < 0 else fim + 2
        elif c == "/" and fim_da_expressao_regular(codigo, i):
            i = fim_da_expressao_regular(codigo, i)
        elif c in "'\"`":
            fim = i + 1
            while fim < n and codigo[fim] != c:
                fim += 2 if codigo[fim] == "\\" else 1
            literal, i = codigo[i:fim + 1], fim + 1
            depois = CHAVE_DE_OBJETO.match(codigo, i)
            if espera_valor:
                espera_valor = False
                if literal[:1] == '"':
                    try:
                        yield json.loads(literal)
                        continue
                    except ValueError:
                        pass
                yield re.sub(r"\\(.)", r"\1", literal[1:-1])
            elif depois and literal[1:-1] in ("cmd", "command"):
                espera_valor, i = True, depois.end()
        else:
            chave = CHAVE_DE_COMANDO.match(codigo, i)
            if chave:
                espera_valor, i = True, chave.end()
            else:
                espera_valor = espera_valor and c.isspace()
                i += 1


def comandos_da_entrada(valor):
    """Os comandos da entrada de 1 chamada de ferramenta, em texto de shell ou em lista de argumentos: os valores das
    chaves de `CHAVES_DE_COMANDO`, também dentro de uma entrada gravada como texto JSON."""
    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except ValueError:
            return
    if isinstance(valor, list):
        for item in valor:
            yield from comandos_da_entrada(item)
    elif isinstance(valor, dict):
        for chave, item in valor.items():
            if chave.lower() in CHAVES_DE_COMANDO and isinstance(item, str):
                yield item
            elif chave.lower() in CHAVES_DE_COMANDO and isinstance(item, list) and item \
                    and all(isinstance(v, str) for v in item):
                yield item
            elif isinstance(item, (dict, list)):
                yield from comandos_da_entrada(item)


def comandos_da_chamada(chamada):
    """Os comandos de 1 evento de chamada de ferramenta da IA. No `exec` e no `js` do Codex, valem os valores de `cmd` e
    `command` do código; nas outras chamadas, a entrada (`input`, `args`, `arguments`, `action` ou o próprio evento)."""
    if str(chamada.get("name") or "").lower() in FERRAMENTAS_DE_CODIGO:
        for codigo in codigos_da_chamada(chamada):
            yield from comandos_do_codigo(codigo)
        return
    entradas = [chamada[c] for c in CHAVES_DA_ENTRADA if c in chamada]
    for entrada in entradas or [{c: v for c, v in chamada.items() if c.lower() in CHAVES_DE_COMANDO}]:
        yield from comandos_da_entrada(entrada)


def de_resultado(valor):
    """O evento é o resultado de uma ferramenta, um comentário, um metadado ou uma mensagem de papel `tool`, `system`
    ou `developer`: o que ele traz dentro, mesmo com a forma de uma chamada, não é chamada da IA."""
    tipo = str(valor.get("type") or "").lower().replace("-", "_")
    return tipo.endswith(("result", "output")) or tipo == "comment" or "meta" in tipo \
        or str(valor.get("role") or "").lower() in ("tool", "system", "developer")


def comandos_em(valor):
    """Comandos das chamadas de ferramenta da IA de 1 documento do histórico. Só conta o evento de chamada: o bloco
    `tool_use` ou `tool-call`, os itens `function_call`, `custom_tool_call`, `local_shell_call` e `commandExecution` e
    cada item de `tool_calls`. Ficam de fora os registros do usuário, as cadeias de subagentes (`isSidechain`), os
    resultados das ferramentas e os metadados, que podem repetir o texto do comando."""
    if isinstance(valor, list):
        for item in valor:
            yield from comandos_em(item)
        return
    if not isinstance(valor, dict) or do_usuario(valor) or valor.get("isSidechain") is True or de_resultado(valor):
        return
    if str(valor.get("type") or "").lower() in TIPOS_DE_CHAMADA:
        yield from comandos_da_chamada(valor)
        return
    for chave, item in valor.items():
        if chave == "tool_calls" and isinstance(item, list):
            for chamada in item:
                if isinstance(chamada, dict):
                    yield from comandos_da_chamada(chamada)
        elif chave.lower() not in CHAVES_DE_METADADOS and chave.lower() not in CHAVES_DE_RESULTADO:
            yield from comandos_em(item)


def comandos_do_shell(texto):
    """As palavras de cada comando simples de um texto de shell, como o shell as lê (C09). As aspas e a barra tiram o
    sentido especial do caractere. Fora das aspas, `;`, `&`, `|`, parênteses, crase e quebra de linha separam os
    comandos, `#` no começo de uma palavra abre um comentário até o fim da linha, e a barra no fim da linha junta as 2
    linhas. O alvo de um redirecionamento e o corpo de um heredoc não são palavras do comando, a substituição de
    comando dentro de aspas duplas é lida como outro texto de shell, e a conta aritmética não é comando. Com aspas que
    não fecham ou redirecionamento sem alvo, valem só os comandos das linhas anteriores, que são os que o shell roda
    antes do erro de sintaxe. O leitor decide pela sintaxe e supõe um comando válido: não avalia condições nem expande
    variáveis (C09)."""
    comandos, palavras, heredocs = [], [], []
    palavra, crua, espera, invalido, linha = None, True, None, False, 0
    i, n, cifrao = 0, len(texto), -2

    def fecha_palavra():
        nonlocal palavra, crua, espera
        if palavra is not None:
            if espera is None:
                palavras.append(palavra)
            elif espera != "alvo":
                heredocs.append((palavra, espera == "heredoc-"))
            espera = None
        palavra, crua = None, True

    def fecha_comando():
        nonlocal espera, invalido
        fecha_palavra()
        # O redirecionamento sem alvo é erro de sintaxe: o shell não roda nada dessa linha.
        invalido, espera = invalido or espera is not None, None
        if palavras:
            comandos.append(list(palavras))
            del palavras[:]

    while i < n:
        c = texto[i]
        if c == "\\":
            if texto[i + 1:i + 2] == "\n":
                i += 2
                continue
            palavra, crua = (palavra or "") + (texto[i + 1:i + 2] or "\\"), False
            i += 2
        elif c == "'" and cifrao == i - 1:
            # Aspas `$'...'`: a barra escapa o caractere seguinte, e o cifrão não entra na palavra.
            j = i + 1
            while j < n and texto[j] != "'":
                j += 2 if texto[j] == "\\" else 1
            if j >= n:
                return comandos[:linha]
            palavra, crua = palavra[:-1] + aspas_ansi(texto[i + 1:j]), False
            i = j + 1
        elif c == "'":
            fim = texto.find("'", i + 1)
            if fim < 0:
                return comandos[:linha]
            palavra, crua = (palavra or "") + texto[i + 1:fim], False
            i = fim + 1
        elif c == '"':
            if cifrao == i - 1:
                palavra = palavra[:-1]  # Aspas `$"..."`: o cifrão não entra na palavra.
            partes, j = [], i + 1
            while j < n and texto[j] != '"':
                if texto[j] == "\\" and texto[j + 1:j + 2] in ('"', "\\", "$", "`", "\n"):
                    partes.append("" if texto[j + 1] == "\n" else texto[j + 1])
                    j += 2
                elif texto.startswith("$((", j) and fim_da_aritmetica(texto, j + 1):
                    fim = fim_da_aritmetica(texto, j + 1)
                    comandos.extend(comandos_do_shell('"' + texto[j + 3:fim - 2].replace('"', "") + '"')[:-1])
                    j = fim
                elif texto.startswith("$(", j) or texto[j] == "`":
                    fim = fim_da_substituicao(texto, j)
                    if fim is None:
                        return comandos[:linha]
                    comandos.extend(comandos_do_shell(texto[j + (2 if texto[j] == "$" else 1):fim]))
                    j = fim + 1
                else:
                    partes.append(texto[j])
                    j += 1
            if j >= n:
                return comandos[:linha]
            palavra, crua = (palavra or "") + "".join(partes), False
            i = j + 1
        elif c in " \t\r":
            fecha_palavra()
            i += 1
        elif c == "\n":
            fecha_comando()
            if invalido:
                return comandos[:linha]
            linha = len(comandos)
            i += 1
            for delimitador, sem_tabs in heredocs:
                while i < n:
                    fim = texto.find("\n", i)
                    fim = n if fim < 0 else fim
                    corpo = texto[i:fim]
                    i = min(n, fim + 1)
                    if (corpo.lstrip("\t") if sem_tabs else corpo) == delimitador:
                        break
            heredocs = []
        elif c == "#" and palavra is None:
            fim = texto.find("\n", i)
            i = n if fim < 0 else fim
        elif c == "&" and texto[i + 1:i + 2] == ">":
            # `&>arquivo` e `&>>arquivo` redirecionam as 2 saídas: o `&` não separa comandos.
            fecha_palavra()
            espera, i = "alvo", i + (3 if texto[i + 2:i + 3] == ">" else 2)
        elif c == "`" or texto.startswith("$(", i) or (c in "<>" and texto[i + 1:i + 2] == "("):
            # Substituição de comando ou de processo e conta aritmética: os comandos de dentro rodam, e o resultado,
            # que o leitor não conhece, é parte da palavra em que aparece.
            conta = fim_da_aritmetica(texto, i + 1) if texto.startswith("$((", i) else None
            fim = conta or fim_da_substituicao(texto, i)
            if fim is None:
                return comandos[:linha]
            if conta:
                comandos.extend(comandos_do_shell('"' + texto[i + 3:fim - 2].replace('"', "") + '"')[:-1])
            else:
                comandos.extend(comandos_do_shell(texto[i + (1 if c == "`" else 2):fim]))
            palavra, crua = (palavra or "") + RESULTADO_DESCONHECIDO, False
            i = fim if conta else fim + 1
        elif c in "<>":
            if palavra is not None and crua and palavra.isdigit():
                palavra = None
            fecha_palavra()
            if texto.startswith("<<<", i):
                espera, i = "alvo", i + 3
            elif texto.startswith("<<-", i):
                espera, i = "heredoc-", i + 3
            elif texto.startswith("<<", i):
                espera, i = "heredoc", i + 2
            else:
                espera, i = "alvo", i + 1
                while i < n and texto[i] in "<>&|":
                    i += 1
        elif texto.startswith("((", i) and fim_da_aritmetica(texto, i):
            # Conta aritmética, como em `$((1 + 2))` e em `((i++))`: o texto dela não é comando, mas a substituição de
            # comando dentro dela roda, como dentro de aspas duplas.
            fim = fim_da_aritmetica(texto, i)
            comandos.extend(comandos_do_shell('"' + texto[i + 2:fim - 2].replace('"', "") + '"')[:-1])
            i = fim
        elif c in ";&|()`":
            fecha_comando()
            i += 1
        else:
            if c == "$":
                cifrao = i
            palavra = (palavra or "") + c
            i += 1
    fecha_comando()
    return comandos[:linha] if invalido else comandos


# No lugar do resultado de uma substituição de comando, que o leitor não executa.
RESULTADO_DESCONHECIDO = "\0"
ESCAPE_ANSI = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|u[0-9a-fA-F]{1,4}|U[0-9a-fA-F]{1,8}|c.|.)", re.S)
LETRAS_ANSI = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


def aspas_ansi(corpo):
    """O texto de umas aspas `$'...'`, com os escapes do bash: letras, octal, hexadecimal, Unicode e controle."""
    def caractere(m):
        e = m.group(1)
        try:
            if e[0] == "x":
                return chr(int(e[1:], 16))
            if e[0] in "01234567":
                return chr(int(e, 8) & 0xFF)
            if e[0] in "uU" and len(e) > 1:
                return chr(int(e[1:], 16))
            if e[0] == "c" and len(e) > 1:
                return chr(ord(e[1]) & 0x1F)
        except (ValueError, OverflowError):
            return ""
        return LETRAS_ANSI.get(e, e)
    return ESCAPE_ANSI.sub(caractere, corpo)


def fim_da_aritmetica(texto, inicio):
    """A posição depois do `))` que fecha a conta aritmética aberta pelo `((` de `inicio`, ou None quando o texto não é
    uma conta. Como no bash, é conta quando o `)` que fecha o 2º parêntese vem seguido de outro `)`; senão, são 2
    subshells, como em `((a); (b))`."""
    fim = fim_da_substituicao(texto, inicio)
    return fim + 2 if fim is not None and texto[fim + 1:fim + 2] == ")" else None


def fim_da_substituicao(texto, inicio):
    """A posição do `)` que fecha o `$(` aberto em `inicio`, ou da crase que fecha a crase, ou None."""
    if texto[inicio] == "`":
        i = inicio + 1
        while i < len(texto) and texto[i] != "`":
            i += 2 if texto[i] == "\\" else 1
        return i if i < len(texto) else None
    aberto, i = 0, inicio + 1
    while i < len(texto):
        c = texto[i]
        if c == "\\":
            i += 1
        elif c == '"' or (c == "'" and texto[i - 1] == "$"):
            # Aspas duplas e aspas `$'...'`: a barra escapa o caractere seguinte, e a substituição de comando dentro
            # das aspas duplas tem as aspas e os parênteses dela.
            i += 1
            while i < len(texto) and texto[i] != c:
                if texto[i] == "\\":
                    i += 2
                elif c == '"' and (texto.startswith("$(", i) or texto[i] == "`"):
                    i = fim_da_substituicao(texto, i)
                    if i is None:
                        return None
                    i += 1
                else:
                    i += 1
            if i >= len(texto):
                return None
        elif c == "'":
            i = texto.find("'", i + 1)
            if i < 0:
                return None
        elif c == "#" and texto[i - 1] in " \t\n;(":
            # Comentário dentro da substituição: vai até o fim da linha.
            i = texto.find("\n", i)
            if i < 0:
                return None
        elif c == "(":
            aberto += 1
        elif c == ")":
            aberto -= 1
            if aberto == 0:
                return i
        i += 1
    return None


def roda_o_programa(palavras, nome, nivel=0):
    """O comando roda `hopper_documentation.py <nome>`. Antes do programa podem vir variáveis de ambiente, palavras
    como `then` e `exec`, `env`, `timeout` e o Python com as opções dele; o texto de `-c` de um shell e os argumentos de
    `eval` são outro texto de shell."""
    i = 0
    while i < len(palavras) and (VARIAVEL_DE_AMBIENTE.match(palavras[i]) or palavras[i] in ANTES_DO_COMANDO):
        i += 1
    if i < len(palavras) and os.path.basename(palavras[i]) == "env":
        i += 1
        while i < len(palavras) and (VARIAVEL_DE_AMBIENTE.match(palavras[i]) or palavras[i].startswith("-")):
            i += 2 if palavras[i] in ("-u", "--unset", "-C", "--chdir") else 1
    if i < len(palavras) and palavras[i] == "timeout":
        i += 1
        while i < len(palavras) and palavras[i].startswith("-"):
            i += 2 if palavras[i] in ("-s", "-k") else 1
        i += 1
    if i < len(palavras) and os.path.basename(palavras[i]) in SHELLS:
        tem_c, j, argumentos = False, 0, palavras[i + 1:]
        while j < len(argumentos) and len(argumentos[j]) > 1 and argumentos[j][0] in "-+":
            opcao = argumentos[j]
            if opcao == "--":
                j += 1
                break
            curta = not opcao.startswith("--")
            tem_c = tem_c or (curta and opcao[0] == "-" and "c" in opcao)
            j += 2 if opcao in ("--rcfile", "--init-file") or (curta and ("o" in opcao[1:] or "O" in opcao[1:])) else 1
        return tem_c and j < len(argumentos) and nivel < 3 and texto_roda_o_programa(argumentos[j], nome, nivel + 1)
    if i < len(palavras) and palavras[i] == "eval":
        return nivel < 3 and texto_roda_o_programa(" ".join(palavras[i + 1:]), nome, nivel + 1)
    if i < len(palavras) and PYTHON.fullmatch(os.path.basename(palavras[i])):
        i += 1
        while i < len(palavras) and palavras[i].startswith("-") and palavras[i] not in ("-c", "-m"):
            i += 2 if palavras[i] in ("-W", "-X", "--check-hash-based-pycs") else 1
    return i + 1 < len(palavras) and os.path.basename(palavras[i]) == PROGRAMA and palavras[i + 1] == nome


def texto_roda_o_programa(texto, nome, nivel=0):
    return any(roda_o_programa(palavras, nome, nivel) for palavras in comandos_do_shell(texto))


def chama_o_comando(comando, nome):
    """O comando, em texto de shell ou em lista de argumentos, roda o comando `nome` da skill (C09 e C34)."""
    if isinstance(comando, list):
        return roda_o_programa(comando, nome)
    return PROGRAMA in re.sub(r"[\\\"'\n]", "", comando) and texto_roda_o_programa(comando, nome)


def documentos_do_historico(caminho):
    dados = Path(caminho).read_bytes()
    if dados.startswith(b"SQLite format 3\x00"):
        banco = sqlite3.connect("file:%s?mode=ro" % caminho, uri=True)
        try:
            tabelas = [t for (t,) in banco.execute("select name from sqlite_master where type = 'table'")]
            for tabela in tabelas:
                for linha in banco.execute('select * from "%s"' % tabela.replace('"', '""')):
                    for valor in linha:
                        if isinstance(valor, bytes):
                            valor = valor.decode("utf-8", "replace")
                        if isinstance(valor, str):
                            try:
                                yield json.loads(valor)
                            except ValueError:
                                continue
        finally:
            banco.close()
        return
    for linha in dados.decode("utf-8", "replace").splitlines():
        try:
            yield json.loads(linha)
        except ValueError:
            continue


def chamadas_dos_comandos(caminhos):
    """Quantas chamadas de cada comando da skill o histórico tem (C09 e C34)."""
    comandos = [c for caminho in caminhos for documento in documentos_do_historico(caminho) for c in comandos_em(documento)]
    return {nome: sum(1 for c in comandos if chama_o_comando(c, nome)) for nome in COMANDOS_DA_SKILL}


def sem_saida_de_comando(valor):
    """O valor JSON sem a saída dos comandos que a IA rodou, para que só a resposta dela conte como saída."""
    if isinstance(valor, dict):
        return {k: sem_saida_de_comando(v) for k, v in valor.items() if k.lower() not in CHAVES_DE_SAIDA_DE_COMANDO}
    if isinstance(valor, list):
        return [sem_saida_de_comando(v) for v in valor]
    return valor


def resposta_final(documento):
    """O texto da resposta final de 1 documento JSON da saída: `result` do evento final (Claude Code e Grok Build),
    `response` (agy) ou o texto do item `agent_message` (Codex). O `result` de um evento de outro tipo, como o
    resultado de uma ferramenta, não é resposta."""
    if not isinstance(documento, dict):
        return []
    tipo = documento.get("type")
    textos = [documento[c] for c in ("result", "response")
              if isinstance(documento.get(c), str) and tipo in (None, "result")]
    # No Codex, o item da resposta vem no evento `item.completed`; o item dentro de outro evento não é a resposta.
    item = documento.get("item") if isinstance(documento.get("item"), dict) and tipo in (None, "item.completed") else {}
    if item.get("type") in ("agent_message", "agentMessage") and isinstance(item.get("text"), str):
        textos.append(item["text"])
    return textos


def textos_da_saida(saida):
    """O texto da resposta final da ferramenta, sem os escapes do JSON e sem a saída dos comandos e os metadados, para
    achar os textos esperados. Das respostas da saída, vale só a última, porque as anteriores são intermediárias. Uma
    saída que não é JSON vale como veio."""
    partes, json_valido = [], False
    for linha in [saida] + saida.splitlines():
        try:
            documento = json.loads(linha)
        except ValueError:
            continue
        json_valido = True
        partes += resposta_final(sem_saida_de_comando(documento))
    return (partes[-1] if partes else "") if json_valido else saida


def prepara_pasta(base, ferramenta, idioma, caso, tentativa, valores, projeto=None):
    if valores.get("pasta_fixa"):
        pasta = base.parent / valores["pasta_fixa"]
        if pasta.is_symlink() or not pasta.is_dir() or os.path.realpath(str(pasta)) != str(base.parent.resolve() / valores["pasta_fixa"]):
            raise ValueError("%s: a pasta fixa %s não existe ou é um link; a sessão do MacBook a cria e a marca como "
                             "confiável" % (ferramenta, pasta))
        for item in pasta.iterdir():
            if item.is_dir() and not item.is_symlink():
                shutil.rmtree(str(item))
            else:
                item.unlink()
    else:
        pasta = base / ("%s-%s-%s-%d" % (ferramenta, idioma, caso.name, tentativa))
        pasta.mkdir(parents=True)
    origem = RAIZ / "hopper-documentation" / "skills" / "hopper-documentation"
    shutil.copytree(str(origem), str(pasta / valores["pasta_da_skill"] / "hopper-documentation"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if projeto:
        shutil.copytree(str(RAIZ / projeto), str(pasta), dirs_exist_ok=True)
    return pasta.resolve()


def encerra_grupo(processo):
    try:
        os.killpg(processo.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    processo.wait()


def roda_uma_vez(ferramenta, idioma, caso, tentativa, base, saida, valores):
    esperado = json.loads((caso / "esperado.json").read_text(encoding="utf-8"))
    aciona = esperado["aciona"]
    comando_esperado = esperado.get("comando", "pedido")
    prompt = (caso / "prompt.md").read_text(encoding="utf-8").strip()
    pasta = prepara_pasta(base, ferramenta, idioma, caso, tentativa, valores, esperado.get("projeto"))
    comando = []
    for a in COMANDOS[ferramenta]:
        if a == "{opcoes}":
            comando += valores["opcoes"]
        else:
            comando.append(a.replace("{prompt}", prompt).replace("{pasta}", str(pasta)))
    env = dict(os.environ, HOPPER_DOCUMENTATION_RUN="1")
    destino = saida / ferramenta / idioma / caso.name / str(tentativa)
    destino.mkdir(parents=True, exist_ok=True, mode=0o700)
    resultado = {"ferramenta": ferramenta, "idioma": idioma, "caso": caso.name, "tentativa": tentativa,
                 "aciona": aciona, "comando_esperado": comando_esperado if aciona else None, "pasta": str(pasta),
                 "comando": comando, "falhas": []}
    inicio = time.monotonic()
    with (destino / "stdout.txt").open("w", encoding="utf-8") as out, \
            (destino / "stderr.txt").open("w", encoding="utf-8") as err:
        processo = None
        try:
            processo = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=out, stderr=err, cwd=str(pasta),
                                        env=env, start_new_session=True)
            resultado["codigo"] = processo.wait(timeout=PRAZO_SEGUNDOS)
        except subprocess.TimeoutExpired:
            encerra_grupo(processo)
            resultado["codigo"] = processo.returncode
            resultado["falhas"].append("prazo esgotado")
        except OSError as erro:
            resultado["codigo"] = None
            resultado["falhas"].append("não foi possível executar %s: %s" % (ferramenta, erro))
    resultado["segundos"] = round(time.monotonic() - inicio, 1)
    if resultado["codigo"] not in (0, None) and "prazo esgotado" not in resultado["falhas"]:
        resultado["falhas"].append("%s saiu com código %s" % (ferramenta, resultado["codigo"]))
    saida_da_ferramenta = (destino / "stdout.txt").read_text(encoding="utf-8")
    conversa = identificador(saida_da_ferramenta, valores["campo_da_conversa"])
    resultado["conversa"] = conversa
    if not conversa:
        resultado["falhas"].append("sem o campo %s na saída JSON" % valores["campo_da_conversa"])
    else:
        historicos = acha_historico(ferramenta, conversa)
        resultado["historicos"] = historicos
        if not historicos:
            resultado["falhas"].append("histórico da conversa não encontrado")
        else:
            chamadas = chamadas_dos_comandos(historicos)
            resultado["chamadas"] = chamadas
            if aciona and not chamadas[comando_esperado]:
                resultado["falhas"].append("o caso positivo não chamou o comando " + comando_esperado)
            for nome in sorted(chamadas):
                if not aciona and chamadas[nome]:
                    resultado["falhas"].append("o caso negativo chamou o comando " + nome)
    if aciona and esperado.get("saida_contem"):
        texto = textos_da_saida(saida_da_ferramenta)
        if not any(t in texto for t in esperado["saida_contem"]):
            resultado["falhas"].append("a saída não traz nenhum dos textos esperados: " +
                                       ", ".join(esperado["saida_contem"]))
    resultado["aprovado"] = not resultado["falhas"]
    grava_json(destino / "resultado.json", resultado)
    return resultado


def roda_caso(ferramenta, idioma, caso, base, saida, valores):
    """1ª execução; se reprovar, mais 2, e o caso passa só se as 2 passarem (C27)."""
    execucoes = [roda_uma_vez(ferramenta, idioma, caso, 1, base, saida, valores)]
    if not execucoes[0]["aprovado"]:
        execucoes += [roda_uma_vez(ferramenta, idioma, caso, n, base, saida, valores) for n in (2, 3)]
    aprovado = execucoes[0]["aprovado"] or all(e["aprovado"] for e in execucoes[1:])
    return {"ferramenta": ferramenta, "idioma": idioma, "caso": caso.name, "aprovado": aprovado,
            "oscilacao": not execucoes[0]["aprovado"] and any(e["aprovado"] for e in execucoes[1:]),
            "falhas": [f for e in execucoes for f in e["falhas"]]}


def seleciona_casos(idiomas, nomes):
    casos = []
    for idioma in idiomas:
        pasta = CASOS / idioma
        todos = sorted(p for p in pasta.iterdir() if p.is_dir())
        esperados = [json.loads((p / "esperado.json").read_text(encoding="utf-8")).get("aciona") for p in todos]
        positivos = POSITIVOS_POR_IDIOMA
        if len(todos) != CASOS_POR_IDIOMA or esperados.count(True) != positivos \
                or esperados.count(False) != CASOS_POR_IDIOMA - positivos:
            raise ValueError("%s: são %d casos positivos e %d negativos por idioma"
                             % (idioma, positivos, CASOS_POR_IDIOMA - positivos))
        casos += [p for p in todos if not nomes or p.name in nomes]
    faltam = set(nomes) - {p.name for p in casos}
    if faltam:
        raise ValueError("casos inexistentes: " + ", ".join(sorted(faltam)))
    return casos


def dentro_da_pasta(caminho, pasta):
    """`caminho` é `pasta` ou fica dentro dela. A comparação é pelo nome e, no que já existe, pela identidade do
    arquivo, para valer também com outra caixa ou outra forma Unicode do nome."""
    for candidato in [caminho] + list(caminho.parents):
        try:
            if candidato == pasta or os.path.samefile(str(candidato), str(pasta)):
                return True
        except OSError:
            continue
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Avaliações de acionamento (C27).")
    parser.add_argument("--pasta", type=Path, required=True, help="pasta de aceite onde ficam as pastas de teste")
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--ferramenta", action="append", choices=sorted(COMANDOS))
    parser.add_argument("--idioma", choices=["pt-br", "en"])
    parser.add_argument("--caso", action="append", default=[])
    parser.add_argument("--sem-2x", action="store_true",
                        help="roda com as opções que tiram a skill da versão 2.x (U4, antes de U9)")
    args = parser.parse_args(argv)
    try:
        pasta = args.pasta.resolve()
        if not dentro_da_pasta(args.saida.resolve(), pasta):
            raise ValueError("--saida precisa ficar dentro de --pasta, para sair na limpeza de F-L")
        ferramentas = args.ferramenta or sorted(COMANDOS)
        valores = {f: valores_de_u1(f, args.sem_2x) for f in ferramentas}
        for fixa in sorted(set(PASTAS_FIXAS.values()) | {v.get("pasta_fixa") for v in valores.values()} - {None}):
            # A pasta fixa é esvaziada antes de cada caso: a saída dentro dela seria apagada pelo caso seguinte.
            if dentro_da_pasta(args.saida.resolve(), pasta / fixa):
                raise ValueError("--saida não pode ficar dentro da pasta fixa %s, que cada caso esvazia" % fixa)
        for f in ferramentas:
            fixa = valores[f].get("pasta_fixa")
            if fixa and not (args.pasta.resolve() / fixa).is_dir():
                raise ValueError("%s: a pasta fixa %s não existe; a sessão do MacBook a cria e a marca como confiável"
                                 % (f, args.pasta.resolve() / fixa))
        casos = seleciona_casos([args.idioma] if args.idioma else ["pt-br", "en"], args.caso)
        for f in ferramentas:
            if not shutil.which(COMANDOS[f][0]):
                raise ValueError("%s não encontrado no PATH" % COMANDOS[f][0])
        carimbo = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        base = args.pasta.resolve() / ("avaliacoes-" + carimbo)
        saida = args.saida.resolve() / carimbo
        saida.mkdir(parents=True, mode=0o700)
        os.chmod(str(saida), 0o700)
    except (OSError, ValueError) as erro:
        print("falha ao preparar as avaliações: %s" % erro, file=sys.stderr)
        return 2
    resultados = []
    for ferramenta in ferramentas:
        for caso in casos:
            r = roda_caso(ferramenta, caso.parent.name, caso, base, saida, valores[ferramenta])
            resultados.append(r)
            estado = "aprovada" if r["aprovado"] else "reprovada"
            extra = " · oscilação" if r["oscilacao"] else ""
            detalhes = " · " + "; ".join(r["falhas"]) if r["falhas"] else ""
            print("%s/%s/%s: %s%s%s" % (ferramenta, r["idioma"], r["caso"], estado, extra, detalhes), flush=True)
    for ferramenta in ferramentas:
        da_ferramenta = [r for r in resultados if r["ferramenta"] == ferramenta]
        print("%s: %s" % (ferramenta, "aprovada" if all(r["aprovado"] for r in da_ferramenta) else "reprovada"))
    aprovadas = sum(r["aprovado"] for r in resultados)
    grava_json(saida / "resumo.json", {"total": len(resultados), "aprovadas": aprovadas, "casos": resultados})
    print("avaliações rodadas: %d, aprovadas: %d, reprovadas: %d" % (len(resultados), aprovadas,
                                                                     len(resultados) - aprovadas))
    return 0 if aprovadas == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
