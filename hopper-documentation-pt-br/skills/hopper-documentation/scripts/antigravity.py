"""Adaptador do Antigravity (S5): lê o `transcript_full.jsonl` de `transcriptPath` (C13), copia as mensagens (Anexo B)
e chama o redator `agy` (Anexo D, com a revisão de U1, item 6, em execucao/decisoes.md)."""
import json
import re

N = None

TIPOS_DE_MENSAGEM = ("USER_INPUT", "PLANNER_RESPONSE", "GENERIC")
MARCAS_COM_CONTEUDO = re.compile(
    r"<(system[-_]reminder|timestamp|image_files|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</\1>", re.S)
MARCAS_SEM_CONTEUDO = re.compile(r"</?(?:user_query|USER_REQUEST)>")
# Campo da entrada de uma chamada de comando, como `run_command` (caso B1 de S5).
CAMPO_DO_COMANDO = "CommandLine"
# Texto de recusa no resultado de uma chamada. Inferido do Codex (`aborted by user`), sem recusa capturada no
# Antigravity; U9 confere com o Antigravity real (decisão de U7 em execucao/decisoes.md).
RECUSA = re.compile(r"\b(?:rejected|declined|denied|aborted|canceled|cancelled)\b.{0,40}\buser\b"
                    r"|\buser\b.{0,40}\b(?:rejected|declined|denied|aborted|canceled|cancelled)\b", re.I | re.S)
# Regras do redator (Anexo D, prova 2): nenhuma ferramenta de leitura, gravação, comando, MCP ou rede.
REGRAS_DO_REDATOR = {"permissions": {"deny": ["read_file(*)", "write_file(*)", "command(*)", "mcp(*)",
                                              "read_url(*)", "execute_url(*)"]}}
SUCESSO = "SUCCESS"


def configurar(nucleo):
    global N
    N = nucleo


# ---------------------------------------------------------------------------------------------------------------------
# Leitura: volume, pedidos e formato (C06, C09, C13, R09, R14, R17).
# ---------------------------------------------------------------------------------------------------------------------
def formato_reconhecido(registro):
    """C13: o 1º registro novo é um objeto com `type` em texto e `step_index` inteiro."""
    return (isinstance(registro, dict) and isinstance(registro.get("type"), str)
            and isinstance(registro.get("step_index"), int))


def contar(registro, c):
    """Volume de 1 linha, igual a aceite/volume.py (Anexo B, B6, linha de S5 e S6). Um campo em forma desconhecida
    conta como texto (caso de borda de R09)."""
    tipo = registro.get("type")
    if tipo not in TIPOS_DE_MENSAGEM:
        return
    campos = ["content", "thinking"] if tipo == "PLANNER_RESPONSE" else ["content"]
    for campo in campos:
        valor = registro.get(campo)
        if isinstance(valor, str):
            c.texto(valor)
        elif valor is not None:
            c.desconhecido(valor)
    if tipo == "PLANNER_RESPONSE":
        for chamada in chamadas(registro):
            c.chamada(chamada.get("name"), chamada.get("args"))
    midia = registro.get("media")
    c.imagens += len(midia) if isinstance(midia, list) else 0


def chamadas(registro):
    lista = registro.get("tool_calls")
    return [ch for ch in lista if isinstance(ch, dict)] if isinstance(lista, list) else []


def comando_da_chamada(chamada):
    entrada = chamada.get("args")
    if isinstance(entrada, str):
        try:
            entrada = json.loads(entrada)
        except ValueError:
            return ""
    comando = entrada.get(CAMPO_DO_COMANDO) if isinstance(entrada, dict) else None
    return comando if isinstance(comando, str) else ""


def recusado(registro):
    """O resultado (linha GENERIC) traz a recusa do usuário (C09)."""
    conteudo = registro.get("content")
    texto = conteudo if isinstance(conteudo, str) else json.dumps(conteudo, ensure_ascii=False)
    return bool(RECUSA.search(texto))


def pedidos_da_parte(registros):
    """Pedidos de C09 nas chamadas de comando das linhas PLANNER_RESPONSE. As chamadas de uma linha não contam quando
    algum resultado que vem logo depois dela, antes da próxima linha de outro tipo, traz a recusa do usuário."""
    pedidos, atuais = [], []

    def fecha(recusa):
        if not recusa:
            pedidos.extend(atuais)
        atuais.clear()

    recusa = False
    for registro in registros:
        tipo = registro.get("type")
        if tipo == "GENERIC":
            recusa = recusa or recusado(registro)
            continue
        fecha(recusa)
        recusa = False
        if tipo == "PLANNER_RESPONSE":
            for chamada in chamadas(registro):
                codigo = N.codigo_do_pedido(comando_da_chamada(chamada))
                if codigo is not None:
                    atuais.append(codigo)
    fecha(recusa)
    return pedidos


def ler(ident, posicao, estado):
    """Parte nova do histórico depois da posição em bytes (C06): volume e pedidos."""
    leitor = N.LeitorJsonl(ident.get("historico") or "", posicao)
    c = N.Contagem()
    registros, primeiro, conhecidos = [], True, 0
    for registro in leitor.registros():
        if primeiro and not formato_reconhecido(registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if not isinstance(registro, dict):
            continue
        conhecidos += registro.get("type") in TIPOS_DE_MENSAGEM
        contar(registro, c)
        registros.append(registro)
    if leitor.sem_json() or (registros and not conhecidos):
        # Linhas novas sem nenhum tipo de mensagem conhecido: os tipos mudaram, e a posição não avança em silêncio.
        raise N.FormatoNaoReconhecido()
    return {"posicao": leitor.posicao, "linhas": leitor.linhas, "caracteres": c.caracteres, "imagens": c.imagens,
            "pedidos": pedidos_da_parte(registros), "projeto": ""}


# ---------------------------------------------------------------------------------------------------------------------
# Cópia: registros e mensagens (R20 a R28, Anexo B).
# ---------------------------------------------------------------------------------------------------------------------
def registros_da_copia(ctx):
    """1 registro por passo, com o identificador `step_index` (C11) e a hora `created_at` (R28). Um passo repetido
    conta 1 vez (R26), pela 1ª linha dele."""
    leitor = N.LeitorJsonl(ctx.historico or "", 0)
    registros, vistos, primeiro = [], set(), True
    for registro in leitor.registros():
        if primeiro and not formato_reconhecido(registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if not isinstance(registro, dict):
            continue
        passo = registro.get("step_index")
        if isinstance(passo, int):
            if passo in vistos:
                continue
            vistos.add(passo)
            ident = str(passo)
        else:
            ident = f"L{leitor.linhas}"
        hora = registro.get("created_at")
        registros.append({"_id": ident, "_hora": hora if isinstance(hora, str) else "", "linha": registro})
    if leitor.sem_json():
        raise N.FormatoNaoReconhecido()
    return registros


def texto_do_usuario(registro):
    """Texto da linha USER_INPUT sem as marcas que a ferramenta acrescenta, com o texto fixo de imagem anexada para
    cada item de `media` (Anexo B)."""
    conteudo = registro.get("content")
    texto = conteudo if isinstance(conteudo, str) else ""
    texto = MARCAS_SEM_CONTEUDO.sub("", MARCAS_COM_CONTEUDO.sub("", texto)).strip()
    midia = registro.get("media")
    imagens = len(midia) if isinstance(midia, list) else 0
    return "\n\n".join(([texto] if texto else []) + [N.T["imagem"]] * imagens)


def linha_de_ferramenta(chamada):
    alvo = N.alvo_da_ferramenta(chamada.get("args"))
    nome = " ".join(str(chamada.get("name") or "?").split())
    return f"{N.T['ferramenta']}{nome} · {alvo}" if alvo else f"{N.T['ferramenta']}{nome}"


def mensagens_da_copia(registros, ctx):
    """USER_INPUT vira mensagem do usuário. O `content` das linhas PLANNER_RESPONSE seguidas e cada item de `tool_calls`
    formam 1 mensagem da IA; as linhas GENERIC (resultados) e o `thinking` ficam fora e não interrompem a mensagem."""
    mensagens, atual = [], {}

    def fecha():
        if atual.get("partes"):
            mensagens.append({"autor": ctx.autor, "texto": N.ocultar("\n\n".join(atual["partes"])),
                              "hora": atual["hora"], "primeiro": atual["primeiro"], "ultimo": atual["ultimo"]})
        atual.clear()

    for r in registros:
        linha = r["linha"]
        tipo = linha.get("type")
        if tipo == "USER_INPUT":
            fecha()
            texto = texto_do_usuario(linha)
            if texto:
                mensagens.append({"autor": N.T["autores"]["usuario"], "texto": N.ocultar(texto), "hora": r["_hora"],
                                  "primeiro": r["_id"], "ultimo": r["_id"]})
        elif tipo == "PLANNER_RESPONSE":
            conteudo = linha.get("content")
            partes = [conteudo.strip()] if isinstance(conteudo, str) and conteudo.strip() else []
            partes += [linha_de_ferramenta(ch) for ch in chamadas(linha)]
            if not partes:
                continue
            if not atual:
                atual.update({"partes": [], "hora": r["_hora"], "primeiro": r["_id"]})
            atual["partes"].extend(partes)
            atual["ultimo"] = r["_id"]
    fecha()
    return mensagens


# ---------------------------------------------------------------------------------------------------------------------
# Redator `agy` (Anexo D, C10; revisão de U1, item 6: `-p ""` e entrada em stream-json).
# ---------------------------------------------------------------------------------------------------------------------
def comando_do_redator(exe, modelo, instrucao, esquema, arquivos, temporaria):
    """O arquivo de regras fica na pasta de arquivos da chamada, dentro da pasta de dados e fora da pasta temporária."""
    regras = f"{arquivos}/regras-agy.json"
    with open(regras, "w", encoding="utf-8") as arquivo:
        json.dump(REGRAS_DO_REDATOR, arquivo, ensure_ascii=False)
    return [exe, "-p", "", "--input-format", "stream-json", "--output-format", "stream-json", "--model", modelo,
            "--json-schema", json.dumps(esquema, ensure_ascii=False), "--settings", regras, "--sandbox"]


def ambiente_do_redator(ambiente):
    return dict(ambiente)


def entrada_completa(entrada, instrucao, esquema):
    """1 evento `user` de stream-json, com a instrução no início do texto (Anexo D). O orçamento conta o evento inteiro,
    o que deixa o texto um pouco abaixo dos 180 mil caracteres provados."""
    texto = f"<instrucao>{instrucao}</instrucao>\n\n{entrada}"
    return json.dumps({"event": "user", "message": {"role": "user", "content": texto}}, ensure_ascii=False) + "\n"


def eventos_da_saida(saida):
    eventos = []
    for linha in saida.splitlines():
        try:
            valor = json.loads(linha)
        except ValueError:
            continue
        if isinstance(valor, dict):
            eventos.append(valor)
    return eventos


def interpretar_saida(codigo, saida, erro, arquivos, modelo):
    """Resposta em `structured_output` do evento `result`; o modelo vem do evento `init` e os tokens de saída de
    `usage`. A saída provada em U1 não informa tentativas de ferramenta, e o campo fica vazio."""
    eventos = eventos_da_saida(saida)
    resultado, informado = None, ""
    for evento in eventos:
        if evento.get("event") == "init" and isinstance(evento.get("init"), dict):
            nome = evento["init"].get("model")
            informado = nome if isinstance(nome, str) and nome else informado
        elif evento.get("event") == "result" and isinstance(evento.get("result"), dict):
            resultado = evento["result"]
    falhou = resultado is not None and resultado.get("status") != SUCESSO
    if codigo != 0 or falhou:
        detalhes = []
        if resultado is not None and resultado.get("error"):
            detalhes.append(str(resultado["error"]))
        if erro.strip():
            detalhes.append(erro.strip()[-300:])
        motivo = N.T["motivo_erro_redator"].format(codigo=codigo)
        if detalhes:
            motivo += ": " + N.detalhe_da_falha(" · ".join(detalhes))
        raise N.Falha(motivo)
    resposta = resultado.get("structured_output") if resultado is not None else None
    if isinstance(resposta, str):
        try:
            resposta = json.loads(resposta)
        except ValueError:
            resposta = None
    if not isinstance(resposta, dict):
        raise N.Falha(N.T["motivo_esquema"])
    uso = resultado.get("usage") if isinstance(resultado.get("usage"), dict) else {}
    try:
        tokens = int(uso.get("output_tokens"))
    except (TypeError, ValueError):
        tokens = N.T["nao_informado"]
    return resposta, {informado or modelo: tokens if informado else N.T["nao_informado"]}, ""
