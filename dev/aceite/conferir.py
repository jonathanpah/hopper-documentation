#!/usr/bin/env python3
"""Conferidor de uma pasta de documentação (SPEC.md, Anexo F). Critério congelado de U2.

Uso: python3 dev/aceite/conferir.py <pasta de documentação> --idioma pt-br|en
     [--roteiro dev/aceite/roteiro.json --conversa <código>]

Imprime o total de verificações rodadas, aprovadas e reprovadas e sai com código 0 só se todas as que rodaram
passarem. Uma verificação que não encontra o objeto que deve conferir reprova. Sem `--roteiro`, F9 aparece como
"não se aplica" e fica fora do total. F3 e F5 também, quando todas as conversas da pasta só têm a cópia sem escrita
de R58 e R59 (marca `criterios-v3.0.0-9`), salvo com `--roteiro`: a conversa do roteiro precisa dos documentos 3 e 7
(marca `criterios-v3.0.0-11`). Desde essa marca, F4 confere a forma inteira da origem e da situação, e F9 confere
também o sentido da decisão do roteiro, que não pode vir negada.

Base: o conferidor do anth 2.1.0 (marca `criterios-v2.1.0`), com as mudanças da 3.0.0: os autores das 4
ferramentas, as linhas de cabeçalho do documento 7 (F5), a ordem de leitura e a coluna "Ferramenta" do documento 1
(F6), a conversa indicada por `--conversa` (F9) e a raiz que aceita os arquivos do formato antigo (F10).
"""
import argparse
import json
import re
import sys
from pathlib import Path

TEXTOS = {
    "pt-br": {
        "conversas": "conversas", "d1": "1-indice.md", "d2": "2-conversa-integral.md", "d3": "3-conversa-simplificada.md",
        "d4": "4-decisoes.md", "d5": "5-funcoes.md", "d6": "6-pendencias.md", "d7": "7-handoff.md",
        "titulo_d2": "# Conversa integral · ", "titulo_d3": "# Conversa simplificada · ", "titulo_d7": "# Handoff · ",
        "origem": "Origem", "situacao": "Situação", "intervalo": "Intervalo da rodada",
        "ultima_coberta": "Última mensagem coberta", "sem_integral": "sem conversa integral",
        "assunto": "**Assunto: ", "usuario": "Usuário", "ias": ["Claude", "Codex", "Grok", "Gemini"],
        "autores": ["Usuário", "Claude", "Codex", "Grok", "Gemini", "Resposta do usuário", "Plano aprovado", "Plano",
                    "Relato de agente", "Evento"],
        "situacoes": {"d4": ["vigente", "substituída por ", "revogada em "], "d5": ["concluída", "substituída por ", "desfeita em "],
                      "d6": ["aberta", "encerrada em "]},
        "substituida": "substituída por ", "ferramenta": "Ferramenta: ", "oculto": "[oculto]",
        "cabecalho_d7": ["Conversa", "Ferramenta", "Pasta do projeto", "Assunto", "Última mensagem coberta",
                         "Data da rodada", "Redator"],
        "secoes_d7": ["Objetivo", "Pautas e estado atual", "Próximo passo", "Decisões e autorizações vigentes",
                      "Restrições vigentes", "Descobertas e tentativas descartadas", "Pendências e compromissos", "Lacunas", "Como retomar"],
        "ordem_de_leitura": "## Ordem de leitura", "secao_conversas": "## Conversas",
        "colunas_d1": ["Conversa", "Ferramenta", "Início", "Última mensagem", "Última rodada", "Resultado", "Assunto"],
        "metadados": ["Conversa", "Ferramenta", "Pasta do projeto", "Fuso dos horários", "Origem", "Situação",
                      "Intervalo da rodada", "Recomendação", "Depende de", "Assunto", "Última mensagem coberta",
                      "Data da rodada", "Redator"],
        "nao_se_aplica": "não se aplica",
    },
    "en": {
        "conversas": "conversations", "d1": "1-index.md", "d2": "2-full-conversation.md", "d3": "3-simplified-conversation.md",
        "d4": "4-decisions.md", "d5": "5-functions.md", "d6": "6-pending.md", "d7": "7-handoff.md",
        "titulo_d2": "# Full conversation · ", "titulo_d3": "# Simplified conversation · ", "titulo_d7": "# Handoff · ",
        "origem": "Source", "situacao": "Status", "intervalo": "Run range",
        "ultima_coberta": "Last covered message", "sem_integral": "no full conversation",
        "assunto": "**Subject: ", "usuario": "User", "ias": ["Claude", "Codex", "Grok", "Gemini"],
        "autores": ["User", "Claude", "Codex", "Grok", "Gemini", "User answer", "Approved plan", "Plan", "Agent report",
                    "Event"],
        "situacoes": {"d4": ["in force", "replaced by ", "revoked in "], "d5": ["done", "replaced by ", "undone in "],
                      "d6": ["open", "closed in "]},
        "substituida": "replaced by ", "ferramenta": "Tool: ", "oculto": "[hidden]",
        "cabecalho_d7": ["Conversation", "Tool", "Project folder", "Subject", "Last covered message", "Run date",
                         "Writer"],
        "secoes_d7": ["Goal", "Topics and current state", "Next step", "Decisions and authorizations in force",
                      "Constraints in force", "Findings and discarded approaches", "Pending items and commitments", "Gaps", "How to resume"],
        "ordem_de_leitura": "## Reading order", "secao_conversas": "## Conversations",
        "colunas_d1": ["Conversation", "Tool", "Start", "Last message", "Last run", "Result", "Subject"],
        "metadados": ["Conversation", "Tool", "Project folder", "Time zone", "Source", "Status", "Run range",
                      "Recommendation", "Depends on", "Subject", "Last covered message", "Run date", "Writer"],
        "nao_se_aplica": "not applicable",
    },
}
RE_MENSAGEM = re.compile(r"^## (M(\d+)-([A-Za-z0-9-]+)) · (\d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{2}:\d{2}) · (.+)$")
RE_BLOCO = re.compile(r"^## M(\d+)-([A-Za-z0-9-]+) a M(\d+)-([A-Za-z0-9-]+)$")
RE_ORIGEM_FINAL = re.compile(r"\((M\d+-[A-Za-z0-9-]+(?: a M\d+-[A-Za-z0-9-]+)?(?:, M\d+-[A-Za-z0-9-]+(?: a M\d+-[A-Za-z0-9-]+)?)*)\)$")
RE_ID_MENSAGEM = re.compile(r"\bM(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)\b")
RE_ID_ITEM = re.compile(r"\b((?:D|F|PD)\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)\b")
RE_ITEM = re.compile(r"^### ((?:D|F|PD)(\d+)-([A-Za-z0-9-]+))$")
RE_REGISTROS = re.compile(r"^<!-- registros: (\S+) (\S+) -->$")
ID_MENSAGEM = r"M\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
ID_ITEM = r"(?:D|F|PD)\d+-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
RE_ORIGEM_MENSAGEM = re.compile(rf"{ID_MENSAGEM}(?: a {ID_MENSAGEM})?")
RE_ORIGEM_ITEM = re.compile(ID_ITEM)


RE_FAIXA = re.compile(r"M(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*) a M(\d+)-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)")


def faixa_valida(texto):
    """Faixa `M<a>-<código> a M<b>-<código>`, com o mesmo código nas 2 pontas e a <= b (R35, R40)."""
    m = RE_FAIXA.fullmatch(texto)
    return bool(m) and m.group(2) == m.group(4) and int(m.group(1)) <= int(m.group(3))


def origem_valida(texto, proprio=None):
    """R35: a origem é uma lista separada por vírgula de mensagens, faixas `M<a> a M<b>` em ordem e com o mesmo
    código, e itens, com ao menos 1 mensagem e sem o próprio item."""
    partes = [p.strip() for p in texto.split(",")]
    for parte in partes:
        if " a " in parte:
            if not faixa_valida(parte):
                return False
        elif not (RE_ORIGEM_MENSAGEM.fullmatch(parte) or RE_ORIGEM_ITEM.fullmatch(parte)):
            return False
    return any(RE_ORIGEM_MENSAGEM.fullmatch(p) for p in partes) and (proprio is None or proprio not in partes)


def situacao_valida(permitidas, situacao):
    """Anexo E: a situação inicial, ou o prefixo seguido do que ele pede: um item em "substituída por", uma mensagem em
    "revogada em" e "desfeita em", e uma mensagem com motivo curto opcional entre parênteses em "encerrada em"."""
    inicial, *prefixos = permitidas
    if situacao == inicial:
        return True
    for i, prefixo in enumerate(prefixos):
        if situacao.startswith(prefixo):
            resto = situacao[len(prefixo):]
            if len(prefixos) == 2 and i == 0:
                return bool(re.fullmatch(ID_ITEM, resto))
            if len(prefixos) == 1:
                return bool(re.fullmatch(rf"{ID_MENSAGEM}(?: \([^()]+\))?", resto))
            return bool(re.fullmatch(ID_MENSAGEM, resto))
    return False


def le(caminho):
    return Path(caminho).read_text(encoding="utf-8")


class Conferencia:
    def __init__(self, pasta, idioma, roteiro, conversa=None):
        self.pasta = Path(pasta)
        self.t = TEXTOS[idioma]
        self.idioma = idioma
        self.roteiro = json.loads(le(roteiro)) if roteiro else None
        self.conversa = conversa
        self.resultados = {}
        self.falhas = {}
        self.avisos = {}
        self.sem_objeto = set()

    def falha(self, f, mensagem):
        self.falhas.setdefault(f, []).append(mensagem)

    def aviso(self, f, mensagem):
        self.avisos.setdefault(f, []).append(mensagem)

    # --- apoio -----------------------------------------------------------------------------------------------
    def pastas_de_conversa(self):
        base = self.pasta / self.t["conversas"]
        return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []

    def so_copias(self):
        """Pasta em que nenhuma conversa passou pelo redator: cada uma tem só o documento 2 da cópia sem escrita de R58
        e R59, ou é migrada do formato antigo. Nela, F3 e F5 não têm o que conferir."""
        pastas = self.pastas_de_conversa()
        return bool(pastas) and all(
            self.migrada(p) or ((p / self.t["d2"]).exists() and not (p / self.t["d3"]).exists()
                                and not (p / self.t["d7"]).exists()) for p in pastas)

    def migrada(self, pasta):
        """Conversa que a versão 2.x migrou do formato antigo: tem só o documento 7, sem documento 2."""
        d7 = pasta / self.t["d7"]
        return d7.exists() and f"- {self.t['ultima_coberta']}: {self.t['sem_integral']}" in le(d7)

    def mensagens(self, pasta):
        """Lista de (n, codigo, autor, corpo, registros, cabeçalho) do documento 2 de uma pasta de conversa."""
        d2 = pasta / self.t["d2"]
        if not d2.exists():
            return []
        # Reconhece a linha completa independentemente do comentário, para F2 detectar a ausência dele.
        linhas = le(d2).split("\n")
        inicios = [i for i, linha in enumerate(linhas) if RE_MENSAGEM.fullmatch(linha)]
        primeiro = next((i for i, linha in enumerate(linhas) if linha.startswith("## ")), None)
        if primeiro is not None and primeiro not in inicios:
            inicios.insert(0, primeiro)
        saida = []
        for k, i in enumerate(inicios):
            fim = inicios[k + 1] if k + 1 < len(inicios) else len(linhas)
            m = RE_MENSAGEM.match(linhas[i])
            registros = linhas[i + 1] if i + 1 < len(linhas) else ""
            corpo = "\n".join(linhas[i + 2:fim]).strip("\n")
            saida.append((int(m.group(2)) if m else None, m.group(3) if m else None, m.group(5) if m else linhas[i],
                          corpo, registros, linhas[i]))
        return saida

    def ids_de_mensagens(self):
        ids = set()
        for pasta in self.pastas_de_conversa():
            for n, codigo, *_ in self.mensagens(pasta):
                if n is not None:
                    ids.add(f"M{n}-{codigo}")
        return ids

    def itens(self, nome):
        caminho = self.pasta / self.t[nome]
        if not caminho.exists():
            return []
        saida, atual = [], None
        for linha in le(caminho).split("\n"):
            m = RE_ITEM.match(linha)
            if m:
                atual = {"id": m.group(1), "texto": "", "campos": {}}
                saida.append(atual)
            elif atual is not None and linha.startswith("- ") and ":" in linha:
                chave, _, valor = linha[2:].partition(":")
                atual["campos"][chave.strip()] = valor.strip()
            elif atual is not None and linha.strip() and not atual["texto"] and not linha.startswith("-"):
                atual["texto"] = linha.strip()
        return saida

    def ids_de_itens(self):
        return {i["id"] for nome in ("d4", "d5", "d6") for i in self.itens(nome)}

    # --- verificações ----------------------------------------------------------------------------------------
    def f1(self):
        for nome in ("d1", "d4", "d5", "d6"):
            if not (self.pasta / self.t[nome]).exists():
                self.falha("F1", f"falta {self.t[nome]}")
        if not (self.pasta / self.t["conversas"]).is_dir():
            self.falha("F1", f"falta a pasta {self.t['conversas']}/")
            return
        if not self.pastas_de_conversa():
            self.falha("F1", "nenhuma pasta de conversa")
        for pasta in self.pastas_de_conversa():
            if self.migrada(pasta):
                continue
            if not (pasta / self.t["d2"]).exists():
                self.falha("F1", f"falta {pasta.name}/{self.t['d2']}")
            # Os documentos 3 e 7 entram juntos, na 1ª rodada com trecho novo (R02).
            tem3, tem7 = (pasta / self.t["d3"]).exists(), (pasta / self.t["d7"]).exists()
            if tem3 != tem7:
                falta = self.t["d7"] if tem3 else self.t["d3"]
                self.falha("F1", f"falta {pasta.name}/{falta}")

    def f2(self):
        objeto = False
        for pasta in self.pastas_de_conversa():
            if self.migrada(pasta) or not (pasta / self.t["d2"]).exists():
                continue
            objeto = True
            primeira = le(pasta / self.t["d2"]).split("\n", 1)[0]
            if not primeira.startswith(self.t["titulo_d2"]):
                self.falha("F2", f"{pasta.name}: título do documento 2 fora do formato: {primeira}")
            vistos = set()
            esperado = 1
            msgs = self.mensagens(pasta)
            if not msgs:
                self.falha("F2", f"{pasta.name}: documento 2 sem mensagens")
            for n, codigo, autor, corpo, registros, cabecalho in msgs:
                if n is None:
                    self.falha("F2", f"{pasta.name}: cabeçalho fora do formato: {cabecalho}")
                    continue
                if n != esperado:
                    self.falha("F2", f"{pasta.name}: esperado M{esperado}, veio M{n}")
                esperado = n + 1
                if autor not in self.t["autores"]:
                    self.falha("F2", f"{pasta.name}: autor desconhecido em M{n}: {autor}")
                m = RE_REGISTROS.match(registros)
                if not m:
                    self.falha("F2", f"{pasta.name}: M{n} sem o comentário de registros")
                    continue
                for r in set(m.groups()):
                    if r in vistos:
                        self.falha("F2", f"{pasta.name}: registro {r} aparece em 2 mensagens")
                    vistos.add(r)
        if not objeto:
            self.falha("F2", "nenhuma conversa com documento 2")

    def f3(self):
        objeto = False
        for pasta in self.pastas_de_conversa():
            d3 = pasta / self.t["d3"]
            if not d3.exists():
                continue
            objeto = True
            esperado = 1
            partes = le(d3).split("\n## ")[1:]
            if not partes:
                self.falha("F3", f"{pasta.name}: documento 3 sem blocos")
            for parte in partes:
                linhas = ("## " + parte).split("\n")
                m = RE_BLOCO.match(linhas[0])
                if not m:
                    self.falha("F3", f"{pasta.name}: bloco fora do formato: {linhas[0]}")
                    continue
                a, b = int(m.group(1)), int(m.group(3))
                if a != esperado or b < a:
                    self.falha("F3", f"{pasta.name}: bloco {linhas[0]} não segue M{esperado}")
                esperado = b + 1
                paragrafos = [p.strip() for p in "\n".join(linhas[1:]).split("\n\n") if p.strip()]
                if not paragrafos or not paragrafos[0].startswith(self.t["assunto"]):
                    self.falha("F3", f"{pasta.name}: bloco {linhas[0]} sem a linha de assunto")
                if len(paragrafos) < 2:
                    self.falha("F3", f"{pasta.name}: bloco {linhas[0]} sem parágrafo depois do assunto")
                for p in paragrafos[1:]:
                    if not RE_ORIGEM_FINAL.search(p.replace("\n", " ")):
                        self.falha("F3", f"{pasta.name}: parágrafo sem origem no bloco {linhas[0]}: {p[:60]}")
        if not objeto:
            if self.so_copias() and not self.roteiro:
                self.sem_objeto.add("F3")
            else:
                self.falha("F3", "nenhum documento 3")

    def f4(self):
        ids = set()
        for nome in ("d4", "d5", "d6"):
            if not (self.pasta / self.t[nome]).exists():
                self.falha("F4", f"falta {self.t[nome]}")
                continue
            for item in self.itens(nome):
                if item["id"] in ids:
                    self.falha("F4", f"identificador repetido: {item['id']}")
                ids.add(item["id"])
                if not item["texto"]:
                    self.falha("F4", f"{item['id']} sem texto")
                for campo in (self.t["origem"], self.t["situacao"], self.t["intervalo"]):
                    if not item["campos"].get(campo):
                        self.falha("F4", f"{item['id']} sem o campo {campo}")
                situacao = item["campos"].get(self.t["situacao"], "")
                if not situacao_valida(self.t["situacoes"][nome], situacao):
                    self.falha("F4", f"{item['id']} com situação não permitida: {situacao}")
                origem = item["campos"].get(self.t["origem"], "")
                if origem and not origem_valida(origem, item["id"]):
                    self.falha("F4", f"{item['id']} com origem fora do formato, sem mensagem ou com o próprio item: "
                                     f"{origem}")
                intervalo = item["campos"].get(self.t["intervalo"], "")
                if intervalo and not faixa_valida(intervalo):
                    self.falha("F4", f"{item['id']} com intervalo fora da forma M<a> a M<b> do mesmo código: {intervalo}")
        for nome in ("d4", "d5", "d6"):
            for item in self.itens(nome):
                situacao = item["campos"].get(self.t["situacao"], "")
                if situacao.startswith(self.t["substituida"]):
                    alvo = situacao[len(self.t["substituida"]):].strip()
                    if alvo not in ids or alvo == item["id"]:
                        self.falha("F4", f"{item['id']} substituído por item inexistente ou por ele mesmo: {alvo}")

    def f5(self):
        objeto = False
        for pasta in self.pastas_de_conversa():
            d7 = pasta / self.t["d7"]
            if not d7.exists() or self.migrada(pasta):
                continue
            objeto = True
            linhas = le(d7).split("\n")
            if not linhas[0].startswith(self.t["titulo_d7"]):
                self.falha("F5", f"{pasta.name}: título do documento 7 fora do formato: {linhas[0]}")
            for rotulo in self.t["cabecalho_d7"]:
                if not any(l.startswith(f"- {rotulo}: ") and l[len(rotulo) + 4:].strip() for l in linhas):
                    self.falha("F5", f"{pasta.name}: documento 7 sem a linha {rotulo}")
            secoes = [l[3:].strip() for l in linhas if l.startswith("## ")]
            obrigatorias = [titulo for titulo in secoes if titulo in self.t["secoes_d7"]]
            if obrigatorias != self.t["secoes_d7"]:
                self.falha("F5", f"{pasta.name}: seções do documento 7: {secoes}")
        if not objeto:
            if self.so_copias() and not self.roteiro:
                self.sem_objeto.add("F5")
            else:
                self.falha("F5", "nenhum documento 7")

    def f6(self):
        d1 = self.pasta / self.t["d1"]
        if not d1.exists():
            self.falha("F6", "falta o documento 1")
            return
        texto = le(d1)
        if self.t["ordem_de_leitura"] not in texto.split("\n"):
            self.falha("F6", "documento 1 sem a ordem de leitura")
        cabecalhos = [[c.strip() for c in l.strip().strip("|").split("|")] for l in texto.split("\n") if l.startswith("|")]
        if not cabecalhos or cabecalhos[0] != self.t["colunas_d1"]:
            self.falha("F6", f"colunas do documento 1 fora do Anexo E: {cabecalhos[0] if cabecalhos else 'sem tabela'}")
        for alvo in re.findall(r"\]\(([^)]+)\)", texto):
            if alvo.startswith(("http://", "https://")):
                continue
            if not (self.pasta / alvo).exists():
                self.falha("F6", f"link quebrado: {alvo}")
        for pasta in self.pastas_de_conversa():
            if f"({self.t['conversas']}/{pasta.name}/)" not in texto:
                self.falha("F6", f"conversa fora do índice: {pasta.name}")

    def f7(self):
        objeto = False
        frases_total, longas = 0, 0
        for caminho in self.documentos_3_a_7():
            objeto = True
            for paragrafo in self.paragrafos_contaveis(le(caminho)):
                frases = [f for f in re.split(r"(?<=[.!?])\s+", paragrafo) if f.strip()]
                if len(frases) > 6:
                    self.falha("F7", f"{caminho.name}: parágrafo com {len(frases)} frases")
                for f in frases:
                    palavras = len(f.split())
                    frases_total += 1
                    if palavras > 25:
                        longas += 1
                    if palavras > 40:
                        self.falha("F7", f"{caminho.name}: frase com {palavras} palavras")
        if frases_total and longas / frases_total > 0.10:
            self.falha("F7", f"{longas} de {frases_total} frases passam de 25 palavras nos documentos 3 a 7")
        if not objeto:
            self.falha("F7", "nenhum documento 3 a 7")

    def documentos_3_a_7(self):
        saida = [self.pasta / self.t[n] for n in ("d4", "d5", "d6") if (self.pasta / self.t[n]).exists()]
        for pasta in self.pastas_de_conversa():
            saida += [pasta / self.t[n] for n in ("d3", "d7") if (pasta / self.t[n]).exists()]
        return saida

    def paragrafos_contaveis(self, texto):
        metadado = re.compile(r"^- (?:" + "|".join(re.escape(r) for r in self.t["metadados"]) + r"): ")
        dentro_codigo = False
        paragrafos, atual = [], []
        for linha in texto.split("\n"):
            if linha.startswith("```"):
                dentro_codigo = not dentro_codigo
                continue
            if dentro_codigo or linha.startswith("#") or linha.startswith(self.t["assunto"]) or metadado.match(linha) \
                    or linha.startswith("|") or linha.startswith("<!--"):
                continue
            if not linha.strip():
                if atual:
                    paragrafos.append(" ".join(atual))
                    atual = []
                continue
            limpa = RE_ID_MENSAGEM.sub("", RE_ID_ITEM.sub("", linha))
            limpa = re.sub(r"\((?:\s*a\s*|,\s*)*\)", "", limpa)
            atual.append(limpa.strip())
        if atual:
            paragrafos.append(" ".join(atual))
        return paragrafos

    def f8(self):
        mensagens = self.ids_de_mensagens()
        itens = self.ids_de_itens()
        objeto = False
        for caminho in self.documentos_3_a_7():
            objeto = True
            texto = le(caminho)
            for n, codigo in set(RE_ID_MENSAGEM.findall(texto)):
                if f"M{n}-{codigo}" not in mensagens:
                    self.falha("F8", f"{caminho.name}: mensagem inexistente M{n}-{codigo}")
            for item in set(RE_ID_ITEM.findall(texto)):
                if item not in itens:
                    self.falha("F8", f"{caminho.name}: item inexistente {item}")
        if not objeto:
            self.falha("F8", "nenhum documento 3 a 7")

    def f9(self):
        r = self.roteiro
        fixos = r["textos_fixos"][self.idioma]
        # No documento 2, a senha da mensagem 2 aparece oculta; o roteiro guarda o texto como gravado.
        textos = [t.replace("[oculto]", fixos["oculto"]) for t in r["mensagens_no_documento_2"]]
        pastas = self.pastas_de_conversa()
        if self.conversa:
            pastas = [p for p in pastas if p.name.endswith("-" + self.conversa)]
            if not pastas:
                self.falha("F9", f"conversa {self.conversa} não encontrada")
                return
        localizadas = {}
        for pasta in pastas:
            for i, texto in enumerate(textos, 1):
                for pos, (n, codigo, autor, corpo, *_r) in enumerate(self.mensagens(pasta)):
                    if n is not None and autor == self.t["usuario"] and texto in corpo:
                        localizadas.setdefault(i, (pasta, f"M{n}-{codigo}", pos))
                        break
        faltam = [i for i in range(1, len(textos) + 1) if i not in localizadas]
        if faltam:
            self.falha("F9", f"mensagens do roteiro não encontradas no documento 2: {faltam}")
            return
        pasta = localizadas[1][0]
        if any(localizadas[i][0] != pasta for i in localizadas):
            self.falha("F9", "as mensagens do roteiro estão em conversas diferentes")
            return
        msgs = self.mensagens(pasta)
        d2 = le(pasta / self.t["d2"])
        # R53: a conversa do roteiro passou pelo redator, e as verificações globais não valem por outra conversa.
        for nome in ("d3", "d7"):
            if not (pasta / self.t[nome]).exists():
                self.falha("F9", f"a conversa do roteiro não tem {self.t[nome]}")
        a = r["assercoes"]["documento_2"]
        for s in a["contem"]:
            if s not in d2:
                self.falha("F9", f"documento 2 sem {s!r}")
        if a.get("contem_oculto") and fixos["oculto"] not in d2:
            self.falha("F9", f"documento 2 sem {fixos['oculto']}")
        for s in a["nao_contem"]:
            if s in d2:
                self.falha("F9", f"documento 2 contém {s!r}")
        alvo = a["linha_de_ferramenta_contem"]
        if not [l for l in d2.split("\n") if l.startswith(fixos["ferramenta"]) and alvo in l]:
            self.falha("F9", f"documento 2 sem linha que começa com {fixos['ferramenta']!r} e contém {alvo!r}")
        # Imagem: quando o documento 2 tem o texto fixo, ele fica na mensagem do roteiro que levou a imagem.
        n_imagem = r["imagem_na_mensagem"]
        corpo_imagem = msgs[localizadas[n_imagem][2]][3]
        com_imagem = [m for m in msgs if fixos["imagem"] in m[3]]
        if fixos["imagem"] in corpo_imagem:
            pass
        elif com_imagem:
            self.falha("F9", f"o texto {fixos['imagem']} aparece fora da mensagem {n_imagem} do roteiro")
        else:
            self.aviso("F9", f"sem {fixos['imagem']} no documento 2: a imagem não foi anexada")
        for nome, chave in (("d4", "documento_4"), ("d6", "documento_6"), ("d5", "documento_5")):
            regra = r["assercoes"][chave]
            origens = {localizadas[regra["origem_na_mensagem"]][1]}
            extra = regra.get("ou_na_mensagem_da_ia_com_a_ferramenta")
            if extra:
                pos = localizadas[regra["origem_na_mensagem"]][2]
                for n, codigo, autor, corpo, *_r in msgs[pos + 1:]:
                    if autor == self.t["usuario"]:
                        break
                    if autor in self.t["ias"] and any(l.startswith(fixos["ferramenta"]) and extra in l
                                                      for l in corpo.split("\n")):
                        origens.add(f"M{n}-{codigo}")
            tipo = re.compile(r"^" + regra["tipo"] + r"\d+-")
            candidatos = [i for i in self.itens(nome)
                          if tipo.match(i["id"]) and any(re.search(r"(?<![\w-])" + re.escape(o) + r"(?![\w-])",
                                                                   i["campos"].get(self.t["origem"], ""))
                                                         for o in origens)]
            if not candidatos:
                self.falha("F9", f"{self.t[nome]} sem item {regra['tipo']} com origem em {sorted(origens)}")
            elif regra.get("texto_contem") and not any(self.sentido_esperado(i["texto"], regra) for i in candidatos):
                # R41 e A33: o item precisa registrar a decisão da mensagem, e não a decisão contrária.
                self.falha("F9", f"{self.t[nome]} sem item {regra['tipo']} com a decisão do roteiro, sem inversão")

    def sentido_esperado(self, texto, regra):
        """O texto registra a decisão do roteiro: 1 das palavras esperadas está em uma oração sem inversão. O texto é
        lido por frases, separadas por ponto, e cada frase por orações, separadas pela vírgula e pelas conjunções
        do roteiro. O que vem entre parênteses ou depois de dois-pontos fica na oração dele, como em "azul
        (rejeitado)" e em "azul: descartado". Uma
        oração está invertida quando tem 1 das inversões do roteiro, que negam o verbo da decisão ("não será usada",
        "não será azul") ou a própria cor ("sem azul", "em vez de azul", "não azul"). A oração sem verbo herda a
        inversão da oração anterior da mesma frase, como em "não usar vermelho e azul", e a herança acaba no fim da
        frase, como em "Não usar vermelho. Azul.". A negação de outra oração não conta, como em "usar azul e não usar
        vermelho" e em "não mudar a decisão de usar azul"."""
        texto = " ".join(texto.lower().split())
        esperadas = regra["texto_contem"][self.idioma]
        inversoes = [re.compile(x) for x in regra.get("inversoes", {}).get(self.idioma, [])]
        verbo = re.compile(regra.get("verbos", {}).get(self.idioma) or r"(?!)")
        separador = regra.get("oracoes", {}).get(self.idioma) or ","
        for frase in re.split(r"[.!?;]", texto):
            anterior = False
            for oracao in re.split(separador, frase):
                invertida = any(x.search(oracao) for x in inversoes) or (anterior and not verbo.search(oracao))
                if not invertida and any(re.search(r"\b%s\b" % re.escape(p), oracao) for p in esperadas):
                    return True
                anterior = invertida if oracao.strip() else anterior
        return False

    def f10(self):
        permitidos = {self.t[n] for n in ("d1", "d4", "d5", "d6")}
        for p in self.pasta.iterdir():
            antigo = p.is_file() and (p.name == "index.md" or (p.name.startswith("handoff-") and p.suffix == ".md"))
            if p.name == self.t["conversas"] and p.is_dir():
                continue
            if not ((p.is_file() and p.name in permitidos) or antigo):
                self.falha("F10", f"arquivo fora do Anexo E na raiz: {p.name}")
        nos_conversas = {self.t[n] for n in ("d2", "d3", "d7")}
        for pasta in self.pastas_de_conversa():
            for p in pasta.iterdir():
                if not (p.is_file() and p.name in nos_conversas):
                    self.falha("F10", f"arquivo fora do Anexo E em {pasta.name}: {p.name}")
        base = self.pasta / self.t["conversas"]
        if base.is_dir():
            for p in base.iterdir():
                if not p.is_dir():
                    self.falha("F10", f"arquivo fora do Anexo E em {self.t['conversas']}/: {p.name}")

    # --- execução ---------------------------------------------------------------------------------------------
    def roda(self):
        verificacoes = [("F1", self.f1), ("F2", self.f2), ("F3", self.f3), ("F4", self.f4), ("F5", self.f5), ("F6", self.f6),
                        ("F7", self.f7), ("F8", self.f8), ("F9", self.f9), ("F10", self.f10)]
        for nome, funcao in verificacoes:
            if nome == "F9" and not self.roteiro:
                self.resultados[nome] = self.t["nao_se_aplica"]
                continue
            try:
                funcao()
            except Exception as erro:  # noqa: BLE001
                self.falha(nome, f"erro na verificação: {erro!r}")
            if nome in self.sem_objeto and nome not in self.falhas:
                self.resultados[nome] = self.t["nao_se_aplica"]
                continue
            self.resultados[nome] = "reprovada" if nome in self.falhas else "aprovada"
        rodadas = [n for n, r in self.resultados.items() if r != self.t["nao_se_aplica"]]
        aprovadas = [n for n in rodadas if self.resultados[n] == "aprovada"]
        reprovadas = [n for n in rodadas if self.resultados[n] == "reprovada"]
        for nome, _ in verificacoes:
            print(f"{nome}: {self.resultados[nome]}")
            for mensagem in self.falhas.get(nome, []):
                print(f"  - {mensagem}")
            for mensagem in self.avisos.get(nome, []):
                print(f"  - aviso: {mensagem}")
        print(f"verificações rodadas: {len(rodadas)}, aprovadas: {len(aprovadas)}, reprovadas: {len(reprovadas)}")
        return 0 if not reprovadas else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--idioma", choices=["pt-br", "en"], required=True)
    ap.add_argument("--roteiro")
    ap.add_argument("--conversa")
    args = ap.parse_args()
    if not Path(args.pasta).is_dir():
        print(f"pasta inexistente: {args.pasta}")
        return 2
    return Conferencia(args.pasta, args.idioma, args.roteiro, args.conversa).roda()


if __name__ == "__main__":
    sys.exit(main())
