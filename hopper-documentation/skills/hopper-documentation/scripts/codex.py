"""Adaptador do Codex (S2): verificação pelo JSONL de `transcript_path`, cópia pelo app-server e redator `codex exec`.
A leitura pelo app-server e a conferência do redator vêm das decisões C01, C03 e C11 do openai 2.1.0 (Anexo D e
Anexo I).
"""
import json
import os
import re
import selectors
import subprocess
import time

import hopper_documentation as N

ZSTD = b"\x28\xb5\x2f\xfd"
INJETADOS = ("# AGENTS.md instructions", "<environment_context>", "<user_instructions>",
             "<external_codex_apps_open_page>", "<turn_aborted>", "<subagent_notification>")
EXCLUIDOS = {"reasoning", "functionCallOutput", "hookPrompt", "contextCompaction", "subAgentActivity", "sleep",
             "enteredReviewMode", "exitedReviewMode"}
RECUSAS = ("aborted by user", "rejected by user")
LEITURA = ["--disable", "hooks", "--disable", "plugins"]
FERRAMENTAS_DE_CODIGO = ("exec", "js")
ESCAPE = re.compile(r"\\(.)", re.S)
GZIP = b"\x1f\x8b"
TIPOS_DE_FERRAMENTA_DO_REDATOR = ("command_execution", "mcp_tool_call", "web_search", "file_change")
DESLIGADOS = ("hooks", "plugins", "apps", "multi_agent", "browser_use", "computer_use", "image_generation",
              "shell_tool", "unified_exec")
CAMADAS_DO_USUARIO = ("user", "sessionFlags")
# Prazos do app-server, em segundos. A partida demora mais que os pedidos seguintes.
PRAZO_DA_PARTIDA = 120
PRAZO_DO_PEDIDO = 30
PRAZO_DO_FIM = 5




# ---------------------------------------------------------------------------------------------------------------------
# App-server: JSON-RPC pela entrada e saída padrão, só leitura (C13).
# ---------------------------------------------------------------------------------------------------------------------
class ErroRpc(Exception):
    def __init__(self, codigo, mensagem, metodo=""):
        super().__init__(mensagem)
        self.codigo = codigo
        self.metodo = metodo

    def motivo(self):
        return N.T["motivo_app_server"].format(metodo=self.metodo, mensagem=str(self) or self.codigo)


class AppServer:
    """`codex app-server --listen stdio://`, com prazo por chamada para uma resposta que não chega."""

    def __init__(self, exe, argumentos, pasta):
        self.sequencia, self.buffer = 0, bytearray()
        ambiente = dict(os.environ, HOPPER_DOCUMENTATION_RUN="1", PYTHONDONTWRITEBYTECODE="1")
        try:
            self.processo = subprocess.Popen([exe, "app-server", "--listen", "stdio://"] + list(argumentos),
                                             cwd=pasta, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.DEVNULL, env=ambiente)
        except OSError as erro:
            raise N.Falha(N.T["motivo_executavel"].format(nome="codex") + f" ({erro.strerror or erro})")
        self.seletor = selectors.DefaultSelector()
        self.seletor.register(self.processo.stdout, selectors.EVENT_READ)
        try:
            self.chamar("initialize", {"clientInfo": {"name": "hopper_documentation", "version": N.VERSAO},
                                       "capabilities": {"experimentalApi": True}})
            self.enviar({"method": "initialized"})
        except BaseException:
            self.fechar()
            raise

    def enviar(self, valor):
        try:
            self.processo.stdin.write((json.dumps(valor) + "\n").encode("utf-8"))
            self.processo.stdin.flush()
        except (BrokenPipeError, OSError):
            raise N.Falha(N.T["motivo_leitor"].format(detalhe=str(valor.get("method"))))

    def chamar(self, metodo, params):
        self.sequencia += 1
        ident = self.sequencia
        self.enviar({"id": ident, "method": metodo, "params": params})
        fim = time.monotonic() + (PRAZO_DA_PARTIDA if metodo == "initialize" else PRAZO_DO_PEDIDO)
        while True:
            while b"\n" in self.buffer:
                linha, _, resto = bytes(self.buffer).partition(b"\n")
                self.buffer[:] = resto
                try:
                    valor = json.loads(linha.decode("utf-8", "replace")) if linha.strip() else None
                except ValueError:
                    continue
                if not isinstance(valor, dict) or valor.get("id") != ident or "method" in valor:
                    continue
                if "error" in valor:
                    erro = valor["error"] if isinstance(valor["error"], dict) else {}
                    raise ErroRpc(erro.get("code"), N.ocultar(str(erro.get("message", "")))[:300], metodo)
                if not isinstance(valor.get("result"), dict):
                    raise N.FormatoNaoReconhecido()
                return valor["result"]
            resta = fim - time.monotonic()
            if resta <= 0:
                raise N.Falha(N.T["motivo_leitor"].format(detalhe=metodo))
            if self.seletor.select(resta):
                pedaco = os.read(self.processo.stdout.fileno(), 1 << 20)
                if not pedaco:
                    raise N.Falha(N.T["motivo_leitor"].format(detalhe=metodo))
                self.buffer.extend(pedaco)

    def paginas(self, metodo, params):
        """Todas as páginas de um método com `nextCursor`. Um cursor repetido para a leitura."""
        cursor, vistos = None, set()
        while True:
            pagina = self.chamar(metodo, dict(params, cursor=cursor) if cursor else params)
            if not isinstance(pagina.get("data"), list):
                raise N.FormatoNaoReconhecido()
            yield pagina["data"]
            cursor = pagina.get("nextCursor")
            if not cursor:
                return
            chave = json.dumps(cursor, sort_keys=True)
            if chave in vistos:
                raise N.FormatoNaoReconhecido()
            vistos.add(chave)

    def fechar(self):
        self.seletor.close()
        try:
            if self.processo.poll() is None:
                self.processo.terminate()
                try:
                    self.processo.wait(timeout=PRAZO_DO_FIM)
                except subprocess.TimeoutExpired:
                    self.processo.kill()
                    self.processo.wait()
        finally:
            for canal in (self.processo.stdin, self.processo.stdout):
                try:
                    canal.close()
                except OSError:
                    pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()


def executavel_do_codex(config=None):
    exe = N.executavel("codex", config if config is not None else N.configuracao()[0])
    if not exe:
        raise N.Falha(N.T["motivo_executavel"].format(nome="codex"))
    return exe


def ler_conversa(servidor, conversa, turno_da_ancora=None):
    """Dados da conversa e turnos em ordem, cada um com os itens. Com `turno_da_ancora`, a leitura volta do turno mais
    novo até ele, como no openai 2.1.0; sem ele, lê a conversa inteira."""
    try:
        thread = servidor.chamar("thread/read", {"threadId": conversa, "includeTurns": False}).get("thread")
    except ErroRpc:
        raise N.HistoricoNaoEncontrado()
    if not isinstance(thread, dict) or thread.get("id") != conversa:
        raise N.FormatoNaoReconhecido()
    modo = thread.get("historyMode", "legacy")
    if modo not in ("paginated", "legacy"):
        raise N.FormatoNaoReconhecido()
    turnos, vistos, achou = [], set(), False
    params = {"threadId": conversa, "sortDirection": "desc", "limit": 100,
              "itemsView": "notLoaded" if modo == "paginated" else "full"}
    for pagina in servidor.paginas("thread/turns/list", params):
        for turno in pagina:
            if not isinstance(turno, dict) or not turno.get("id"):
                raise N.FormatoNaoReconhecido()
            if turno["id"] in vistos:
                continue
            vistos.add(turno["id"])
            turnos.append(turno)
            if turno_da_ancora and turno["id"] == turno_da_ancora:
                achou = True
                break
        if achou:
            break
    turnos.reverse()
    for turno in turnos:
        if modo == "paginated":
            itens = []
            params = {"threadId": conversa, "turnId": turno["id"], "sortDirection": "asc"}
            for pagina in servidor.paginas("thread/items/list", params):
                for entrada in pagina:
                    if not isinstance(entrada, dict) or entrada.get("turnId", turno["id"]) != turno["id"]:
                        raise N.FormatoNaoReconhecido()
                    itens.append(entrada.get("item"))
        else:
            itens = turno.get("items")
        if not isinstance(itens, list):
            raise N.FormatoNaoReconhecido()
        unicos, ids = [], set()
        for item in itens:
            if not isinstance(item, dict) or not item.get("id"):
                raise N.FormatoNaoReconhecido()
            if item["id"] not in ids:
                ids.add(item["id"])
                unicos.append(item)
        turno["items"] = unicos
    return thread, turnos


# ---------------------------------------------------------------------------------------------------------------------
# Verificação: parte nova, volume (B6, linha de S2) e pedido (R17).
# ---------------------------------------------------------------------------------------------------------------------
def lista(valor):
    return valor if isinstance(valor, list) else []


def contar(p, c):
    """Volume de 1 `response_item` do rollout, igual a aceite/volume.py."""
    tipo = p.get("type")
    if tipo == "message":
        for item in lista(p.get("content")):
            if not isinstance(item, dict):
                continue
            if item.get("type") in ("input_text", "output_text"):
                c.texto(item.get("text"))
            elif item.get("type") == "input_image":
                c.imagens += 1
            else:
                # Item de tipo desconhecido: os textos dele contam como texto, nunca como imagem (caso de borda de R09).
                c.desconhecido(item)
    elif tipo == "reasoning":
        for item in lista(p.get("summary")) + lista(p.get("content")):
            if isinstance(item, dict):
                c.texto(item.get("text"))
    elif tipo == "function_call":
        c.chamada(p.get("name"), p.get("arguments"))
    elif tipo == "custom_tool_call":
        c.chamada(p.get("name"), p.get("input"))
    elif tipo in ("function_call_output", "custom_tool_call_output"):
        c.resultado(p.get("output"))


def texto_do_comando(valor):
    if isinstance(valor, list):
        return " ".join(str(v) for v in valor)
    return valor if isinstance(valor, str) else ""


def comando_para_o_pedido(valor):
    """O comando como o pedido o lê (C09): a lista de argumentos fica lista; o texto fica texto."""
    return valor if isinstance(valor, list) else texto_do_comando(valor)


# No código JavaScript do `exec`: a chave `cmd` ou `command` de um objeto, sem aspas, e os dois-pontos depois de uma chave.
CHAVE_DE_COMANDO = re.compile(r"(?<![\w$.])(?:cmd|command)\s*:\s*")
DOIS_PONTOS = re.compile(r"\s*:\s*")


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


def texto_do_codigo(codigo):
    """Os comandos do código JavaScript do `exec`: o valor de cada chave `cmd` ou `command`, com ou sem aspas na chave,
    sem os escapes do JavaScript, 1 por linha (C09). O código é lido com as cadeias e os comentários dele: a chave
    dentro de um comentário ou de outra cadeia que cita o comando não conta."""
    if not isinstance(codigo, str):
        return ""
    comandos, i, n, espera_valor = [], 0, len(codigo), False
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
            depois = DOIS_PONTOS.match(codigo, i)
            if espera_valor:
                espera_valor = False
                comandos.append(valor_do_literal(literal))
            elif depois and literal[1:-1] in ("cmd", "command"):
                espera_valor, i = True, depois.end()
        else:
            chave = CHAVE_DE_COMANDO.match(codigo, i)
            if chave:
                espera_valor, i = True, chave.end()
            else:
                espera_valor = espera_valor and c.isspace()
                i += 1
    return "\n".join(comandos)


def valor_do_literal(literal):
    """O texto de uma cadeia do JavaScript, sem as aspas e sem os escapes."""
    if literal[:1] == '"':
        try:
            return json.loads(literal)
        except ValueError:
            pass
    return ESCAPE.sub(r"\1", literal[1:-1])


def comando_dos_argumentos(nome, argumentos):
    """Texto do comando de uma `function_call`: `cmd` ou `command` dos argumentos em JSON; no `js`, o código. Outra
    chamada não é de comando (R17)."""
    if not isinstance(argumentos, str):
        return ""
    try:
        valor = json.loads(argumentos)
    except ValueError:
        return ""
    if not isinstance(valor, dict):
        return ""
    for chave in ("cmd", "command"):
        if chave in valor:
            return comando_para_o_pedido(valor[chave])
    return texto_do_codigo(valor.get("code")) if nome in FERRAMENTAS_DE_CODIGO else ""


def texto_da_saida(valor):
    if isinstance(valor, str):
        return valor
    if isinstance(valor, list):
        return " ".join(texto_da_saida(v) for v in valor)
    if isinstance(valor, dict):
        return " ".join(texto_da_saida(valor.get(k)) for k in ("text", "content", "output") if k in valor)
    return ""


def pedidos_do_item(p, pedidos, recusados):
    tipo = p.get("type")
    if tipo in ("function_call_output", "custom_tool_call_output"):
        saida = texto_da_saida(p.get("output")).lower()
        if any(recusa in saida for recusa in RECUSAS):
            recusados.add(N.impressao_da_chamada(p.get("call_id")))
        return
    if tipo == "function_call":
        comando = comando_dos_argumentos(p.get("name"), p.get("arguments"))
    elif tipo == "custom_tool_call" and p.get("name") in FERRAMENTAS_DE_CODIGO:
        comando = texto_do_codigo(p.get("input"))
    elif tipo == "local_shell_call":
        acao = p.get("action") if isinstance(p.get("action"), dict) else {}
        comando = comando_para_o_pedido(acao.get("command"))
    else:
        return
    codigo = N.codigo_do_pedido(comando)
    if codigo is not None:
        pedidos.append((N.impressao_da_chamada(p.get("call_id")), codigo))


def jsonl_simples(inicio):
    """O começo do arquivo é de um JSONL simples: a 1ª linha completa é um objeto JSON. Uma 1ª linha ainda sem
    quebra conta como JSONL, porque o arquivo pode estar sendo gravado."""
    if inicio.startswith(ZSTD) or inicio.startswith(GZIP):
        return False
    linha, quebra, _ = inicio.partition(b"\n")
    if not quebra:
        return True
    try:
        return isinstance(json.loads(linha.decode("utf-8")), dict)
    except (UnicodeDecodeError, ValueError):
        return False


def ler(ident, posicao, estado):
    """Parte nova do rollout depois da posição em bytes (C06). Um arquivo que não é JSONL simples, como o comprimido,
    é lido pelo app-server (C13)."""
    historico = ident.get("historico") or ""
    # Depois da 1ª leitura do JSONL, bastam os 4 primeiros bytes para notar a troca para um arquivo comprimido.
    ja_lido = estado.get("leitura_codex") == "jsonl" and isinstance(posicao, int) and posicao > 0
    try:
        with open(historico, "rb") as arquivo:
            inicio = arquivo.read(4 if ja_lido else 1 << 20)
    except OSError:
        raise N.HistoricoNaoEncontrado()
    if not jsonl_simples(inicio):
        return ler_pelo_app_server(ident, posicao, estado)
    leitor = N.LeitorJsonl(historico, posicao if estado.get("leitura_codex", "jsonl") == "jsonl" else 0,
                           estado.get("impressao"))
    c = N.Contagem()
    pedidos, recusados = [], set()
    projeto = ""
    primeiro = True
    for registro in leitor.registros():
        if not isinstance(registro, dict) or (primeiro and ("type" not in registro or "payload" not in registro)):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        p = registro.get("payload") if isinstance(registro.get("payload"), dict) else {}
        if registro.get("type") == "session_meta" and not projeto and isinstance(p.get("cwd"), str):
            projeto = p["cwd"]
        if registro.get("type") == "response_item":
            contar(p, c)
            pedidos_do_item(p, pedidos, recusados)
    if leitor.sem_json():
        raise N.FormatoNaoReconhecido()
    return {"posicao": leitor.posicao, "linhas": leitor.linhas, "caracteres": c.caracteres, "imagens": c.imagens,
            "pedidos": [codigo for chamada, codigo in pedidos if chamada is None or chamada not in recusados],
            "chamadas": [[chamada, codigo] for chamada, codigo in pedidos if chamada is None or chamada not in recusados],
            "recusados": sorted(r for r in recusados if r), "projeto": projeto, "motivo": leitor.aviso(),
            "extra": {"leitura_codex": "jsonl", "impressao": leitor.impressao()}}


def contar_item(item, c):
    """Volume de 1 item do app-server, para o rollout comprimido (caso de borda de R09)."""
    tipo = item.get("type")
    if tipo == "userMessage":
        for bloco in lista(item.get("content")):
            if not isinstance(bloco, dict):
                continue
            if bloco.get("type") == "text":
                c.texto(bloco.get("text"))
            elif bloco.get("type") in ("image", "localImage"):
                c.imagens += 1
    elif tipo in ("agentMessage", "plan"):
        c.texto(item.get("text"))
    else:
        c.desconhecido({k: v for k, v in item.items() if k not in ("id", "type", "status")})


def ler_pelo_app_server(ident, posicao, estado):
    """A posição é o número de itens já lidos da conversa, na ordem dos turnos (C13)."""
    try:
        with AppServer(executavel_do_codex(), LEITURA, str(N.dados())) as servidor:
            thread, turnos = ler_conversa(servidor, ident["conversa"])
    except ErroRpc:
        raise N.FormatoNaoReconhecido()
    itens = [item for turno in turnos for item in turno["items"]]
    ultimo = next((f"{turno['id']}/{turno['items'][-1]['id']}" for turno in reversed(turnos) if turno["items"]), "")
    inicio = posicao if (estado.get("leitura_codex") == "app-server" and isinstance(posicao, int)
                         and 0 <= posicao <= len(itens)) else 0
    c = N.Contagem()
    pedidos, recusados = [], []
    for item in itens[inicio:]:
        contar_item(item, c)
        if item.get("type") == "commandExecution":
            chamada = N.impressao_da_chamada(item.get("id"))
            if item.get("status") == "declined":
                recusados.append(chamada)
                continue
            codigo = N.codigo_do_pedido(comando_para_o_pedido(item.get("command")))
            if codigo is not None:
                pedidos.append([chamada, codigo])
    projeto = thread.get("cwd") if isinstance(thread.get("cwd"), str) else ""
    return {"posicao": len(itens), "linhas": len(itens) - inicio, "caracteres": c.caracteres, "imagens": c.imagens,
            "pedidos": [codigo for _, codigo in pedidos], "chamadas": pedidos, "recusados": [r for r in recusados if r],
            "projeto": projeto, "extra": {"leitura_codex": "app-server", "ultimo_item": ultimo}}


# ---------------------------------------------------------------------------------------------------------------------
# Cópia: registros e mensagens da conversa pelo app-server (R20 a R26).
# ---------------------------------------------------------------------------------------------------------------------
def turno_da_ancora(ctx):
    pasta = N.pasta_da_conversa(ctx.pasta_doc, ctx.codigo)
    gravadas = N.Documento2(pasta / N.T["d2"]).mensagens() if pasta else []
    return gravadas[-1]["ultimo"].split("/", 1)[0] if gravadas else None


def registros_da_copia(ctx):
    """1 registro por item, com o identificador `<turno>/<item>`, e 1 registro `<turno>/status` para o turno
    interrompido ou que falhou, quando ele já terminou (openai 2.1.0)."""
    try:
        with AppServer(executavel_do_codex(ctx.config), LEITURA, str(N.dados())) as servidor:
            _, turnos = ler_conversa(servidor, ctx.conversa, turno_da_ancora(ctx))
    except ErroRpc as erro:
        raise N.Falha(erro.motivo())
    registros = []
    for i, turno in enumerate(turnos):
        hora = turno.get("startedAt")
        for item in turno["items"]:
            registros.append({"_id": f"{turno['id']}/{item['id']}", "_hora": hora, "_turno": turno["id"], "item": item})
        situacao = turno.get("status")
        erro = turno.get("error") if isinstance(turno.get("error"), dict) else {}
        terminado = (i < len(turnos) - 1 or type(turno.get("completedAt")) is int
                     or (situacao == "failed" and bool(erro.get("message"))))
        if situacao in ("interrupted", "failed") and terminado:
            registros.append({"_id": f"{turno['id']}/status", "_hora": hora, "_turno": turno["id"],
                              "situacao": situacao, "erro": str(erro.get("message") or "")})
    return ate_o_item_medido(ctx, registros)


def ate_o_item_medido(ctx, registros):
    """A cópia de uma rodada para no último item que a leitura da própria rodada mediu, quando ela leu pelo app-server
    e por isso mede na mesma escala (C06). O registro do fim do turno desse item, de interrupção ou de falha, vem
    junto (R24). Se a leitura não mediu nenhum item, a cópia não leva nada. Com a leitura pelo JSONL, as 2 fontes não
    têm um ponto comum, e a cópia leva tudo."""
    extra = getattr(ctx, "extra_da_leitura", None) or {}
    if N.limite_da_copia(ctx) is None or extra.get("leitura_codex") != "app-server":
        return registros
    ultimo = extra.get("ultimo_item")
    if not ultimo:
        return []
    for i, registro in enumerate(registros):
        if registro["_id"] == ultimo:
            fim = i + 1
            if fim < len(registros) and registros[fim]["_id"] == registro["_turno"] + "/status":
                fim += 1
            return registros[:fim]
    return registros


def uma_linha(valor):
    return " ".join(str(valor or "").split())


def linha_de_ferramenta(item):
    tipo = item.get("type")
    nomes = N.T["ferramentas_codex"]
    alvo = ""
    if tipo == "commandExecution":
        nome, alvo = nomes[tipo], texto_do_comando(item.get("command"))
    elif tipo == "fileChange":
        nome = nomes[tipo]
        alvo = ", ".join(str(m.get("path")) for m in lista(item.get("changes")) if isinstance(m, dict) and m.get("path"))
    elif tipo in ("mcpToolCall", "dynamicToolCall"):
        espaco = item.get("server" if tipo == "mcpToolCall" else "namespace")
        nome = (f"{espaco}." if espaco else "") + str(item.get("tool") or "")
    elif tipo in ("collabAgentToolCall", "webSearch", "imageView"):
        campo = {"collabAgentToolCall": "tool", "webSearch": "query", "imageView": "path"}[tipo]
        nome, alvo = nomes[tipo], item.get(campo)
    elif tipo == "imageGeneration":
        nome = nomes[tipo]
    else:
        return None
    alvo = N.ocultar(uma_linha(alvo))[:N.LIMITE_DO_ALVO]
    return N.T["ferramenta"] + N.ocultar(uma_linha(nome)) + (" · " + alvo if alvo else "")


def texto_do_usuario(item):
    partes = []
    for bloco in lista(item.get("content")):
        if not isinstance(bloco, dict):
            continue
        tipo = bloco.get("type")
        if tipo == "text":
            texto = bloco.get("text") if isinstance(bloco.get("text"), str) else ""
            if texto.strip() and not texto.lstrip().startswith(INJETADOS):
                partes.append(texto)
        elif tipo in ("image", "localImage"):
            partes.append(N.T["imagem"])
        elif tipo in ("audio", "localAudio"):
            partes.append(N.T["audio"])
        elif tipo in ("mention", "skill"):
            nome = bloco.get("name") or os.path.basename(str(bloco.get("path") or "")) or "?"
            partes.append(N.T["arquivo" if tipo == "mention" else "skill"].format(nome=uma_linha(nome)))
    return "\n\n".join(partes)


def autor_e_texto(item, ctx):
    """(autor, texto) de 1 item, ou (None, "") quando ele não entra no documento 2 (R25)."""
    tipo = item.get("type")
    autores = N.T["autores"]
    if tipo == "userMessage":
        return autores["usuario"], texto_do_usuario(item)
    if tipo == "agentMessage":
        return ctx.autor, item.get("text") if isinstance(item.get("text"), str) else ""
    if tipo == "plan":
        return autores["plano"], item.get("text") if isinstance(item.get("text"), str) else ""
    if tipo in EXCLUIDOS:
        return None, ""
    linha = linha_de_ferramenta(item)
    return (ctx.autor, linha) if linha else (None, "")


def texto_da_situacao(registro):
    if registro["situacao"] == "interrupted":
        return N.T["interrupcao"]
    erro = N.ocultar(uma_linha(registro["erro"]))[:200]
    return N.T["falha_de_turno"].format(motivo=erro) + "." if erro else \
        N.T["falha_de_turno"].format(motivo="").rstrip(": ") + "."


def mensagens_da_copia(registros, ctx):
    """Itens seguidos do Codex no mesmo turno formam 1 mensagem; cada item do usuário e cada plano é 1 mensagem."""
    mensagens = []
    atual = None

    def fecha():
        nonlocal atual
        if atual:
            mensagens.append({"autor": atual["autor"], "texto": N.ocultar("\n\n".join(atual["partes"]).strip("\n")),
                              "hora": atual["hora"], "primeiro": atual["primeiro"], "ultimo": atual["ultimo"]})
        atual = None

    for r in registros:
        if "situacao" in r:
            fecha()
            mensagens.append({"autor": N.T["autores"]["evento"], "texto": texto_da_situacao(r), "hora": r["_hora"],
                              "primeiro": r["_id"], "ultimo": r["_id"]})
            continue
        autor, texto = autor_e_texto(r["item"], ctx)
        if autor is None or not texto.strip():
            continue
        if atual and (autor != ctx.autor or atual["autor"] != ctx.autor or atual["turno"] != r["_turno"]):
            fecha()
        if atual is None:
            atual = {"autor": autor, "partes": [], "hora": r["_hora"], "primeiro": r["_id"], "turno": r["_turno"]}
        atual["partes"].append(texto)
        atual["ultimo"] = r["_id"]
    fecha()
    return mensagens


# ---------------------------------------------------------------------------------------------------------------------
# Redator `codex exec` (Anexo D, R30, decisão C03 do openai 2.1.0).
# ---------------------------------------------------------------------------------------------------------------------
def opcoes_do_redator():
    opcoes = ["-c", 'web_search="disabled"',
              "-c", "project_doc_max_bytes=0", "-c", "memories.use_memories=false",
              "-c", "memories.generate_memories=false"]
    for recurso in DESLIGADOS:
        opcoes += ["--disable", recurso]
    return opcoes


def catalogo(exe, temporaria, pasta, extra):
    """Skills, configuração com camadas e servidores MCP que o redator veria, pelo app-server com as mesmas opções.
    O app-server não aceita `--ignore-rules` (openai 2.1.0) e roda fora da pasta temporária, que fica vazia."""
    try:
        with AppServer(exe, opcoes_do_redator() + extra, pasta) as servidor:
            skills = servidor.chamar("skills/list", {"cwds": [temporaria], "forceReload": True})
            config = servidor.chamar("config/read", {"cwd": temporaria, "includeLayers": True})
            situacoes = [s for pagina in servidor.paginas("mcpServerStatus/list", {}) for s in pagina]
    except ErroRpc as erro:
        raise N.Falha(N.T["motivo_catalogo"] + ": " + erro.motivo())
    except N.FormatoNaoReconhecido:
        raise N.Falha(N.T["motivo_catalogo"])
    linhas = skills.get("data")
    if not isinstance(linhas, list) or not linhas:
        raise N.Falha(N.T["motivo_catalogo"])
    lista_de_skills = []
    for linha in linhas:
        if not isinstance(linha, dict) or linha.get("errors") or not isinstance(linha.get("skills"), list):
            raise N.Falha(N.T["motivo_catalogo"])
        for skill in linha["skills"]:
            if not isinstance(skill, dict) or not isinstance(skill.get("path"), str) or \
                    type(skill.get("enabled")) is not bool:
                raise N.Falha(N.T["motivo_catalogo"])
            lista_de_skills.append(skill)
    if not isinstance(config.get("layers"), list) or not isinstance(config.get("config"), dict):
        raise N.Falha(N.T["motivo_catalogo"])
    return lista_de_skills, config, situacoes


def servidores_fora_do_usuario(config):
    """Servidores MCP das camadas que `--ignore-user-config` não tira."""
    nomes = set()
    for camada in config["layers"]:
        origem = camada.get("name") if isinstance(camada, dict) and isinstance(camada.get("name"), dict) else {}
        if origem.get("type") not in CAMADAS_DO_USUARIO:
            servidores = (camada.get("config") or {}).get("mcp_servers") if isinstance(camada, dict) else None
            nomes.update(servidores if isinstance(servidores, dict) else {})
    return nomes


def desligar_skills_e_mcp(exe, temporaria, pasta):
    """Opções `-c` que desligam cada skill e cada servidor MCP fora da camada do usuário, conferidas em uma 2ª
    leitura do catálogo. Se alguma continua ligada, a rodada falha sem chamar o modelo (C03 do openai 2.1.0)."""
    skills, config, _ = catalogo(exe, temporaria, pasta, [])
    caminhos = sorted({s["path"] for s in skills})
    servidores = servidores_fora_do_usuario(config)
    extra = ["-c", "skills.config=[" + ",".join("{path=" + json.dumps(c) + ",enabled=false}" for c in caminhos) + "]"]
    for nome in sorted(servidores):
        trecho = nome if re.fullmatch(r"[A-Za-z0-9_-]+", nome) else json.dumps(nome)
        extra += ["-c", f"mcp_servers.{trecho}.enabled=false"]
    skills, config, situacoes = catalogo(exe, temporaria, pasta, extra)
    if any(s["enabled"] for s in skills):
        raise N.Falha(N.T["motivo_skill_ativa"])
    servidores |= servidores_fora_do_usuario(config)
    efetivos = config["config"].get("mcp_servers") if isinstance(config["config"].get("mcp_servers"), dict) else {}
    ativos = [n for n in servidores if not isinstance(efetivos.get(n), dict) or efetivos[n].get("enabled") is not False]
    ativos += [s.get("name") for s in situacoes if isinstance(s, dict) and s.get("name") in servidores and
               (s.get("runtimeStatus") is not None or s.get("tools") or s.get("resources"))]
    if ativos:
        raise N.Falha(N.T["motivo_mcp_ativo"])
    return extra


def comando_do_redator(exe, modelo, esforco, instrucao, esquema, arquivos, temporaria):
    """O esquema e a resposta ficam fora da pasta temporária, que fica vazia (R31)."""
    temporaria = os.path.realpath(temporaria)
    extra = desligar_skills_e_mcp(exe, temporaria, arquivos)
    caminho_do_esquema = os.path.join(arquivos, "esquema.json")
    with open(caminho_do_esquema, "w", encoding="utf-8") as arquivo:
        json.dump(esquema, arquivo, ensure_ascii=False)
    return ([exe, "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
             "-s", "read-only", "-C", temporaria, "-m", modelo, "-c", f'model_reasoning_effort="{esforco}"'] +
            opcoes_do_redator() + extra +
            ["--json", "--output-schema", caminho_do_esquema, "-o", os.path.join(arquivos, "resposta.json"), "-"])


def ambiente_do_redator(ambiente):
    return dict(ambiente)


# A entrada vai ao redator como texto, e o tamanho dela e de cada trecho é o número de caracteres.
tamanho_da_entrada = tamanho_no_texto = len


def entrada_completa(entrada, instrucao, esquema):
    """`codex exec` não tem opção de instrução de sistema; ela vai no início da entrada, entre marcas."""
    return f"<instrucao>{instrucao}</instrucao>\n\n{entrada}"


def eventos_da_saida(saida):
    """1 evento JSON por linha. Só a quebra de linha separa os eventos: `splitlines` também quebraria em U+2028 e outros
    caracteres que o JSON deixa crus dentro de um texto."""
    eventos = []
    for linha in saida.split("\n"):
        try:
            valor = json.loads(linha)
        except ValueError:
            continue
        if isinstance(valor, dict):
            eventos.append(valor)
    return eventos


def mensagem_de_erro(eventos):
    """Mensagem do evento `turn.failed`, senão a do último evento `error`."""
    for evento in reversed(eventos):
        if evento.get("type") == "turn.failed" and isinstance(evento.get("error"), dict):
            if evento["error"].get("message"):
                return str(evento["error"]["message"])
    for evento in reversed(eventos):
        if evento.get("type") == "error" and evento.get("message"):
            return str(evento["message"])
    return ""


def tentativas_de_ferramenta(eventos):
    """Itens de ferramenta que os eventos de `--json` informam, contados 1 vez por identificador (Anexo E)."""
    vistos = set()
    for evento in eventos:
        item = evento.get("item") if isinstance(evento.get("item"), dict) else {}
        if str(evento.get("type", "")).startswith("item.") and item.get("type") in TIPOS_DE_FERRAMENTA_DO_REDATOR:
            vistos.add(item.get("id") or len(vistos))
    return len(vistos)


def modelos_dos_eventos(eventos, modelo):
    """Modelo e tokens de saída pelos eventos de `--json` (Anexo D). Os eventos conhecidos não trazem o modelo
    (revisões de 2026-12-08 e 2026-12-12): um evento com o campo `model` vale; sem ele, fica o modelo pedido, não
    informado. Os tokens de saída vêm do `usage` dos eventos `turn.completed`."""
    if not any(isinstance(e.get("model"), str) and e["model"] for e in eventos):
        return {modelo: N.T["nao_informado"]}
    # Os tokens de cada turno vão para o modelo informado antes do fim desse turno; o turno sem modelo informado fica
    # com o modelo pedido, não informado.
    modelos, atual, ultimo = {}, "", ""
    for evento in eventos:
        if isinstance(evento.get("model"), str) and evento["model"]:
            atual = evento["model"]
        if evento.get("type") != "turn.completed":
            continue
        uso = evento.get("usage") if isinstance(evento.get("usage"), dict) else {}
        tokens = uso.get("output_tokens")
        tokens = tokens if isinstance(tokens, int) and not isinstance(tokens, bool) else None
        if atual:
            N.somar_modelos(modelos, {atual: tokens})
        else:
            N.somar_modelos(modelos, {modelo: N.T["nao_informado"]})
        # O modelo vale para o turno em que foi informado: o turno seguinte sem modelo fica não informado.
        ultimo, atual = atual, ""
    return modelos or {atual or ultimo: None}


def interpretar_saida(codigo, saida, erro, arquivos, modelo):
    """A resposta vem do arquivo de `-o`, e o modelo, dos eventos de `--json`, quando algum o informa."""
    eventos = eventos_da_saida(saida)
    if codigo != 0 or any(e.get("type") == "turn.failed" for e in eventos):
        detalhes = [d for d in (mensagem_de_erro(eventos), N.cauda(erro)) if d]
        motivo = N.T["motivo_erro_redator"].format(codigo=codigo)
        if detalhes:
            motivo += ": " + N.detalhe_da_falha(" · ".join(detalhes))
        raise N.Falha(motivo)
    try:
        with open(os.path.join(arquivos, "resposta.json"), encoding="utf-8") as arquivo:
            resposta = json.loads(arquivo.read())
    except (OSError, ValueError):
        raise N.Falha(N.T["motivo_esquema"])
    if not isinstance(resposta, dict):
        raise N.Falha(N.T["motivo_esquema"])
    tentativas = tentativas_de_ferramenta(eventos) if any(e.get("type") == "turn.completed" for e in eventos) else ""
    return resposta, modelos_dos_eventos(eventos, modelo), tentativas
