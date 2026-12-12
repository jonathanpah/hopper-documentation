"""Adaptador do Claude Code (S1): leitura do histórico JSONL, cópia das mensagens e chamada do redator `claude -p`."""
import json
import os
import re

import hopper_documentation as N

PREFIXOS_IGNORADOS = ("<command-name>", "<command-message>", "<local-command-", "<task-notification>",
                      "<user-prompt-submit-hook>")
INTERRUPCAO = "[Request interrupted by user"
RELATO_DE_AGENTE = "Another Claude session sent a message:"
RECUSA = "The user doesn't want to proceed"
SYSTEM_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
BLOCOS_CONHECIDOS = ("text", "thinking", "tool_use", "tool_result", "image", "document", "redacted_thinking")
VARIAVEIS_QUE_FICAM = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN")
VARIAVEIS_LIGADAS = ("CLAUDE_CODE_SAFE_MODE", "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY")




# ---------------------------------------------------------------------------------------------------------------------
# Verificação: parte nova, volume (B6, linha de S1) e pedido (R17).
# ---------------------------------------------------------------------------------------------------------------------
def contar(registro, c):
    tipo = registro.get("type")
    if tipo == "attachment":
        anexo = registro.get("attachment") or {}
        if isinstance(anexo, dict) and anexo.get("type") == "queued_command":
            # O `prompt` vem em texto ou em lista de blocos, como a mensagem do usuário (B6).
            contar_conteudo(anexo.get("prompt"), c)
        return
    if tipo not in ("user", "assistant"):
        return
    mensagem = registro.get("message") or {}
    contar_conteudo(mensagem.get("content") if isinstance(mensagem, dict) else None, c)


def contar_conteudo(conteudo, c):
    if isinstance(conteudo, str):
        c.texto(conteudo)
        return
    if not isinstance(conteudo, list):
        return
    for bloco in conteudo:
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
        elif b not in BLOCOS_CONHECIDOS:
            c.desconhecido(bloco)


def pedidos_do_registro(registro, pedidos, recusados):
    conteudo = (registro.get("message") or {}).get("content") if isinstance(registro.get("message"), dict) else None
    if not isinstance(conteudo, list):
        return
    for bloco in conteudo:
        if not isinstance(bloco, dict):
            continue
        if bloco.get("type") == "tool_use" and registro.get("type") != "user":
            # A chamada é da IA: o bloco de chamada dentro de um registro do usuário não é pedido (C09).
            entrada = bloco.get("input")
            comando = entrada.get("command") if isinstance(entrada, dict) else None
            codigo = N.codigo_do_pedido(comando)
            if codigo is not None:
                pedidos.append((N.impressao_da_chamada(bloco.get("id")), codigo))
        elif bloco.get("type") == "tool_result" and bloco.get("is_error"):
            texto = bloco.get("content")
            if isinstance(texto, list):
                texto = " ".join(b.get("text", "") for b in texto if isinstance(b, dict))
            if isinstance(texto, str) and RECUSA in texto:
                recusados.add(N.impressao_da_chamada(bloco.get("tool_use_id")))


def ler(ident, posicao, estado):
    """Parte nova do histórico depois da posição em bytes (C06): volume, pedidos e pasta do projeto. As chamadas das
    cadeias de subagentes (`isSidechain`) não são pedido (C09). Uma parte nova cujos registros trazem só outro
    `sessionId` é de outra conversa, e nada avança (C05)."""
    historico = ident.get("historico") or ""
    if not historico or not os.path.isfile(historico):
        raise N.HistoricoNaoEncontrado()
    leitor = N.LeitorJsonl(historico, posicao, estado.get("impressao"))
    c = N.Contagem()
    pedidos, recusados = [], set()
    projeto = ""
    primeiro = True
    sessoes = set()
    for registro in leitor.registros():
        if not isinstance(registro, dict) or (primeiro and "type" not in registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if isinstance(registro.get("sessionId"), str):
            sessoes.add(registro["sessionId"])
        if not projeto and isinstance(registro.get("cwd"), str):
            projeto = registro["cwd"]
        contar(registro, c)
        if not registro.get("isSidechain"):
            pedidos_do_registro(registro, pedidos, recusados)
    if leitor.sem_json():
        raise N.FormatoNaoReconhecido()
    conferir_sessao(sessoes, ident.get("conversa"))
    chamadas = [[ident_, codigo] for ident_, codigo in pedidos if ident_ is None or ident_ not in recusados]
    return {"posicao": leitor.posicao, "linhas": leitor.linhas, "caracteres": c.caracteres, "imagens": c.imagens,
            "pedidos": [codigo for _, codigo in chamadas], "chamadas": chamadas, "recusados": sorted(recusados - {None}),
            "projeto": projeto, "motivo": leitor.aviso(), "extra": {"impressao": leitor.impressao()}}


def conferir_sessao(sessoes, conversa):
    """Registros que trazem só outro `sessionId` são de outra conversa: nada avança nem é copiado (C05)."""
    if sessoes and conversa and conversa not in sessoes:
        raise N.HistoricoNaoEncontrado(N.T["motivo_historico_de_outra"].format(conversa=conversa))


# ---------------------------------------------------------------------------------------------------------------------
# Cópia: registros e mensagens da conversa (R20 a R26).
# ---------------------------------------------------------------------------------------------------------------------
def registros_da_copia(ctx):
    """Registros do arquivo inteiro, em ordem, com os repetidos (mesmo uuid) contados 1 vez (R26)."""
    if not ctx.historico or not os.path.isfile(ctx.historico):
        raise N.HistoricoNaoEncontrado()
    leitor = N.LeitorJsonl(ctx.historico, 0, fim=N.limite_da_copia(ctx))
    registros, vistos, sessoes = [], set(), set()
    primeiro = True
    for registro in leitor.registros():
        if not isinstance(registro, dict) or (primeiro and "type" not in registro):
            raise N.FormatoNaoReconhecido()
        primeiro = False
        if isinstance(registro.get("sessionId"), str):
            sessoes.add(registro["sessionId"])
        uuid = registro.get("uuid")
        if uuid:
            if uuid in vistos:
                continue
            vistos.add(uuid)
        registro["_id"] = uuid or ""
        registro["_hora"] = registro.get("timestamp") or ""
        registros.append(registro)
    conferir_sessao(sessoes, getattr(ctx, "conversa", ""))
    return registros


def texto_de_blocos(blocos):
    """Texto de uma lista de blocos de conteúdo do usuário, sem lembretes do sistema, com anexos marcados."""
    partes = []
    for bloco in blocos:
        if not isinstance(bloco, dict):
            continue
        tipo = bloco.get("type")
        if tipo == "text":
            texto = SYSTEM_REMINDER.sub("", bloco.get("text") or "").strip()
            if texto:
                partes.append(texto)
        elif tipo == "image":
            partes.append(N.T["imagem"])
        elif tipo == "document":
            fonte = bloco.get("source") if isinstance(bloco.get("source"), dict) else {}
            nome = bloco.get("title") or bloco.get("name") or fonte.get("file_name") or "?"
            partes.append(N.T["arquivo"].format(nome=nome))
    return "\n\n".join(partes)


def mensagem_de_usuario(registro):
    """Mensagem (autor, texto) de um registro do usuário, ou None quando ele não entra."""
    a = N.T["autores"]
    if registro.get("isMeta"):
        return None
    mensagem = registro.get("message") if isinstance(registro.get("message"), dict) else {}
    conteudo = mensagem.get("content")
    resultado = registro.get("toolUseResult") or {}
    if isinstance(conteudo, list):
        resultados = [b for b in conteudo if isinstance(b, dict) and b.get("type") == "tool_result"]
        if resultados:
            if any(b.get("is_error") for b in resultados):
                return None
            if isinstance(resultado, dict) and isinstance(resultado.get("answers"), dict) and resultado["answers"]:
                notas = resultado.get("annotations") or {}
                linhas = []
                for pergunta, resposta in resultado["answers"].items():
                    nota = (notas.get(pergunta) or {}).get("notes") if isinstance(notas, dict) else None
                    linhas.append(f"- {pergunta} → {resposta}" + (f" ({nota})" if nota else ""))
                return a["resposta"], "\n".join(linhas)
            if isinstance(resultado, dict) and isinstance(resultado.get("plan"), str) and resultado["plan"].strip():
                return a["plano_aprovado"], resultado["plan"].strip()
            return None
        texto = texto_de_blocos(conteudo)
    elif isinstance(conteudo, str):
        texto = SYSTEM_REMINDER.sub("", conteudo).strip()
    else:
        return None
    if not texto:
        return None
    if texto.startswith(INTERRUPCAO):
        return a["evento"], N.T["interrupcao"]
    # Só o registro que começa com a marca é notificação; o texto que cita a marca fica (R24, R25).
    if texto.startswith(PREFIXOS_IGNORADOS):
        return None
    if texto.startswith(RELATO_DE_AGENTE):
        return a["agente"], texto
    return a["usuario"], texto


def partes_do_assistente(registro):
    """Trechos de texto e linhas de ferramenta de um registro do Claude."""
    mensagem = registro.get("message") if isinstance(registro.get("message"), dict) else {}
    conteudo = mensagem.get("content")
    partes = []
    if isinstance(conteudo, str):
        if conteudo.strip():
            partes.append(conteudo.strip())
        return partes
    for bloco in conteudo if isinstance(conteudo, list) else []:
        if not isinstance(bloco, dict):
            continue
        if bloco.get("type") == "text" and isinstance(bloco.get("text"), str) and bloco["text"].strip():
            partes.append(bloco["text"].strip())
        elif bloco.get("type") == "tool_use":
            alvo = N.alvo_da_ferramenta(bloco.get("input"))
            nome = bloco.get("name") or "?"
            partes.append(f"{N.T['ferramenta']}{nome} · {alvo}" if alvo else f"{N.T['ferramenta']}{nome}")
    return partes


def mensagens_da_copia(registros, ctx):
    """Mensagens da conversa (R21 a R26): autor, texto, hora, primeiro e último registro."""
    mensagens = []
    atual = None  # mensagem do Claude em construção

    def fecha():
        nonlocal atual
        if atual and atual["partes"]:
            mensagens.append({"autor": ctx.autor, "texto": N.ocultar("\n\n".join(atual["partes"])),
                              "hora": atual["hora"], "primeiro": atual["primeiro"], "ultimo": atual["ultimo"]})
        atual = None

    for r in registros:
        tipo = r.get("type")
        if r.get("isSidechain") or r.get("isCompactSummary"):
            continue
        uuid = r.get("uuid") or ""
        hora = r.get("timestamp") or ""
        if tipo == "assistant":
            partes = partes_do_assistente(r)
            if not partes:
                continue
            if atual is None:
                atual = {"partes": [], "hora": hora, "primeiro": uuid, "ultimo": uuid}
            atual["partes"] += partes
            atual["ultimo"] = uuid
            continue
        if tipo == "user":
            resultado = mensagem_de_usuario(r)
            if resultado is None:
                continue
            fecha()
            autor, texto = resultado
            mensagens.append({"autor": autor, "texto": N.ocultar(texto), "hora": hora, "primeiro": uuid,
                              "ultimo": uuid})
            continue
        if tipo == "attachment":
            anexo = r.get("attachment") or {}
            if not isinstance(anexo, dict) or anexo.get("type") != "queued_command" or \
                    anexo.get("commandMode") not in (None, "prompt"):
                continue
            prompt = anexo.get("prompt")
            if isinstance(prompt, list):
                prompt = texto_de_blocos(prompt)
            if not isinstance(prompt, str) or not prompt.strip() or prompt.lstrip().startswith("<task-notification>"):
                continue
            fecha()
            mensagens.append({"autor": N.T["autores"]["usuario"], "texto": N.ocultar(prompt.strip()), "hora": hora,
                              "primeiro": uuid, "ultimo": uuid})
    fecha()
    return mensagens


# ---------------------------------------------------------------------------------------------------------------------
# Redator `claude -p` (Anexo D, R30).
# ---------------------------------------------------------------------------------------------------------------------
def comando_do_redator(exe, modelo, esforco, instrucao, esquema, arquivos, temporaria):
    return [exe, "-p", "--model", modelo, "--effort", esforco, "--tools", "", "--strict-mcp-config",
            "--disable-slash-commands", "--no-session-persistence", "--output-format", "json",
            "--json-schema", json.dumps(esquema, ensure_ascii=False), "--system-prompt", instrucao]


def ambiente_do_redator(ambiente):
    """Tira as variáveis herdadas da sessão do Claude Code, menos as de login e de pasta de configuração (G15)."""
    saida = {k: v for k, v in ambiente.items()
             if not (k.startswith("CLAUDE") and k not in VARIAVEIS_QUE_FICAM) and k != "ANTHROPIC_MODEL"}
    for nome in VARIAVEIS_LIGADAS:
        saida[nome] = "1"
    return saida


# A entrada vai ao redator como texto, e o tamanho dela e de cada trecho é o número de caracteres.
tamanho_da_entrada = tamanho_no_texto = len


def entrada_completa(entrada, instrucao, esquema):
    return entrada


def envelope_da_saida(saida):
    # Só a quebra de linha separa as linhas: `splitlines` também quebraria em U+2028 dentro de um texto do JSON.
    for linha in reversed(saida.strip().split("\n")):
        linha = linha.strip()
        if not linha:
            continue
        try:
            valor = json.loads(linha)
        except ValueError:
            break
        if isinstance(valor, dict):
            return valor
        break
    try:
        valor = json.loads(saida)
    except ValueError:
        return None
    return valor if isinstance(valor, dict) else None


def interpretar_saida(codigo, saida, erro, arquivos, modelo):
    envelope = envelope_da_saida(saida)
    if codigo != 0 or (envelope is not None and envelope.get("is_error")):
        detalhes = []
        if envelope is not None and envelope.get("is_error") and envelope.get("result"):
            detalhes.append(str(envelope["result"]))
        if erro.strip():
            detalhes.append(N.cauda(erro))
        motivo = N.T["motivo_erro_redator"].format(codigo=codigo)
        if detalhes:
            motivo += ": " + N.detalhe_da_falha(" · ".join(detalhes))
        raise N.Falha(motivo)
    if envelope is None or not isinstance(envelope.get("structured_output"), dict):
        raise N.Falha(N.T["motivo_esquema"])
    modelos = {}
    uso = envelope.get("modelUsage")
    if isinstance(uso, dict):
        for nome, valor in uso.items():
            tokens = valor.get("outputTokens") if isinstance(valor, dict) else None
            try:
                modelos[nome] = int(tokens)
            except (TypeError, ValueError):
                modelos[nome] = None
    return envelope["structured_output"], modelos, ""
