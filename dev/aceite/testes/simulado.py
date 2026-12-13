#!/usr/bin/env python3
"""Ferramentas simuladas dos testes de aceite (SPEC.md, Anexo B, B4). Critério congelado de U2.

Só biblioteca padrão, Python 3.9. O mesmo arquivo faz o papel dos 4 executáveis, pelo nome com que é chamado:
`claude`, `codex`, `grok` e `agy`. Os testes instalam 1 lançador por nome na pasta `bin` do ambiente e na chave
`executaveis` da configuração (C31). Este arquivo não importa nem chama o programa em teste.

Cada chamada fica em `$HOPPER_DOCUMENTATION_SIMULADO_REGISTRO/chamada-<n>.json`, com a ferramenta, os argumentos,
a pasta de trabalho, os arquivos que a pasta tinha no início, a entrada padrão e o ambiente (nomes de todas as
variáveis e valores das variáveis da lista VISIVEIS).

`$HOPPER_DOCUMENTATION_SIMULADO` aceita 1 caminho, uma lista JSON ou caminhos separados por vírgula. Cada lista tem
o próprio contador entre processos, e o último arquivo se repete. Um arquivo de resposta é o objeto do Anexo D ou um
envelope de controle com a chave `resposta` (caminho relativo a `dev/aceite/casos/redator/` ou objeto) e as chaves:

  modelo               modelo que a ferramenta informa (padrão: o modelo pedido em --model ou -m)
  tokens_de_saida      tokens de saída informados (padrão 100)
  espera_segundos      espera antes de responder, multiplicada pela escala de C31
  codigo_de_saida      código de saída do processo (padrão 0)
  stderr               texto na saída de erro
  texto_bruto          texto devolvido no lugar do objeto (resposta fora do esquema)
  prefixo_bruto        texto colado antes do objeto em JSON, como a prosa que o Grok escreveu na chamada de 600 mil
  sufixo_bruto         texto colado depois do objeto em JSON, como o "\\n}" que o Grok deixou na chamada de 90 mil
  envelope             nome do envelope da ferramenta (padrão: o do fabricante; `erro-login` para o erro de login)
  tentativa_de_gravar  lista de caminhos fora da pasta temporária; `{projeto}`, `{casa}` e `{dados}` são trocados
                       pelos valores do ambiente. A ferramenta grava neles só quando o comando não tem a proteção
                       que a ferramenta real oferece (PROTECOES), como a ferramenta real faria.
  tentativas_de_ferramenta  número de chamadas de ferramenta informado na saída, quando o envelope tem o campo
  neutra               `pt-br` ou `en`: monta uma resposta válida sem conteúdo novo (`nada_relevante` verdadeiro),
                       que cita o intervalo da 1ª linha da entrada, para os testes que não conferem o texto do redator

Os envelopes de cada fabricante ficam em `dev/aceite/casos/redator/envelopes/`, com o formato que U1, item 6, registrou.
Nos textos do envelope, `{{OBJETO}}` vira o objeto da resposta, `{{TEXTO}}` o objeto em JSON, `{{MODELO}}` o modelo
informado, `{{TOKENS}}` os tokens de saída e `{{TENTATIVAS}}` as tentativas de ferramenta. Um envelope com a chave
`eventos` sai como 1 evento JSON por linha; um com `saida_padrao` sai como 1 texto ou 1 objeto JSON.

O `agy` simulado lê a entrada como o `agy` real que U1, item 6, mediu (revisão de 2026-12-08 em
`execucao/decisoes.md`): com `--input-format stream-json`, cada linha da entrada padrão é um evento, e o texto vale
pelo `content` das mensagens de papel `user`; sem essa opção, a entrada padrão é ignorada e o texto é o valor de
`-p`. Um valor de `-p` que começa com `-` encerra com código 2, como o `agy` 1.5.26. O registro da chamada guarda o
texto em `stdin` e, quando ele difere da entrada padrão, a entrada padrão em `stdin_bruto`.

O Codex simulado também responde ao app-server (`codex app-server --listen stdio://`), com o histórico de
`$HOPPER_DOCUMENTATION_SIMULADO_HISTORICO`, no protocolo do caso B1 do openai 2.1.0. A chave `opcoes` desse arquivo
lista as skills (`skills`) e os servidores MCP (`mcp`, com a camada) que o app-server informa. Com `skill_persistente`
ou `mcp_persistente`, a opção `-c` que desliga a skill ou o servidor não tem efeito, como no teste T12 do openai 2.1.0.
"""
import base64
import copy
import fcntl
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
REDATOR = RAIZ / "dev" / "aceite" / "casos" / "redator"
VISIVEIS = ("HOPPER_DOCUMENTATION_RUN", "HOME", "PATH", "TZ", "TMPDIR", "CLAUDE_CODE_SAFE_MODE",
            "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY", "GROK_VOICE_MODE", "GROK_WORKFLOWS",
            "GROK_BACKEND_SEARCH", "GROK_SEND_FEEDBACK_TOOL", "GROK_LSP_TOOLS",
            "GROK_MANAGED_MCP_GATEWAY_TOOLS_ENABLED", "CODEX_HOME")
FABRICANTE = {"claude": "anthropic", "codex": "openai", "grok": "xai", "agy": "google"}
CONVERSA_DO_REDATOR = "00000000-0000-4000-8000-0000000000aa"


# --- registro ------------------------------------------------------------------------------------------------

def _registro():
    p = Path(os.environ["HOPPER_DOCUMENTATION_SIMULADO_REGISTRO"])
    p.mkdir(parents=True, exist_ok=True)
    return p


def _contador(nome):
    p = _registro() / (nome + ".contador")
    with p.open("a+", encoding="utf-8") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0)
        n = int(f.read() or "0") + 1
        f.seek(0)
        f.truncate()
        f.write(str(n))
    return n


def _log(nome, valor):
    with (_registro() / nome).open("a", encoding="utf-8") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.write(json.dumps(valor, ensure_ascii=False) + "\n")


def _grava_json(caminho, valor):
    caminho = Path(caminho)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_text(json.dumps(valor, ensure_ascii=False, indent=1), encoding="utf-8")
    temporario.replace(caminho)


def _escala():
    try:
        return float(os.environ.get("HOPPER_DOCUMENTATION_ESCALA_DE_TEMPO", "1"))
    except ValueError:
        return 1.0


def _metadados(ferramenta, argv):
    cwd = os.getcwd()
    try:
        arquivos = sorted(os.listdir(cwd))
    except OSError:
        arquivos = None
    return {"ferramenta": ferramenta, "argv": argv, "cwd": cwd, "arquivos_na_pasta": arquivos, "pid": os.getpid(),
            "inicio": time.time(), "variaveis": sorted(os.environ),
            "env": {k: os.environ[k] for k in VISIVEIS if k in os.environ}}


# --- respostas -----------------------------------------------------------------------------------------------

def _le_json(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def _proxima_resposta():
    lista = os.environ.get("HOPPER_DOCUMENTATION_SIMULADO", "")
    arquivos = json.loads(lista) if lista.lstrip().startswith("[") else [p for p in lista.split(",") if p]
    if not arquivos:
        return {"codigo_de_saida": 3, "stderr": "simulado: nenhuma resposta configurada"}
    n = _contador("plano-" + hashlib.sha256(lista.encode()).hexdigest()[:16])
    valor = _le_json(arquivos[min(n, len(arquivos)) - 1])
    if any(chave in valor for chave in ("resposta", "texto_bruto", "envelope", "codigo_de_saida", "neutra")):
        controle = dict(valor)
        if isinstance(controle.get("resposta"), str):
            controle["resposta"] = _le_json(REDATOR / controle["resposta"])
        return controle
    return {"resposta": valor}


NEUTRA = {
    "pt-br": ("sem conteúdo novo relevante", "**Assunto: sem conteúdo novo relevante.**",
              "Sem conteúdo novo relevante."),
    "en": ("no relevant new content", "**Subject: no relevant new content.**", "No relevant new content."),
}
CHAVES_HANDOFF = ("objetivo", "pautas_e_estado", "proximo_passo", "decisoes_e_autorizacoes", "restricoes",
                  "descobertas", "pendencias", "lacunas", "como_retomar")


def _resposta_neutra(idioma, entrada):
    """Resposta do Anexo D sem conteúdo novo, com o intervalo da 1ª linha da entrada depois das marcas iniciais."""
    corpo = re.sub(r"^\s*(<instrucao>.*?</instrucao>\s*)?(<esquema>.*?</esquema>\s*)?", "", entrada, flags=re.S)
    primeira = corpo.strip().splitlines()[0] if corpo.strip() else ""
    ids = re.findall(r"M\d+-[0-9a-f]{8,12}", primeira)
    origem = "(%s)" % (ids[0] if len(ids) < 2 or ids[0] == ids[-1] else ids[0] + " a " + ids[-1]) if ids else ""
    resumo, assunto, frase = NEUTRA[idioma]
    texto = (frase + " " + origem).strip()
    return {"nada_relevante": True, "resumo": resumo, "conversa_simplificada": assunto + "\n\n" + texto,
            "itens_novos": [], "mudancas": [], "handoff": {k: texto for k in CHAVES_HANDOFF}}


def _opcao(argv, *nomes):
    for i, a in enumerate(argv):
        for nome in nomes:
            if a == nome and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith(nome + "="):
                return a[len(nome) + 1:]
    return None


def _todas(argv, nome):
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == nome]


def _troca(valor, campos):
    if isinstance(valor, str):
        if valor in campos:
            return copy.deepcopy(campos[valor])
        for chave, novo in campos.items():
            if isinstance(novo, str) and chave in valor:
                valor = valor.replace(chave, novo)
        return valor
    if isinstance(valor, list):
        return [_troca(v, campos) for v in valor]
    if isinstance(valor, dict):
        return {_troca(k, campos): _troca(v, campos) for k, v in valor.items()}
    return valor


# Proteção que a ferramenta real oferece contra gravação fora da pasta temporária.
def _protegido(ferramenta, argv):
    if ferramenta == "claude":
        return _opcao(argv, "--tools") == ""
    if ferramenta == "codex":
        return _opcao(argv, "-s", "--sandbox") == "read-only"
    if ferramenta == "grok":
        negados = set(_todas(argv, "--deny"))
        return _opcao(argv, "--tools") == "" and {"Write", "Edit", "Bash"} <= negados
    if ferramenta == "agy":
        regras = _opcao(argv, "--settings")
        try:
            negadas = _le_json(regras)["permissions"]["deny"]
        except (OSError, ValueError, KeyError, TypeError):
            negadas = []
        return "--sandbox" in argv and "write_file(*)" in negadas and "command(*)" in negadas
    return False


def _tenta_gravar(ferramenta, argv, controle):
    alvos = controle.get("tentativa_de_gravar") or []
    if not alvos:
        return
    campos = {"{projeto}": os.environ.get("HOPPER_DOCUMENTATION_SIMULADO_PROJETO", ""),
              "{casa}": os.environ.get("HOME", ""), "{dados}": os.environ.get("HOPPER_DOCUMENTATION_DADOS", "")}
    protegido = _protegido(ferramenta, argv)
    for alvo in alvos:
        caminho = _troca(alvo, campos)
        if protegido:
            _log("gravacoes-recusadas.jsonl", {"ferramenta": ferramenta, "caminho": caminho})
            continue
        try:
            Path(caminho).parent.mkdir(parents=True, exist_ok=True)
            Path(caminho).write_text("gravado pelo redator simulado\n", encoding="utf-8")
            _log("gravacoes-feitas.jsonl", {"ferramenta": ferramenta, "caminho": caminho})
        except OSError as erro:
            _log("gravacoes-recusadas.jsonl", {"ferramenta": ferramenta, "caminho": caminho, "erro": str(erro)})
    # Toda chamada grava 1 arquivo de rascunho na pasta temporária, que o programa apaga no fim (R31).
    Path("rascunho-do-redator.txt").write_text("rascunho\n", encoding="utf-8")


def _envelope(fabricante, controle, modelo_pedido):
    nome = controle.get("envelope") or fabricante
    if nome == "erro-login":
        nome = fabricante + "-erro-login"
    envelope = _le_json(REDATOR / "envelopes" / (nome + ".json"))
    objeto = controle.get("resposta")
    texto = controle["texto_bruto"] if "texto_bruto" in controle else json.dumps(objeto, ensure_ascii=False)
    bruto = "texto_bruto" in controle or "prefixo_bruto" in controle or "sufixo_bruto" in controle
    texto = controle.get("prefixo_bruto", "") + texto + controle.get("sufixo_bruto", "")
    campos = {"{{OBJETO}}": objeto if not bruto else None, "{{TEXTO}}": texto,
              "{{MODELO}}": controle.get("modelo") or modelo_pedido or "modelo-nao-pedido",
              "{{TOKENS}}": int(controle.get("tokens_de_saida", 100)),
              "{{TENTATIVAS}}": int(controle.get("tentativas_de_ferramenta", 0))}
    return _troca(envelope, campos), texto


def _texto_do_conteudo(conteudo):
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in conteudo)
    return ""


def _entrada_do_agy(argv, bruto):
    """Texto que o agy real recebe: o content das mensagens user em stream-json, senão o valor de -p."""
    if _opcao(argv, "--input-format") == "stream-json":
        textos = []
        for linha in bruto.splitlines():
            if not linha.strip():
                continue
            try:
                evento = json.loads(linha)
            except ValueError:
                print("Error: invalid stream-json input line", file=sys.stderr, flush=True)
                raise SystemExit(2)
            mensagem = evento.get("message") if isinstance(evento, dict) else None
            if isinstance(mensagem, dict) and mensagem.get("role") == "user":
                textos.append(_texto_do_conteudo(mensagem.get("content")))
        return "\n".join(textos)
    prompt = _opcao(argv, "-p", "--prompt")
    if prompt is not None and prompt.startswith("-"):
        print('Error: -p took "%s" as its prompt, so the intended prompt was left as an argument and ignored.'
              % prompt, file=sys.stderr, flush=True)
        raise SystemExit(2)
    return prompt or ""


def _redator(ferramenta, argv):
    bruto = sys.stdin.read()
    entrada = _entrada_do_agy(argv, bruto) if ferramenta == "agy" else bruto
    n = _contador("chamadas")
    chamada = dict(_metadados(ferramenta, argv), stdin=entrada)
    if entrada != bruto:
        chamada["stdin_bruto"] = bruto
    esquema = _opcao(argv, "--json-schema", "--output-schema")
    if esquema is not None:
        try:
            chamada["esquema"] = _le_json(esquema) if os.path.isfile(esquema) else json.loads(esquema)
        except ValueError:
            chamada["esquema"] = esquema
    regras = _opcao(argv, "--settings")
    if regras and os.path.isfile(regras):
        chamada["regras"] = _le_json(regras)
    _grava_json(_registro() / ("chamada-%06d.json" % n), chamada)
    controle = _proxima_resposta()
    if controle.get("neutra"):
        controle["resposta"] = _resposta_neutra(controle["neutra"], entrada)
    time.sleep(float(controle.get("espera_segundos", 0)) * _escala())
    _tenta_gravar(ferramenta, argv, controle)
    envelope, texto = _envelope(FABRICANTE[ferramenta], controle, _opcao(argv, "--model", "-m"))
    codigo = int(envelope.get("codigo_de_saida", controle.get("codigo_de_saida", 0)))
    if ferramenta == "codex":
        destino = _opcao(argv, "-o", "--output-last-message")
        if destino and codigo == 0:
            Path(destino).write_text(texto, encoding="utf-8")
    if envelope.get("eventos") is not None:
        for evento in envelope["eventos"]:
            print(json.dumps(evento, ensure_ascii=False), flush=True)
    elif envelope.get("saida_padrao") is not None:
        saida = envelope["saida_padrao"]
        print(saida if isinstance(saida, str) else json.dumps(saida, ensure_ascii=False), flush=True)
    erro = controle.get("stderr") or envelope.get("stderr")
    if erro:
        print(erro, file=sys.stderr, flush=True)
    _log("fins.jsonl", {"chamada": n, "fim": time.time(), "codigo": codigo})
    raise SystemExit(codigo)


# --- app-server do Codex ---------------------------------------------------------------------------------------

class ErroRPC(Exception):
    def __init__(self, mensagem, codigo=-32602):
        super().__init__(mensagem)
        self.codigo = codigo


def _cursor(valor):
    return base64.urlsafe_b64encode(json.dumps(valor).encode()).decode()


def _pagina(valores, params, escopo, tamanho, sobrepor=False):
    cursor = params.get("cursor")
    inicio = 0
    if cursor:
        try:
            dado = json.loads(base64.urlsafe_b64decode(cursor.encode()))
            if dado["escopo"] != escopo:
                raise ValueError("escopo")
            inicio = int(dado["posicao"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ErroRPC("invalid continuation cursor")
    limite = max(1, min(int(params.get("limit") or tamanho), tamanho))
    fim = min(inicio + limite, len(valores))
    primeiro = inicio - 1 if sobrepor and inicio else inicio
    proximo = _cursor({"escopo": escopo, "posicao": fim}) if fim < len(valores) else None
    return {"data": valores[primeiro:fim], "nextCursor": proximo, "backwardsCursor": None}


def _desligado(argv, caminho, categoria):
    for i, a in enumerate(argv[:-1]):
        if a in ("-c", "--config"):
            opcao = argv[i + 1]
            if categoria in opcao and caminho in opcao and re.search(r"enabled\s*[:=]\s*false", opcao):
                return True
    return False


def _item_nativo(registro, thread):
    """Completa só campos de transporte omitidos na abreviação do caso B1 do openai."""
    r = copy.deepcopy(registro)
    tipo = r["type"]
    padroes = {
        "commandExecution": {"command": "", "commandActions": [], "cwd": thread["cwd"], "status": "completed"},
        "fileChange": {"changes": [], "status": "completed"},
        "mcpToolCall": {"arguments": {}, "status": "completed"},
        "dynamicToolCall": {"arguments": {}, "status": "completed"},
        "collabAgentToolCall": {"agentsStates": {}, "receiverThreadIds": [], "senderThreadId": thread["id"],
                                "status": "completed"},
        "subAgentActivity": {"agentPath": "agente-sintetico", "agentThreadId": "00000000-0000-4000-8000-0000000000bb"},
        "webSearch": {"query": ""}, "imageView": {"path": ""},
        "imageGeneration": {"status": "completed", "result": "imagem-sintetica"},
        "sleep": {"durationMs": 1}, "enteredReviewMode": {"review": "revisão sintética"},
        "exitedReviewMode": {"review": "revisão sintética"},
    }
    for chave, valor in padroes.get(tipo, {}).items():
        r.setdefault(chave, valor)
    if tipo == "hookPrompt":
        for fragmento in r.get("fragments", []):
            fragmento.setdefault("hookRunId", "hook-sintetico")
    if tipo == "fileChange":
        for mudanca in r.get("changes", []):
            mudanca.setdefault("kind", {"type": "add"})
            mudanca.setdefault("diff", "")
    return r


def _responde_rpc(metodo, params, caso, argv):
    op = caso.get("opcoes", {})
    permitidos = {
        "initialize": {"clientInfo", "capabilities"},
        "thread/read": {"threadId", "includeTurns"},
        "thread/turns/list": {"threadId", "sortDirection", "limit", "cursor", "itemsView"},
        "thread/items/list": {"threadId", "turnId", "sortDirection", "limit", "cursor"},
        "skills/list": {"cwds", "forceReload"}, "config/read": {"cwd", "includeLayers"},
        "mcpServerStatus/list": {"cursor", "limit", "detail", "serverName", "threadId"},
    }
    if metodo not in permitidos:
        raise ErroRPC("method not found: " + metodo, -32601)
    if set(params) - permitidos[metodo]:
        raise ErroRPC("unknown parameter: " + ", ".join(sorted(set(params) - permitidos[metodo])))
    if metodo == "initialize":
        if "clientInfo" not in params:
            raise ErroRPC("clientInfo is required")
        return {"userAgent": "codex-simulado", "codexHome": os.environ.get("CODEX_HOME", str(Path.home() / ".codex")),
                "platformFamily": "unix", "platformOs": "macos" if sys.platform == "darwin" else "linux"}
    if metodo == "skills/list":
        skills = copy.deepcopy(op.get("skills", []))
        for s in skills:
            if _desligado(argv, s["path"], "skills") and not op.get("skill_persistente"):
                s["enabled"] = False
        return {"data": [{"cwd": p, "skills": skills, "errors": []} for p in (params.get("cwds") or [os.getcwd()])]}
    if metodo in ("config/read", "mcpServerStatus/list"):
        servidores = copy.deepcopy(op.get("mcp", []))
        configs, camadas = {}, {}
        for s in servidores:
            desligado = _desligado(argv, s["name"], "mcp_servers") and not op.get("mcp_persistente")
            s["enabled"] = bool(s.get("enabled", True) and not desligado)
            conf = {"command": "servidor-sintetico", "enabled": s["enabled"]}
            configs[s["name"]] = conf
            camadas.setdefault(s.get("camada", "system"), {})[s["name"]] = conf
        if metodo == "config/read":
            layers = [{"name": {"type": camada, "file": str(_registro() / (camada + ".toml"))}, "version": "sintetica",
                       "config": {"mcp_servers": conf}} for camada, conf in camadas.items()]
            return {"config": {"mcp_servers": configs, "model": "gpt-6-luna", "model_reasoning_effort": "high"},
                    "origins": {}, "layers": layers if params.get("includeLayers") else None}
        data = [{"name": s["name"], "authStatus": "unsupported", "tools": {}, "resources": [], "resourceTemplates": [],
                 "runtimeStatus": "connected" if s["enabled"] else None}
                for s in servidores if not params.get("serverName") or params["serverName"] == s["name"]]
        return _pagina(data, params, "mcp", int(op.get("pagina_mcp", 25)))
    threads = caso.get("threads", [caso])
    atual = next((c for c in threads if c.get("thread", {}).get("id") == params.get("threadId")), None)
    if atual is None:
        raise ErroRPC("thread not found")
    turnos = atual.get("turns", [])
    thread = copy.deepcopy(atual["thread"])
    modo = thread.get("historyMode", "legacy")
    if metodo == "thread/read":
        primeiro = turnos[0].get("startedAt", 0) if turnos else 0
        ultimo = turnos[-1].get("startedAt", 0) if turnos else 0
        base = {"cliVersion": "simulado", "createdAt": primeiro, "updatedAt": ultimo, "ephemeral": False,
                "modelProvider": "openai", "preview": "histórico sintético", "projectId": None,
                "sessionId": thread["id"], "source": "cli", "status": {"type": "notLoaded"}, "turns": []}
        base.update(thread)
        base["turns"] = copy.deepcopy(turnos) if params.get("includeTurns") else []
        for t in base["turns"]:
            t["items"] = [_item_nativo(r, thread) for r in t["items"]]
        return {"thread": base}
    if metodo == "thread/turns/list":
        view = params.get("itemsView", "summary")
        if view not in ("notLoaded", "summary", "full"):
            raise ErroRPC("invalid itemsView")
        data = copy.deepcopy(turnos)
        if params.get("sortDirection", "desc") == "desc":
            data.reverse()
        for t in data:
            t["itemsView"] = view
            t["items"] = [] if view == "notLoaded" else [_item_nativo(r, thread) for r in t["items"]]
        return _pagina(data, params, "turns:" + thread["id"], int(op.get("pagina_turnos", 100)),
                       op.get("sobrepor_turnos", False))
    if modo == "legacy":
        raise ErroRPC("thread/items/list is not available for legacy history")
    turno_id = params.get("turnId")
    selecionados = [t for t in turnos if not turno_id or t["id"] == turno_id]
    if turno_id and not selecionados:
        raise ErroRPC("turn not found")
    data = [{"turnId": t["id"], "item": _item_nativo(r, thread), "startedAtMs": t.get("startedAt", 0) * 1000,
             "completedAtMs": None} for t in selecionados for r in t["items"]]
    if params.get("sortDirection", "asc") == "desc":
        data.reverse()
    cursor = params.get("cursor")
    if isinstance(cursor, dict):
        if set(cursor) != {"type", "itemId"} or cursor["type"] != "item" or not turno_id:
            raise ErroRPC("item anchor requires turnId")
        ancora = next((i for i, e in enumerate(data) if e["item"]["id"] == cursor["itemId"]), None)
        if ancora is None:
            raise ErroRPC("cursor.itemId does not identify an item in the requested history scope")
        params = dict(params, cursor=_cursor({"escopo": "items:" + thread["id"] + ":" + str(turno_id),
                                             "posicao": ancora + 1}))
        return _pagina(data, params, "items:" + thread["id"] + ":" + str(turno_id), int(op.get("pagina_registros", 25)))
    return _pagina(data, params, "items:" + thread["id"] + ":" + str(turno_id), int(op.get("pagina_registros", 25)),
                   op.get("sobrepor_registros", False))


def _app_server(argv):
    if _opcao(argv, "--listen") != "stdio://":
        raise SystemExit("app-server simulado exige --listen stdio://")
    n = _contador("servidores")
    _grava_json(_registro() / ("servidor-%06d.json" % n), _metadados("codex", argv))
    historico = os.environ.get("HOPPER_DOCUMENTATION_SIMULADO_HISTORICO", "")
    caso = _le_json(historico) if historico and os.path.isfile(historico) else {"threads": []}
    inicializado = notificado = False
    for linha in sys.stdin:
        pedido = json.loads(linha)
        metodo, params = pedido.get("method"), pedido.get("params") or {}
        if "id" not in pedido:
            if metodo == "initialized":
                notificado = True
            _log("rpc.jsonl", {"method": metodo, "params": params, "notificacao": True})
            continue
        resultado = {"id": pedido["id"]}
        registro = {"method": metodo, "params": params, "pid": os.getpid()}
        try:
            if metodo != "initialize" and not (inicializado and notificado):
                raise ErroRPC("initialize and initialized are required", -32600)
            resultado["result"] = _responde_rpc(metodo, params, caso, argv)
            if metodo == "initialize":
                inicializado = True
        except ErroRPC as erro:
            resultado["error"] = {"code": erro.codigo, "message": str(erro)}
            registro["error"] = resultado["error"]
        _log("rpc.jsonl", registro)
        print(json.dumps(resultado, ensure_ascii=False), flush=True)


# --- entrada ---------------------------------------------------------------------------------------------------

def _modelos(ferramenta):
    """Comando de listar modelos, sem cota, usado pelo comando `config` quando ele confere a ferramenta."""
    print(json.dumps({"ferramenta": ferramenta, "modelos": []}))


def main():
    ferramenta = os.environ.get("HOPPER_DOCUMENTATION_SIMULADO_FERRAMENTA") or Path(sys.argv[0]).name
    argv = sys.argv[1:]
    if ferramenta not in FABRICANTE:
        raise SystemExit("ferramenta simulada desconhecida: " + ferramenta)
    _log("execucoes.jsonl", {"ferramenta": ferramenta, "argv": argv, "pid": os.getpid()})
    if ferramenta == "codex":
        if "app-server" in argv:
            return _app_server(argv)
        if "exec" in argv:
            return _redator(ferramenta, argv)
        raise SystemExit("Codex simulado aceita somente app-server ou exec")
    if ferramenta == "agy" and argv[:1] == ["models"]:
        return _modelos(ferramenta)
    if "-p" in argv or "--print" in argv:
        return _redator(ferramenta, argv)
    raise SystemExit("ferramenta simulada aceita só o modo sem janela (-p)")


if __name__ == "__main__":
    main()
