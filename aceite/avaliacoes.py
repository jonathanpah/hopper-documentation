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
`saida_contem` (textos dos quais 1 deve estar na saída da ferramenta, sem a saída dos comandos que a IA rodou). Um caso positivo passa quando o histórico tem
uma chamada de ferramenta de comando que casa com a expressão do comando esperado, a de C09 para `pedido` ou a de C34
para `retomar`, e, com `saida_contem`, quando a saída traz 1 dos textos. Um negativo passa quando o histórico não tem
chamada de nenhum dos 2 comandos. Só contam os textos de comando das chamadas de ferramenta da IA (chaves de
`CHAVES_DE_COMANDO` e o código das ferramentas `exec` e `js` do Codex), fora dos registros do usuário e dos metadados,
para que a leitura do SKILL.md pela IA, que traz os comandos no texto, não conte como chamada. A expressão segue a
regra de C09 e C34: o comando roda o programa, e um texto que só cita o comando não conta. Os textos esperados são
procurados só na resposta final da ferramenta.

A pasta fixa não pode ser link, para a limpeza não alcançar outra pasta. A saída de cada execução fica em pasta com
modo 0700, porque guarda a saída bruta da ferramenta; ela fica na pasta de aceite, fora do Git, e sai na limpeza de
F-L.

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
# C09 e C34: o comando, ou 1 dos comandos ligados por `;`, `&`, `|`, quebra de linha, parêntese, crase ou `$(`, começa
# pelo caminho do programa, com ou sem o Python e variáveis antes; vale também o texto de `-c` e `-lc` de um shell e o
# valor de `cmd` ou `command` no código do Codex.
_INICIO = r"(?:^|[;&|\n(`]|\$\(|(?<![\w-])-l?c\s+|\b(?:cmd|command)\s*:\s*)\s*[\"'`]?\s*"
_ANTES = r"(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:(?:\S*/)?python3?(?:\.\d+)?(?:\s+-[A-Za-z]+)*\s+)?"
_PROGRAMA = r"(?:\"[^\"\n]*|'[^'\n]*|[^\s\"';&|`]*)hopper_documentation\.py[\"']?\s+"
EXPRESSOES = {nome: re.compile(_INICIO + _ANTES + _PROGRAMA + nome + r"(?![\w-])", re.M)
              for nome in ("pedido", "retomar")}
CHAVES_DE_COMANDO = {"command", "cmd", "commandline", "command_line"}
CHAVES_COM_ARGUMENTOS = {"arguments", "input", "args", "parameters"}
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


def comandos_em(valor, chave=None):
    """Textos de comando das chamadas de ferramenta da IA: valores das chaves de `CHAVES_DE_COMANDO`, inclusive dentro
    de argumentos gravados como texto JSON, e o código das ferramentas `exec` e `js` do Codex. Os registros do usuário
    e os metadados ficam de fora."""
    if isinstance(valor, dict):
        if do_usuario(valor):
            return
        if str(valor.get("name") or "").lower() in FERRAMENTAS_DE_CODIGO:
            for campo in ("input", "code"):
                if isinstance(valor.get(campo), str):
                    yield re.sub(r"\\(.)", r"\1", valor[campo])
        for k, v in valor.items():
            if k.lower() not in CHAVES_DE_METADADOS:
                yield from comandos_em(v, k)
        return
    nome = (chave or "").lower()
    if isinstance(valor, list):
        if nome in CHAVES_DE_COMANDO and all(isinstance(v, str) for v in valor):
            yield " ".join(valor)
            return
        for v in valor:
            yield from comandos_em(v, chave)
        return
    if not isinstance(valor, str):
        return
    if nome in CHAVES_DE_COMANDO:
        yield valor
    if nome in CHAVES_COM_ARGUMENTOS or nome in CHAVES_DE_COMANDO:
        try:
            interno = json.loads(valor)
        except ValueError:
            return
        if isinstance(interno, (dict, list)):
            yield from comandos_em(interno, chave if isinstance(interno, list) else None)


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
    textos = [c for caminho in caminhos for documento in documentos_do_historico(caminho) for c in comandos_em(documento)]
    return {nome: sum(1 for c in textos if expressao.search(c)) for nome, expressao in EXPRESSOES.items()}


def sem_saida_de_comando(valor):
    """O valor JSON sem a saída dos comandos que a IA rodou, para que só a resposta dela conte como saída."""
    if isinstance(valor, dict):
        return {k: sem_saida_de_comando(v) for k, v in valor.items() if k.lower() not in CHAVES_DE_SAIDA_DE_COMANDO}
    if isinstance(valor, list):
        return [sem_saida_de_comando(v) for v in valor]
    return valor


def resposta_final(documento):
    """O texto da resposta final de 1 documento JSON da saída: `result` (Claude Code e Grok Build), `response` (agy) ou
    o texto do item `agent_message` (Codex)."""
    if not isinstance(documento, dict):
        return []
    textos = [documento[c] for c in ("result", "response") if isinstance(documento.get(c), str)]
    item = documento.get("item") if isinstance(documento.get("item"), dict) else {}
    if item.get("type") in ("agent_message", "agentMessage") and isinstance(item.get("text"), str):
        textos.append(item["text"])
    return textos


def textos_da_saida(saida):
    """Os textos da resposta final da ferramenta, sem os escapes do JSON e sem a saída dos comandos e os metadados, para
    achar os textos esperados. Uma saída que não é JSON vale como veio."""
    partes, json_valido = [], False
    for linha in [saida] + saida.splitlines():
        try:
            documento = json.loads(linha)
        except ValueError:
            continue
        json_valido = True
        partes += resposta_final(sem_saida_de_comando(documento))
    return "\n".join(partes) if json_valido else saida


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
        ferramentas = args.ferramenta or sorted(COMANDOS)
        valores = {f: valores_de_u1(f, args.sem_2x) for f in ferramentas}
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
