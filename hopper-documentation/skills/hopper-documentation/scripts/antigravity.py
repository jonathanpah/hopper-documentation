"""Adaptador do Antigravity (S5): lê o `transcript_full.jsonl` de `transcriptPath` (C13), copia as mensagens (Anexo B)
e chama o redator `agy` sem janela, com a entrada em stream-json (Anexo D).
"""
import json
import re

import hopper_documentation as N

TIPOS_DE_MENSAGEM = ("USER_INPUT", "PLANNER_RESPONSE", "GENERIC")
MARCAS_COM_CONTEUDO = re.compile(
    r"<(system[-_]reminder|timestamp|image_files|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</\1>", re.S)
MARCAS_SEM_CONTEUDO = re.compile(r"</?(?:user_query|USER_REQUEST)>")
# Campo da entrada de uma chamada de comando, como `run_command` (caso B1 de S5).
CAMPO_DO_COMANDO = "CommandLine"
# Texto de recusa no resultado de uma chamada. Nenhuma recusa real do Antigravity foi capturada; as palavras vêm do
# texto do Codex (`aborted by user`).
RECUSA = re.compile(r"\b(?:rejected|declined|denied|aborted|canceled|cancelled)\b.{0,40}\buser\b"
                    r"|\buser\b.{0,40}\b(?:rejected|declined|denied|aborted|canceled|cancelled)\b", re.I | re.S)
# Regras do redator (Anexo D, prova 2): nenhuma ferramenta de leitura, gravação, comando, MCP ou rede.
REGRAS_DO_REDATOR = {"permissions": {"deny": ["read_file(*)", "write_file(*)", "command(*)", "mcp(*)",
                                              "read_url(*)", "execute_url(*)"]}}
SUCESSO = "SUCCESS"




# ---------------------------------------------------------------------------------------------------------------------
# Leitura: volume, pedidos e formato (C06, C09, C13, R09, R14, R17).
# ---------------------------------------------------------------------------------------------------------------------
def formato_reconhecido(registro):
    """C13: o 1º registro novo é um objeto com `type` em texto. O `step_index` não entra na conferência, porque um
    registro sem ele no início da parte nova travaria a conversa para sempre, e a cópia já o aceita (`L<n>`)."""
    return isinstance(registro, dict) and isinstance(registro.get("type"), str)


def contar(registro, c):
    """Volume de 1 linha, igual a dev/aceite/volume.py (Anexo B, B6, linha de S5 e S6). Um campo em forma desconhecida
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
    """Pedidos de C09 nas chamadas de comando das linhas PLANNER_RESPONSE. Os resultados (linhas GENERIC) seguem a
    ordem das chamadas da linha anterior, como no caso B1 de S5 (passo 3, com 3 chamadas e 3 resultados): o resultado
    de ordem k é o da chamada k, e os que sobram ficam com a última. A chamada cujo resultado traz a recusa do usuário
    não conta. O histórico não liga o resultado à chamada, e a ligação pela ordem vem dos históricos capturados."""
    pedidos, atuais = [], []

    def fecha():
        pedidos.extend(codigo for codigo in atuais if codigo is not None)
        atuais.clear()

    resultados = 0
    for registro in registros:
        tipo = registro.get("type")
        if tipo == "GENERIC":
            if atuais and recusado(registro):
                atuais[min(resultados, len(atuais) - 1)] = None
            resultados += 1
            continue
        fecha()
        resultados = 0
        if tipo == "PLANNER_RESPONSE":
            atuais.extend(N.codigo_do_pedido(comando_da_chamada(chamada)) for chamada in chamadas(registro))
    fecha()
    return pedidos


def ler(ident, posicao, estado):
    """Parte nova do histórico depois da posição em bytes (C06): volume e pedidos."""
    leitor = N.LeitorJsonl(ident.get("historico") or "", posicao, estado.get("impressao"))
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
            "pedidos": pedidos_da_parte(registros), "projeto": "", "motivo": leitor.aviso(),
            "extra": {"impressao": leitor.impressao()}}


# ---------------------------------------------------------------------------------------------------------------------
# Cópia: registros e mensagens (R20 a R28, Anexo B).
# ---------------------------------------------------------------------------------------------------------------------
def registros_da_copia(ctx):
    """1 registro por passo, com o identificador `step_index` (C11) e a hora `created_at` (R28). Um passo repetido
    conta 1 vez (R26), pela 1ª linha dele."""
    leitor = N.LeitorJsonl(ctx.historico or "", 0, fim=N.limite_da_copia(ctx))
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
            texto = texto_do_usuario(linha)
            if texto:
                # Um USER_INPUT que fica vazio sem as marcas não parte a mensagem da IA (Anexo B).
                fecha()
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
# Redator `agy` (Anexo D, C10). O `agy` lê `-p` como opção com valor e recusa `agy -p --model …`; por isso a chamada
# usa `-p ""` e manda a entrada como 1 evento de stream-json.
# ---------------------------------------------------------------------------------------------------------------------
def comando_do_redator(exe, modelo, _esforco, instrucao, esquema, arquivos, temporaria):
    """O `agy` não tem opção de esforço; o nível faz parte do nome do modelo. O arquivo de regras fica na pasta de arquivos da chamada, dentro da pasta de dados e fora da pasta temporária."""
    regras = f"{arquivos}/regras-agy.json"
    with open(regras, "w", encoding="utf-8") as arquivo:
        json.dump(REGRAS_DO_REDATOR, arquivo, ensure_ascii=False)
    return [exe, "-p", "", "--input-format", "stream-json", "--output-format", "stream-json", "--model", modelo,
            "--json-schema", json.dumps(esquema, ensure_ascii=False), "--settings", regras, "--sandbox"]


def ambiente_do_redator(ambiente):
    return dict(ambiente)


def entrada_completa(entrada, instrucao, esquema):
    """1 evento `user` de stream-json, com a instrução no início do texto (Anexo D)."""
    texto = f"<instrucao>{instrucao}</instrucao>\n\n{entrada}"
    return json.dumps({"event": "user", "message": {"role": "user", "content": texto}}, ensure_ascii=False) + "\n"


def tamanho_da_entrada(entrada):
    """Orçamento do google: conta o evento inteiro como vai ao `agy`, em bytes UTF-8. Um evento de 184.049 bytes
    chegou inteiro, e um maior foi cortado perto de 191 KB; 180 mil bytes ficam dentro do provado."""
    return len(entrada.encode("utf-8"))


def tamanho_no_texto(texto):
    """Quanto um trecho ocupa dentro do evento: com o escape do JSON (quebra de linha, aspas e barra invertida viram 2
    caracteres) e em bytes UTF-8."""
    return len(json.dumps(texto, ensure_ascii=False)[1:-1].encode("utf-8"))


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


def tentativas_de_ferramenta(eventos):
    """Passos de ferramenta da saída em stream-json: os eventos `step_update` de `step_type` igual a `tool`, contados
    1 vez por `step_index` (https://antigravity.google/docs/cli/headless.md). Vazio quando a saída não tem passos."""
    passos = [e.get("step_update") for e in eventos if e.get("event") == "step_update"]
    passos = [p for p in passos if isinstance(p, dict)]
    if not passos:
        return ""
    return len({p.get("step_index") for p in passos if p.get("step_type") == "tool"})


def interpretar_saida(codigo, saida, erro, arquivos, modelo):
    """Resposta em `structured_output` do evento `result`; o modelo vem do evento `init`, os tokens de saída de
    `usage` e as tentativas de ferramenta dos passos `step_update` de ferramenta."""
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
            detalhes.append(N.cauda(erro))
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
        tokens = None
    # Sem o evento `init`, o modelo pedido fica sem modelo informado (Anexo D); com ele, vale o modelo informado, com os
    # tokens ou com `None` quando `usage` não os traz.
    return (resposta, {informado: tokens} if informado else {modelo: N.T["nao_informado"]},
            tentativas_de_ferramenta(eventos))
