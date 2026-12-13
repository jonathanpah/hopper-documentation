"""Adaptador do Grok Build: terminal (S3), pelo SQLite da sessão, e editor (S4), pelo JSONL de `transcript_path`, com o
banco da sessão do editor para o volume (C13). Redator `grok -p` com as proteções de C10 (Anexo D).
Os 2 históricos não têm hora por linha: a hora de cada registro é a da 1ª verificação que o leu (R28), pelas horas que
o núcleo guarda no estado (`horas_lidas`).
"""
import json
import os
import re
import sqlite3
import urllib.parse
from pathlib import Path

import hopper_documentation as N

MARCAS_COM_CONTEUDO = re.compile(
    r"<(system[-_]reminder|timestamp|image_files|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</\1>", re.S)
MARCAS_SEM_CONTEUDO = re.compile(r"</?(?:user_query|USER_REQUEST)>")
IMAGE_FILES = re.compile(r"<image_files>(.*?)(?:</image_files>|\Z)", re.S)
ITEM_DE_IMAGEM = re.compile(r"\s*\d+\.\s+\S")
IMAGEM_DO_EDITOR = "[Image]"
RESUMO = "[Previous conversation summary]"
INTERROMPIDA = "composer_abort_controller_aborted"
PAPEIS_DO_VOLUME = ("user", "assistant", "tool")

# Redator (Anexo D): ferramentas tiradas pelo nome que o serviço usa e pelo identificador da chamada, conferidas com o
# grok 2.0.16.
NOMES_DO_SERVICO = ("Shell,Execute,StrReplace,Delete,Write,Read,Grep,Glob,AskQuestion,GetDynamicTools,CallDynamicTool,"
                    "SendToCall,SendToAgent,CreateGoal,EditNotebook,FetchMcpResource,GenerateImage,GenerateVideo,"
                    "ReadLints,SendFeedback,SwitchMode,Task,UpdateGoal,XSearch,GetMcpTools,CallMcpTool")
IDENTIFICADORES = ("shell_tool_call,read_tool_call,edit_tool_call,mcp_tool_call,grep_tool_call,glob_tool_call,"
                   "ls_tool_call,delete_tool_call,sem_search_tool_call,read_lints_tool_call,web_search_tool_call,"
                   "web_fetch_tool_call,update_todos_tool_call,connect_scm_tool_call,send_to_agent_tool_call")
REGRAS_DENY = ("Read", "Write", "Edit", "Bash", "Grep", "WebFetch", "MCPTool")
VARIAVEIS_DESLIGADAS = ("GROK_VOICE_MODE", "GROK_WORKFLOWS", "GROK_BACKEND_SEARCH", "GROK_SEND_FEEDBACK_TOOL",
                        "GROK_LSP_TOOLS", "GROK_MANAGED_MCP_GATEWAY_TOOLS_ENABLED")
CAMPO_DO_TEXTO = "result"
FIM_DO_OBJETO = re.compile(r"[\s}\]]*")
# Recusa do usuário no resultado de uma chamada (C09). Nenhuma recusa real do Grok Build foi capturada; as palavras vêm
# do texto do Codex (`aborted by user`).
RECUSA = re.compile(r"\b(?:rejected|declined|denied|aborted)\b.{0,40}\buser\b|\buser\b.{0,40}\b(?:rejected|declined|denied|aborted)\b",
                    re.I | re.S)




def editor(ident_ou_ctx):
    superficie = ident_ou_ctx["superficie"] if isinstance(ident_ou_ctx, dict) else ident_ou_ctx.superficie
    return superficie == "grok-build-editor"


# ---------------------------------------------------------------------------------------------------------------------
# Texto do usuário e linhas de ferramenta, comuns aos 2 leitores (Anexo B, regras de cópia).
# ---------------------------------------------------------------------------------------------------------------------
def imagens_de_image_files(texto):
    """Cada arquivo listado em um bloco `<image_files>` é 1 imagem, como em dev/aceite/volume.py: o bloco traz 1 frase
    antes e 1 depois da lista, e só as linhas numeradas ("1. <caminho>") são arquivos."""
    return sum(1 for corpo in IMAGE_FILES.findall(texto) for linha in corpo.splitlines() if ITEM_DE_IMAGEM.match(linha))


def limpar_texto_do_usuario(texto):
    """(texto, imagens) sem as marcas que a ferramenta acrescenta. No editor, as linhas `[Image]` do início são as
    imagens anexadas, listadas também em `<image_files>`."""
    imagens = imagens_de_image_files(texto)
    linhas = texto.split("\n")
    marcadas = 0
    while linhas and linhas[0].strip() == IMAGEM_DO_EDITOR:
        linhas.pop(0)
        marcadas += 1
    texto = MARCAS_SEM_CONTEUDO.sub("", MARCAS_COM_CONTEUDO.sub("", "\n".join(linhas)))
    return texto.strip(), imagens or marcadas


def texto_do_usuario(conteudo):
    """Texto de 1 mensagem do usuário, com o texto fixo de imagem anexada depois do texto, ou "" quando ela não entra no
    documento 2 (resumo de compactação, R25). No terminal, cada bloco `image` é 1 imagem, e `<image_files>` só lista
    as mesmas imagens; no editor, que não tem o bloco, valem `<image_files>` e `[Image]`."""
    partes, blocos_de_imagem, listadas = [], 0, 0
    blocos = [{"type": "text", "text": conteudo}] if isinstance(conteudo, str) else conteudo
    for bloco in blocos if isinstance(blocos, list) else []:
        if not isinstance(bloco, dict):
            continue
        if bloco.get("type") == "text" and isinstance(bloco.get("text"), str):
            texto, achadas = limpar_texto_do_usuario(bloco["text"])
            if texto.startswith(RESUMO):
                return ""
            listadas += achadas
            if texto:
                partes.append(texto)
        elif bloco.get("type") == "image":
            blocos_de_imagem += 1
    return "\n\n".join(partes + [N.T["imagem"]] * (blocos_de_imagem or listadas))


def linha_de_ferramenta(nome, entrada):
    alvo = N.alvo_da_ferramenta(entrada)
    nome = " ".join(str(nome or "?").split())
    return f"{N.T['ferramenta']}{nome} · {alvo}" if alvo else f"{N.T['ferramenta']}{nome}"


def comando_da_entrada(entrada):
    if isinstance(entrada, str):
        try:
            entrada = json.loads(entrada)
        except ValueError:
            return ""
    comando = entrada.get("command") if isinstance(entrada, dict) else None
    if isinstance(comando, list):
        # A lista de argumentos vai ao pedido como lista (C09).
        return [str(c) for c in comando]
    return comando if isinstance(comando, str) else ""


def hora_lida(horas, posicao):
    """Hora da 1ª verificação que leu a linha até `posicao` (R28), ou None quando nenhuma verificação a leu."""
    for ate, hora in horas if isinstance(horas, list) else []:
        if isinstance(ate, int) and posicao <= ate and isinstance(hora, str):
            return hora
    return None


def horas_da_copia(ctx, registros):
    """Completa as horas dos registros que nenhuma verificação leu com a hora desta cópia, e anota o fato no registro
    de rodadas (R28; por exemplo, a cópia de `pedido --conversa` de uma conversa cujos gatilhos não rodaram)."""
    if any(r["_hora_lida"] is None for r in registros):
        agora = N.iso(N.agora())
        for r in registros:
            if r["_hora_lida"] is None:
                r["_hora_lida"] = agora
        if N.T["motivo_hora_da_copia"] not in ctx.observacoes:
            ctx.observacoes.append(N.T["motivo_hora_da_copia"])
    return registros


def novas_mensagens():
    """Acumulador das mensagens da cópia: os textos e as linhas de ferramenta seguidos do Grok formam 1 mensagem."""
    mensagens = []
    atual = {}

    def fecha():
        if atual.get("partes"):
            mensagens.append({"autor": atual["autor"], "texto": N.ocultar("\n\n".join(atual["partes"])),
                              "hora": atual["hora"], "primeiro": atual["primeiro"], "ultimo": atual["ultimo"]})
        atual.clear()

    def acrescenta(autor, registro, partes):
        if not partes:
            return
        if not atual:
            atual.update({"autor": autor, "partes": [], "hora": registro["_hora"] or registro["_hora_lida"],
                          "primeiro": registro["_id"]})
        atual["partes"].extend(partes)
        atual["ultimo"] = registro["_id"]

    def sozinha(autor, registro, texto):
        fecha()
        mensagens.append({"autor": autor, "texto": N.ocultar(texto), "hora": registro["_hora"] or registro["_hora_lida"],
                          "primeiro": registro["_id"], "ultimo": registro["_id"]})

    return mensagens, fecha, acrescenta, sozinha


# ---------------------------------------------------------------------------------------------------------------------
# Terminal (S3): SQLite da sessão, aberto só para leitura (C13).
# ---------------------------------------------------------------------------------------------------------------------
TEMPO_DA_TRAVA = 5


def erro_do_sqlite(erro):
    """Banco travado por outro processo (o Grok Build gravando) não é formato desconhecido: nada avança, e a verificação
    seguinte lê de novo. Os demais erros do SQLite são formato não reconhecido (C13)."""
    texto = str(erro).lower()
    if isinstance(erro, sqlite3.OperationalError) and ("locked" in texto or "busy" in texto):
        return N.HistoricoOcupado(str(erro))
    return N.FormatoNaoReconhecido()


def abrir_sqlite(caminho):
    if not caminho or not os.path.isfile(caminho):
        raise N.HistoricoNaoEncontrado()
    try:
        banco = sqlite3.connect(f"file:{urllib.parse.quote(os.path.abspath(caminho))}?mode=ro", uri=True,
                                timeout=TEMPO_DA_TRAVA)
        colunas = {linha[1] for linha in banco.execute("PRAGMA table_info(cursorDiskKV)")}
    except sqlite3.Error as erro:
        raise erro_do_sqlite(erro)
    if not {"key", "value"} <= colunas:
        banco.close()
        raise N.FormatoNaoReconhecido()
    return banco


def linhas_sqlite(caminho, desde=0):
    """(mensagens, último rowid, rowid de partida): as linhas de cursorDiskKV depois de `desde`, em ordem. Só as linhas
    que são objeto JSON com `role` são mensagens; as demais (blobs binários) ficam de fora, como em dev/aceite/volume.py.
    Um banco cujo maior rowid é menor que `desde` foi refeito, e a leitura recomeça do início (caso de borda de R09)."""
    banco = abrir_sqlite(caminho)
    mensagens, objetos, novas = [], 0, 0
    try:
        maior = banco.execute("SELECT max(rowid) FROM cursorDiskKV").fetchone()[0] or 0
        desde = desde if 0 <= desde <= maior else 0
        ultimo = desde
        for rowid, valor in banco.execute("SELECT rowid, value FROM cursorDiskKV WHERE rowid > ? ORDER BY rowid",
                                          (desde,)):
            ultimo = max(ultimo, rowid)
            novas += 1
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
            if isinstance(mensagem, dict):
                objetos += 1
                if "role" in mensagem:
                    mensagens.append((rowid, mensagem))
        # Linhas novas sem nenhuma mensagem, em um banco que também não tem mensagem antes delas: as mensagens mudaram
        # de forma (binárias, por exemplo), e a verificação não pode avançar a posição em silêncio (C13).
        if novas and not mensagens and not tem_mensagem(banco):
            raise N.FormatoNaoReconhecido()
    except sqlite3.Error as erro:
        raise erro_do_sqlite(erro)
    finally:
        banco.close()
    if objetos and not mensagens:
        raise N.FormatoNaoReconhecido()
    return mensagens, ultimo, desde


def ultimo_rowid(caminho):
    banco = abrir_sqlite(caminho)
    try:
        return banco.execute("SELECT max(rowid) FROM cursorDiskKV").fetchone()[0] or 0
    except sqlite3.Error as erro:
        raise erro_do_sqlite(erro)
    finally:
        banco.close()


def tem_mensagem(banco):
    for (valor,) in banco.execute("SELECT value FROM cursorDiskKV"):
        if isinstance(valor, bytes):
            try:
                valor = valor.decode("utf-8")
            except UnicodeDecodeError:
                continue
        if isinstance(valor, str) and valor.startswith("{"):
            try:
                mensagem = json.loads(valor)
            except ValueError:
                continue
            if isinstance(mensagem, dict) and "role" in mensagem:
                return True
    return False


def contexto_da_ferramenta(mensagem):
    """A mensagem de papel user com o contexto que a ferramenta acrescenta antes da 1ª mensagem (R25)."""
    opcoes = mensagem.get("providerOptions") if isinstance(mensagem.get("providerOptions"), dict) else {}
    cursor = opcoes.get("cursor") if isinstance(opcoes.get("cursor"), dict) else {}
    return "requestContextCompleteness" in cursor


def contar_terminal(mensagem, c):
    """Volume de 1 mensagem do SQLite, igual a dev/aceite/volume.py (linha de S3 do Anexo B, B6)."""
    if mensagem.get("role") not in PAPEIS_DO_VOLUME:
        return
    conteudo = mensagem.get("content")
    if isinstance(conteudo, str):
        c.texto(conteudo)
        return
    for bloco in conteudo if isinstance(conteudo, list) else []:
        if not isinstance(bloco, dict):
            continue
        tipo = bloco.get("type")
        if tipo in ("text", "reasoning"):
            c.texto(bloco.get("text"))
        elif tipo == "tool-call":
            c.chamada(bloco.get("toolName"), bloco.get("args", bloco.get("input")))
        elif tipo == "tool-result":
            c.resultado(bloco.get("result", bloco.get("output")))
            # A imagem lida por uma ferramenta só aparece em `experimental_content`, cujo texto repete `result`.
            for item in bloco.get("experimental_content") or []:
                if isinstance(item, dict) and item.get("type") == "image":
                    c.imagens += 1
        elif tipo == "image":
            c.imagens += 1
        else:
            c.desconhecido(bloco)


def pedidos_do_terminal(mensagem):
    """(id da chamada, código) de cada chamada de comando com o pedido (C09)."""
    if mensagem.get("role") != "assistant" or not isinstance(mensagem.get("content"), list):
        return []
    pedidos = []
    for bloco in mensagem["content"]:
        if isinstance(bloco, dict) and bloco.get("type") == "tool-call":
            codigo = N.codigo_do_pedido(comando_da_entrada(bloco.get("args", bloco.get("input"))))
            if codigo is not None:
                pedidos.append((N.impressao_da_chamada(bloco.get("toolCallId")), codigo))
    return pedidos


def recusas_do_terminal(mensagem):
    """Ids das chamadas cujo resultado traz a recusa do usuário, com `isError` (C09)."""
    if mensagem.get("role") != "tool" or not isinstance(mensagem.get("content"), list):
        return set()
    opcoes = mensagem.get("providerOptions") if isinstance(mensagem.get("providerOptions"), dict) else {}
    cursor = opcoes.get("cursor") if isinstance(opcoes.get("cursor"), dict) else {}
    alto = cursor.get("highLevelToolCallResult") if isinstance(cursor.get("highLevelToolCallResult"), dict) else {}
    recusas = set()
    for bloco in mensagem["content"]:
        if not isinstance(bloco, dict) or bloco.get("type") != "tool-result":
            continue
        erro = alto.get("isError") is True or bloco.get("isError") is True
        texto = json.dumps([bloco.get("result", bloco.get("output")), alto.get("output"), alto.get("rawErrorMessages")],
                           ensure_ascii=False)
        if erro and RECUSA.search(texto):
            recusas.add(N.impressao_da_chamada(bloco.get("toolCallId")))
    return recusas


def usuario_real(mensagem):
    return mensagem.get("role") == "user" and not contexto_da_ferramenta(mensagem) and \
        bool(texto_do_usuario(mensagem.get("content")))


def volume_do_sqlite(caminho, desde):
    mensagens, ultimo, desde = linhas_sqlite(caminho, desde)
    c = N.Contagem()
    for _, mensagem in mensagens:
        contar_terminal(mensagem, c)
    return mensagens, ultimo, desde, c


def leitura_tardia(usuarios, recomecou):
    """Mais de 1 mensagem do usuário na parte nova: as linhas foram lidas depois do turno delas (R28). Uma leitura que
    recomeçou do início, porque o histórico foi refeito, não é turno perdido."""
    return N.T["motivo_leitura_tardia"] if usuarios > 1 and not recomecou else ""


def ler_terminal(ident, posicao, estado):
    posicao = posicao if isinstance(posicao, int) else 0
    mensagens, ultimo, desde, c = volume_do_sqlite(ident.get("historico") or "", posicao)
    chamadas = [pedido for _, mensagem in mensagens for pedido in pedidos_do_terminal(mensagem)]
    recusadas = set().union(*[recusas_do_terminal(mensagem) for _, mensagem in mensagens])
    aceitas = [[chamada, codigo] for chamada, codigo in chamadas if chamada is None or chamada not in recusadas]
    usuarios = sum(1 for _, mensagem in mensagens if usuario_real(mensagem))
    return {"posicao": ultimo, "linhas": len(mensagens), "caracteres": c.caracteres, "imagens": c.imagens,
            "pedidos": [codigo for _, codigo in aceitas], "chamadas": aceitas,
            "recusados": sorted(r for r in recusadas if r), "projeto": "", "hora_desde": desde, "hora_ate": ultimo,
            "motivo": leitura_tardia(usuarios, desde != posicao)}


def registros_do_terminal(ctx):
    mensagens, _, _ = linhas_sqlite(ctx.historico, 0)
    limite = N.limite_da_copia(ctx)
    if limite is not None:
        # A cópia de uma rodada para na linha que a rodada mediu (C06).
        mensagens = [(rowid, mensagem) for rowid, mensagem in mensagens if rowid <= limite]
    horas = ctx.estado.get("horas_lidas")
    return horas_da_copia(ctx, [{"_id": str(rowid), "_hora": None, "_hora_lida": hora_lida(horas, rowid),
                                 "mensagem": mensagem} for rowid, mensagem in mensagens])


def partes_do_grok(conteudo, tipo_de_chamada, campo_do_nome, entrada_da_chamada):
    """Textos e linhas de ferramenta de 1 mensagem do Grok; o raciocínio (`reasoning`) fica fora."""
    if isinstance(conteudo, str):
        return [conteudo.strip()] if conteudo.strip() else []
    partes = []
    for bloco in conteudo if isinstance(conteudo, list) else []:
        if not isinstance(bloco, dict):
            continue
        if bloco.get("type") == "text" and isinstance(bloco.get("text"), str) and bloco["text"].strip():
            partes.append(bloco["text"].strip())
        elif bloco.get("type") == tipo_de_chamada:
            partes.append(linha_de_ferramenta(bloco.get(campo_do_nome), entrada_da_chamada(bloco)))
    return partes


def mensagens_do_terminal(registros, ctx):
    """Mensagens do SQLite: cada mensagem do usuário é 1 mensagem; as do Grok seguidas formam 1 mensagem, e os
    resultados de ferramenta (papel `tool`) no meio não a interrompem. O raciocínio fica fora (Anexo B)."""
    mensagens, fecha, acrescenta, sozinha = novas_mensagens()
    for r in registros:
        mensagem = r["mensagem"]
        papel = mensagem.get("role")
        if papel == "user":
            if contexto_da_ferramenta(mensagem):
                continue
            texto = texto_do_usuario(mensagem.get("content"))
            if texto:
                sozinha(N.T["autores"]["usuario"], r, texto)
        elif papel == "assistant":
            acrescenta(ctx.autor, r, partes_do_grok(mensagem.get("content"), "tool-call", "toolName",
                                                    lambda b: b.get("args", b.get("input"))))
    fecha()
    return mensagens


# ---------------------------------------------------------------------------------------------------------------------
# Editor (S4): JSONL de `transcript_path` para o pedido, a hora e a cópia; banco da sessão para o volume (C13).
# ---------------------------------------------------------------------------------------------------------------------
def banco_do_editor(conversa):
    return str(Path.home() / ".grok" / "agent-host-daemon" / "sessions" / conversa / "session.sqlite")


def posicoes(posicao):
    """(bytes lidos do JSONL, último rowid lido do banco ou None). Uma posição inteira é a do JSONL."""
    if isinstance(posicao, dict):
        jsonl, banco = posicao.get("jsonl"), posicao.get("banco")
        return (jsonl if isinstance(jsonl, int) else 0), (banco if isinstance(banco, int) else None)
    return (posicao if isinstance(posicao, int) else 0), None


def formato_do_editor(registro):
    return isinstance(registro, dict) and (("role" in registro and isinstance(registro.get("message"), dict))
                                           or registro.get("type") == "turn_ended")


def conteudo_do_editor(registro):
    mensagem = registro.get("message") if isinstance(registro.get("message"), dict) else {}
    return mensagem.get("content")


def contar_editor(registro, c):
    """Volume de 1 linha do JSONL, igual a dev/aceite/volume.py (linha de S4 do Anexo B, B6, sem o banco). Um bloco de tipo
    desconhecido conta como texto (caso de borda de R09)."""
    if registro.get("role") not in ("user", "assistant"):
        return
    conteudo = conteudo_do_editor(registro)
    if isinstance(conteudo, str):
        c.texto(conteudo)
        c.imagens += imagens_de_image_files(conteudo)
        return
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
            c.desconhecido(bloco)


def pedidos_do_editor(registro):
    if registro.get("role") != "assistant" or not isinstance(conteudo_do_editor(registro), list):
        return []
    pedidos = []
    for bloco in conteudo_do_editor(registro):
        if isinstance(bloco, dict) and bloco.get("type") == "tool_use":
            codigo = N.codigo_do_pedido(comando_da_entrada(bloco.get("input")))
            if codigo is not None:
                pedidos.append(codigo)
    return pedidos


def ler_editor(ident, posicao, estado):
    jsonl, banco = posicoes(posicao)
    # A fonte do volume é escolhida na 1ª leitura da conversa e não volta: o banco, quando ele existe; senão o JSONL. Se
    # o banco faltar em alguma leitura, o volume passa para o JSONL daí em diante. As 2 fontes não têm um ponto comum,
    # e voltar para o banco perderia ou repetiria linhas (C13).
    so_jsonl = isinstance(posicao, dict) and posicao.get("fonte") == "jsonl"
    leitor = N.LeitorJsonl(ident.get("historico") or "", jsonl, estado.get("impressao"))
    c = N.Contagem()
    pedidos, usuarios, primeiro = [], 0, True
    for registro in leitor.registros():
        if primeiro and not formato_do_editor(registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if not isinstance(registro, dict):
            continue
        contar_editor(registro, c)
        pedidos.extend(pedidos_do_editor(registro))
        if registro.get("role") == "user" and texto_do_usuario(conteudo_do_editor(registro)):
            usuarios += 1
    if leitor.sem_json():
        raise N.FormatoNaoReconhecido()
    caminho = banco_do_editor(ident["conversa"])
    ocupado = False
    contado_ate = posicao.get("contado") if isinstance(posicao, dict) else None
    if contado_ate is None and banco:
        # A posição gravada até a 3.3.2 não tem `contado`: o banco já contou o que o JSONL tinha até ela.
        contado_ate = jsonl
    if not so_jsonl and (not os.path.isfile(caminho) or (banco is None and jsonl > 0)):
        so_jsonl = True
        contado = 0 if banco == 0 and contado_ate is None else contado_ate
        if isinstance(contado, int) and not isinstance(contado, bool) and 0 <= contado < jsonl:
            # O banco ficou travado em leituras anteriores e sumiu antes de contar: o volume do que o JSONL recebeu
            # desde a última contagem pelo banco entra agora.
            c = N.Contagem()
            for registro in N.LeitorJsonl(ident.get("historico") or "", contado, fim=leitor.posicao).registros():
                if isinstance(registro, dict):
                    contar_editor(registro, c)
    if so_jsonl:
        banco = None
    else:
        try:
            _, banco, _, c = volume_do_sqlite(caminho, banco or 0)
            contado_ate = leitor.posicao
        except N.HistoricoOcupado:
            # O banco serve só para o volume (C13). Travado, o volume dele fica para a verificação seguinte, que lê
            # desde a mesma posição; o pedido e a posição do JSONL seguem, e o fato vai para o motivo.
            ocupado = True
            banco = banco or 0
            c = N.Contagem()
    posicao_nova = {"jsonl": leitor.posicao, "banco": banco}
    if so_jsonl:
        posicao_nova["fonte"] = "jsonl"
    elif contado_ate is not None:
        # Até onde o JSONL já teve o volume contado pelo banco, para a troca de fonte não perder o que veio depois.
        posicao_nova["contado"] = contado_ate
    return {"posicao": posicao_nova, "linhas": leitor.linhas,
            "caracteres": c.caracteres, "imagens": c.imagens, "pedidos": pedidos, "projeto": "",
            "hora_desde": leitor.inicio, "hora_ate": leitor.posicao, "extra": {"impressao": leitor.impressao()},
            "motivo": N.juntar_motivos(leitura_tardia(usuarios, leitor.inicio != jsonl),
                                       N.T["motivo_ocupado"] if ocupado else "", leitor.aviso())}


def registros_do_editor(ctx):
    """1 registro por linha do JSONL, com o identificador `L<número da linha>` (C11)."""
    leitor = N.LeitorJsonl(ctx.historico, 0, fim=N.limite_da_copia(ctx, "jsonl"))
    horas = ctx.estado.get("horas_lidas")
    registros, primeiro = [], True
    for registro in leitor.registros():
        if primeiro and not formato_do_editor(registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if isinstance(registro, dict):
            registros.append({"_id": f"L{leitor.linhas}", "_hora": None,
                              "_hora_lida": hora_lida(horas, leitor.posicao), "linha": registro})
    if leitor.sem_json():
        raise N.FormatoNaoReconhecido()
    return horas_da_copia(ctx, registros)


def mensagens_do_editor(registros, ctx):
    """Como no terminal, com a linha `turn_ended`: ela fecha a mensagem do Grok e não vira mensagem, salvo a
    interrupção pelo usuário (`composer_abort_controller_aborted`), que vira 1 mensagem Evento (R24, caso de borda)."""
    mensagens, fecha, acrescenta, sozinha = novas_mensagens()
    for r in registros:
        linha = r["linha"]
        if linha.get("type") == "turn_ended":
            fecha()
            if linha.get("status") == "error" and linha.get("error") == INTERROMPIDA:
                sozinha(N.T["autores"]["evento"], r, N.T["interrupcao"])
        elif linha.get("role") == "user":
            texto = texto_do_usuario(conteudo_do_editor(linha))
            if texto:
                sozinha(N.T["autores"]["usuario"], r, texto)
        elif linha.get("role") == "assistant":
            acrescenta(ctx.autor, r, partes_do_grok(conteudo_do_editor(linha), "tool_use", "name", lambda b: b.get("input")))
    fecha()
    return mensagens


# ---------------------------------------------------------------------------------------------------------------------
# Interface do núcleo.
# ---------------------------------------------------------------------------------------------------------------------
def ler(ident, posicao, estado):
    return ler_editor(ident, posicao, estado) if editor(ident) else ler_terminal(ident, posicao, estado)


def registros_da_copia(ctx):
    return registros_do_editor(ctx) if editor(ctx) else registros_do_terminal(ctx)


def mensagens_da_copia(registros, ctx):
    return mensagens_do_editor(registros, ctx) if editor(ctx) else mensagens_do_terminal(registros, ctx)


# ---------------------------------------------------------------------------------------------------------------------
# Redator `grok -p` (Anexo D, C10, J12).
# ---------------------------------------------------------------------------------------------------------------------
def comando_do_redator(exe, modelo, esforco, instrucao, esquema, arquivos, temporaria):
    """A instrução e o esquema vão na entrada (Anexo D): a instrução de sistema não valeu na prova 2."""
    argv = [exe, "-p", "-m", modelo, "--effort", esforco, "--disable-web-search", "--no-subagents",
            "--output-format", "json", "--tools", "", "--disallowed-tools", NOMES_DO_SERVICO,
            "--disallowed-tools", IDENTIFICADORES]
    for regra in REGRAS_DENY:
        argv += ["--deny", regra]
    return argv + ["--permission-mode", "dontAsk"]


def ambiente_do_redator(ambiente):
    saida = dict(ambiente)
    for nome in VARIAVEIS_DESLIGADAS:
        saida[nome] = "0"
    return saida


# A entrada vai ao redator como texto, e o tamanho dela e de cada trecho é o número de caracteres.
tamanho_da_entrada = tamanho_no_texto = len


def entrada_completa(entrada, instrucao, esquema):
    return (f"<instrucao>{instrucao}</instrucao>\n\n<esquema>{json.dumps(esquema, ensure_ascii=False)}</esquema>\n\n"
            f"{entrada}\n\n{N.T['responda']}")


def envelope_da_saida(saida):
    """O envelope JSON de `--output-format json`: a última linha que é objeto JSON, senão a saída inteira."""
    # Só a quebra de linha separa as linhas: `splitlines` também quebraria em U+2028 dentro de um texto do JSON.
    for linha in reversed(saida.strip().split("\n")):
        try:
            valor = json.loads(linha)
        except ValueError:
            continue
        if isinstance(valor, dict):
            return valor
    try:
        valor = json.loads(saida)
    except ValueError:
        return None
    return valor if isinstance(valor, dict) else None


def objeto_do_texto(texto):
    """O objeto JSON que abre o texto da resposta. Depois dele, só espaços e chaves ou colchetes de fechamento soltos
    (revisão de 2026-12-09); prosa antes ou outro texto depois recusam a resposta."""
    if not isinstance(texto, str) or not texto.lstrip().startswith("{"):
        return None
    inicio = len(texto) - len(texto.lstrip())
    try:
        valor, fim = json.JSONDecoder().raw_decode(texto, inicio)
    except ValueError:
        return None
    if not isinstance(valor, dict) or FIM_DO_OBJETO.fullmatch(texto, fim) is None:
        return None
    return valor


def interpretar_saida(codigo, saida, erro, arquivos, modelo):
    """Resposta no campo `result` do envelope, o nome que o `grok -p` usa. Os modelos vêm de
    `modelUsage`. A saída do `grok` 2.0.17 não informa as tentativas de ferramenta."""
    envelope = envelope_da_saida(saida)
    falhou = envelope is not None and (envelope.get("type") == "error" or envelope.get("is_error") is True)
    if codigo != 0 or falhou:
        detalhes = []
        if envelope is not None and falhou:
            detalhes += [str(envelope[c]) for c in ("message", CAMPO_DO_TEXTO) if envelope.get(c)]
        if erro.strip():
            detalhes.append(N.cauda(erro))
        motivo = N.T["motivo_erro_redator"].format(codigo=codigo)
        if detalhes:
            motivo += ": " + N.detalhe_da_falha(" · ".join(detalhes))
        raise N.Falha(motivo)
    resposta = objeto_do_texto(envelope.get(CAMPO_DO_TEXTO)) if envelope is not None else None
    if resposta is None:
        raise N.Falha(N.T["motivo_esquema"])
    modelos = {}
    uso = envelope.get("modelUsage")
    for nome, valor in (uso.items() if isinstance(uso, dict) else []):
        tokens = valor.get("outputTokens") if isinstance(valor, dict) else None
        try:
            modelos[nome] = int(tokens)
        except (TypeError, ValueError):
            modelos[nome] = None
    return resposta, modelos or {modelo: N.T["nao_informado"]}, ""
