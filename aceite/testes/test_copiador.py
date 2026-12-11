"""Testes de aceite T20 a T28 e T58 (conversa integral, documento 2). Critério congelado de U2 (SPEC.md, 5.4), com
T58 da marca criterios-v3.0.0-8.

Os testes de S1 vêm dos testes de aceite do anth 2.1.0 e os de S2 dos do openai 2.1.0, na marca de critérios de cada
um, com a cópia feita por uma rodada pelo limite (C31) no lugar do comando de cópia da versão 2.x.
"""
import copy
import hashlib
import json
import re
import sqlite3
import threading
import time
import unittest

from apoio import (CASOS, IDIOMA, TEXTO, CasoDeAceite, assistente, caso, casos_b1, corpo_do_documento_2, entrada_b5,
                   json_de, le, mensagens, registros_de, rollout_de_thread, sem_hora_do_historico, troca_codigo,
                   usuario)
from test_gatilho import altera_formato


def item_usuario(ident, texto):
    return {"id": ident, "type": "userMessage", "content": [{"type": "text", "text": texto}]}


def turno(ident, itens, inicio, status="completed", **extra):
    return dict({"id": ident, "startedAt": inicio, "status": status, "items": itens}, **extra)


class Copiador(CasoDeAceite):
    def esperado(self, c, chave="esperado"):
        return le(c.caso["pasta"] / c.caso[chave].format(idioma=IDIOMA))

    def d2(self, c, requisito):
        self.assertTrue(c.d(2).is_file(), requisito + ": documento 2 ausente")
        return le(c.d(2))

    def acrescenta_turno(self, amb, c, t):
        amb.acrescenta_turno_codex(c.conversa, t)
        amb.acrescenta_rollout(c.rollout, rollout_de_thread({"turns": [t]}))

    # --- R20 ---------------------------------------------------------------------------------------------------
    def test_R20_duas_rodadas_acrescentam_so_o_novo(self):
        """T20: 2 rodadas com cada caso B1. A 2ª acrescenta só a mensagem 6 do caso, e os bytes anteriores ficam
        iguais. Uma verificação sem linhas novas não muda o documento."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                self.sucesso(amb.rodada(c), "R20")
                antes = self.d2(c, "R20").encode("utf-8")
                amb.acrescenta_segunda_rodada(c)
                self.sucesso(amb.rodada(c), "R20")
                depois = c.d(2).read_bytes()
                self.assertEqual(sha256_bytes(depois[:len(antes)]), sha256_bytes(antes), "R20: bytes anteriores mudaram")
                self.assertEqual(sem_hora_do_historico(depois[len(antes):].decode("utf-8").strip() + "\n", c.caso),
                                 self.esperado(c, "esperado_segunda_rodada").lstrip("\n"), "R20")
                amb.rodada(c)
                self.assertEqual(c.d(2).read_bytes(), depois, "R20: verificação sem linhas novas mudou o documento")

    def test_R20_espera_o_historico_parar_de_crescer(self):
        """T20 (C12): registros gravados logo depois do início da verificação entram na mesma cópia."""
        c = self.amb.instala("s1")
        novo = registros_de(CASOS / "b1" / "s1" / "segunda-rodada.jsonl")

        def acrescenta():
            for n in range(12):
                time.sleep(0.05)
                registro = dict(novo[0], uuid="crescimento-%d" % n, message={"role": "user", "content": "acréscimo %d" % n})
                self.amb.acrescenta_claude(c.conversa, [registro])

        t = threading.Thread(target=acrescenta)
        t.start()
        r = self.amb.rodada(c, escala="0.5")
        t.join()
        self.sucesso(r, "R20")
        self.assertIn("acréscimo 11", self.d2(c, "R20"), "R20: a verificação não esperou o arquivo parar de crescer")

    def test_R20_ancora_ausente_continua_pela_data(self):
        """T20, caso de borda: sem o registro da âncora, o copiador continua pelos registros posteriores à última
        mensagem copiada e anota o fato em `observacoes`. O histórico reescrito fica menor que a posição gravada, para
        que a verificação recomece do início (caso de borda de R09) e a rodada aconteça."""
        sessao = "aaaa5555-0000-4000-8000-000000000005"
        anterior = "Anterior. " + "Texto da mensagem copiada antes de o histórico ser reescrito. " * 8
        c = self.amb.conversa_claude(sessao, [usuario("antes", anterior, "2026-03-14T15:00:00.000Z")])
        self.amb.rodada(c)
        antes = self.d2(c, "R20").encode("utf-8")
        tamanho = c.historico.stat().st_size
        self.amb.grava_claude(sessao, [usuario("depois", "Posterior", "2026-03-14T15:01:01.000Z")])
        self.assertLess(c.historico.stat().st_size, tamanho, "caso de teste: o histórico reescrito deve ser menor")
        self.amb.rodada(c)
        texto = le(c.d(2))
        self.assertTrue(texto.encode("utf-8").startswith(antes), "R20")
        self.assertIn("## M2-aaaa5555 · ", texto, "R20")
        self.assertEqual(texto.count("Posterior"), 1, "R20")
        self.assertTrue(any(l.get("conversa") == sessao and l.get("observacoes") for l in self.amb.rodadas()),
                        "R20: âncora ausente sem observação")

    def test_R20_ancora_ausente_sem_hora_falha(self):
        """T20, caso de borda: no histórico sem hora por linha (caso B1 de S3), sem o registro da âncora, a rodada
        falha com o motivo `âncora não encontrada`, e o documento 2 fica como estava."""
        amb = self.novo_ambiente()
        c = amb.instala("s3")
        self.sucesso(amb.rodada(c), "R20")
        self.d2(c, "R20")
        antes = c.d(2).read_bytes()
        con = sqlite3.connect(str(c.historico))
        try:
            ultimo = con.execute("SELECT max(rowid) FROM cursorDiskKV").fetchone()[0]
        finally:
            con.close()
        amb.acrescenta_segunda_rodada(c)
        con = sqlite3.connect(str(c.historico))
        try:
            con.execute("DELETE FROM cursorDiskKV WHERE rowid <= ?", (ultimo,))
            con.commit()
        finally:
            con.close()
        amb.rodada(c)
        self.assertEqual(c.d(2).read_bytes(), antes, "R20: o documento 2 mudou sem a âncora")
        falhas = [l for l in amb.rodadas() if l.get("conversa") == c.conversa and l.get("resultado") == TEXTO["res_falhou"]]
        motivo = falhas[-1].get("motivo", "") if falhas else ""
        self.assertTrue("âncora não encontrada" in motivo or "anchor not found" in motivo,
                        "R20: falha sem o motivo `âncora não encontrada`: " + motivo)

    # --- R21 ---------------------------------------------------------------------------------------------------
    def test_R21_cabecalho_e_corpo_literal_de_cada_caso_b1(self):
        """T21: o documento 2 tem o cabeçalho do Anexo E e o corpo igual à saída literal esperada de cada caso B1."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                self.sucesso(amb.rodada(c), "R21")
                texto = self.d2(c, "R21")
                cabecalho = ("# %s · %s\n\n- %s: %s\n- %s: %s\n- %s: %s\n- %s: +00:00\n\n" % (
                    TEXTO["titulo_d2"], c.codigo, TEXTO["conversa"], c.conversa, TEXTO["ferramenta_rotulo"],
                    c.ferramenta, TEXTO["pasta_do_projeto"], amb.projeto, TEXTO["fuso"]))
                self.assertTrue(texto.startswith(cabecalho), "R21: cabeçalho\n" + texto[:400])
                self.assertEqual(sem_hora_do_historico(corpo_do_documento_2(texto), c.caso), self.esperado(c),
                                 "R21: corpo")

    def test_R21_titulo_no_texto_nao_e_cabecalho(self):
        """T21: uma resposta com linhas "## " não quebra a numeração nem a retomada (achado do aceite do anth)."""
        sessao = "aaaa6666-0000-4000-8000-000000000006"
        com_titulos = "Resumo da skill.\n\n## O que a skill produz\n\nOs 7 documentos.\n\n## Como a skill roda\n\nNo fim."
        c = self.amb.conversa_claude(sessao, [usuario("u1", "Explique a skill.", "2026-03-14T15:00:00.000Z"),
                                              assistente("a1", com_titulos, "2026-03-14T15:00:05.000Z")])
        self.amb.rodada(c)
        antes = self.d2(c, "R21").encode("utf-8")
        self.assertIn(com_titulos, antes.decode("utf-8"), "R21")
        self.amb.acrescenta_claude(sessao, [usuario("u2", "Obrigado.", "2026-03-14T15:01:00.000Z")])
        self.amb.rodada(c)
        depois = le(c.d(2))
        self.assertTrue(depois.encode("utf-8").startswith(antes), "R21")
        self.assertEqual(depois.count("## M3-aaaa6666 · "), 1, "R21")
        self.assertEqual(depois.count("Obrigado."), 1, "R21")
        self.assertEqual([m[0] for m in mensagens(depois)], ["M1-aaaa6666", "M2-aaaa6666", "M3-aaaa6666"], "R21")

    def test_R21_usuario_vazio_depois_dos_lembretes(self):
        """T21, caso de borda: um registro do usuário vazio depois de tirar os lembretes não vira mensagem."""
        sessao = "aaaa7777-0000-4000-8000-000000000007"
        c = self.amb.conversa_claude(sessao, [
            usuario("vazio", "<system-reminder>interno</system-reminder>", "2026-03-14T15:00:00.000Z"),
            usuario("real", "Pedido real", "2026-03-14T15:00:01.000Z")])
        self.amb.rodada(c)
        texto = self.d2(c, "R21")
        self.assertEqual(len(mensagens(texto)), 1, "R21")
        self.assertIn("<!-- registros: real real -->", texto, "R21")

    # --- R22 ---------------------------------------------------------------------------------------------------
    def test_R22_uma_linha_por_ferramenta_sem_resultado(self):
        """T22: linha `Ferramenta: <nome> · <alvo>`, com o alvo cortado em 120 caracteres, sem o resultado; sem alvo,
        só o nome; o alvo passa pela ocultação de R23, com o caso B2 do valor sintético."""
        sessao = "aaaa8888-0000-4000-8000-000000000008"
        longo = "x" * 200
        b2 = next(c for c in json_de(CASOS / "b2" / "ocultacao.json")["casos"]
                  if c["texto"].startswith("a senha do servidor") and c["ocultos"])
        comando = "echo " + b2["texto"]
        c = self.amb.conversa_claude(sessao, [
            usuario("u1", "oi", "2026-03-14T15:00:00.000Z"),
            assistente("a1", [
                {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": longo}},
                {"type": "tool_use", "id": "t2", "name": "Read", "input": {"file_path": "/tmp/a.txt"}},
                {"type": "tool_use", "id": "t3", "name": "Glob", "input": {"pattern": "**/*.py"}},
                {"type": "tool_use", "id": "t4", "name": "WebFetch", "input": {"url": "https://exemplo.test/p"}},
                {"type": "tool_use", "id": "t5", "name": "Skill", "input": {"skill": "hopper-documentation"}},
                {"type": "tool_use", "id": "t6", "name": "Semalvo", "input": {}},
                {"type": "tool_use", "id": "t7", "name": "Bash",
                 "input": {"command": comando, "description": b2["texto"]}}],
                "2026-03-14T15:00:01.000Z"),
            {"type": "user", "uuid": "u2", "timestamp": "2026-03-14T15:00:02.000Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": "RESULTADO-QUE-NAO-ENTRA"}]}}])
        self.amb.rodada(c)
        texto = self.d2(c, "R22")
        f = TEXTO["ferramenta"]
        for linha in (f + "Bash · " + "x" * 120 + "\n", f + "Read · /tmp/a.txt\n", f + "Glob · **/*.py\n",
                      f + "WebFetch · https://exemplo.test/p\n", f + "Skill · hopper-documentation\n", f + "Semalvo\n",
                      f + "Bash · " + b2["texto"].replace(b2["ocultos"][0], TEXTO["oculto"]) + "\n"):
            self.assertIn(linha, texto, "R22")
        self.assertNotIn("x" * 121, texto, "R22")
        self.assertNotIn("RESULTADO-QUE-NAO-ENTRA", texto, "R22")
        self.assertNotIn(b2["ocultos"][0], texto, "R22")

    # --- R23 ---------------------------------------------------------------------------------------------------
    def test_R23_oculta_senhas_tokens_e_chaves(self):
        """T23: todos os casos B2 (classe Masking da v0.1.1 e os 3 casos da spec), pela cópia."""
        casos = json_de(CASOS / "b2" / "ocultacao.json")
        registros, esperados = [], []
        n = 0
        for tipo, lista in (("caso", casos["casos"]), ("aninhado", casos["json_aninhado"]),
                            ("inteiro", casos["tokens_inteiros"]), ("spec", casos["casos_da_spec"])):
            for c in lista:
                n += 1
                texto = c if tipo == "inteiro" else c["texto"]
                registros.append(usuario("u%d" % n, texto, "2026-03-14T%02d:%02d:%02d.000Z" % (15 + n // 3600,
                                                                                               n // 60 % 60, n % 60)))
                esperados.append((tipo, c))
        sessao = "aaaa9999-0000-4000-8000-000000000009"
        conversa = self.amb.conversa_claude(sessao, registros)
        self.amb.rodada(conversa)
        partes = mensagens(self.d2(conversa, "R23"))
        self.assertEqual(len(partes), len(esperados), "R23")
        for (_, _, _, corpo), (tipo, c) in zip(partes, esperados):
            corpo = corpo.strip()
            if tipo == "caso":
                for oculto in c["ocultos"]:
                    self.assertNotIn(oculto, corpo, "R23: " + c["texto"])
                for mantido in c["mantidos"]:
                    self.assertIn(mantido, corpo, "R23: " + c["texto"])
            elif tipo == "aninhado":
                for oculto in c["ocultos"]:
                    self.assertNotIn(oculto, corpo, "R23")
                decodificado = corpo
                for _ in range(c["profundidade"]):
                    decodificado = json.loads(decodificado)
                self.assertEqual(decodificado["note"], "visible", "R23")
            elif tipo == "inteiro":
                self.assertEqual(corpo, TEXTO["oculto"], "R23: %r" % c)
            else:
                self.assertEqual(corpo, c["esperado_" + IDIOMA], "R23")

    def test_R23_saida_bruta_sem_segredo(self):
        """T23: a saída bruta do redator passa pela ocultação, porque a ferramenta pode escrever um segredo na saída
        padrão ou na saída de erro."""
        b2 = json_de(CASOS / "b2" / "ocultacao.json")["casos_da_spec"][0]
        segredos = [p for p in b2["texto"].split() if p not in b2["esperado_pt-br"].split()]
        self.assertTrue(segredos, "R23: caso B2 sem valor oculto")
        c = self.amb.instala("s1")
        resposta = json_de(CASOS / "redator" / c.caso["resposta"])
        if isinstance(resposta.get("resposta"), str):
            resposta = json_de(CASOS / "redator" / resposta["resposta"])
        de = re.search(r"M\d+-([0-9a-f]{8,12})", json.dumps(resposta)).group(1)
        resposta = troca_codigo(resposta, de, c.codigo)
        resposta["resumo"] = b2["texto"][:80]
        r = self.amb.rodada(c, respostas=[self.amb.resposta_objeto({"resposta": resposta, "stderr": b2["texto"]})])
        self.sucesso(r, "R23")
        saidas = sorted((self.amb.dados / "saidas").glob("*.log"))
        self.assertTrue(saidas, "R23: saída bruta da rodada")
        for caminho in saidas:
            for segredo in segredos:
                self.assertNotIn(segredo, le(caminho), "R23: segredo na saída bruta")

    def test_R23_ocultacao_em_tempo_linear(self):
        """T23: os 8 textos longos da classe Masking, cada rodada em menos de 2 segundos."""
        textos = ("A" * 200000, "token" * 40000, "\\" * 100000 + '"', ("n" * 50 + "=") * 4000,
                  "password" * 25000 + "=v", "a." * 100000, "eyJhIjoxfQ." * 20000,
                  "-----BEGIN A PRIVATE KEY-----\n" * 7000)
        for n, texto in enumerate(textos):
            sessao = "cccc%04d-0000-4000-8000-000000000001" % n
            c = self.amb.conversa_claude(sessao, [usuario("tempo-%d" % n, texto, "2026-03-14T15:00:00.000Z")])
            inicio = time.monotonic()
            r = self.amb.rodada(c)
            self.assertLess(time.monotonic() - inicio, 2, "R23: " + texto[:20])
            self.sucesso(r, "R23")
            self.assertTrue(c.d(2).is_file(), "R23")

    # --- R24 ---------------------------------------------------------------------------------------------------
    def test_R24_inclui_mensagens_respostas_planos_relatos_interrupcoes_e_anexos_s1(self):
        """T24 em S1: caso B1 do anth e os casos herdados de respostas a perguntas, plano aprovado, mensagens na fila
        e arquivo anexado."""
        c = self.amb.instala("s1")
        self.amb.rodada(c)
        texto = self.d2(c, "R24")
        a = TEXTO["autores"]
        for autor in (a["usuario"], "Claude", a["agente"]):
            self.assertIn(" · " + autor + "\n", texto, "R24: autor " + autor)
        self.assertIn(" · %s\n<!-- registros: u6 u6 -->\n\n%s\n" % (a["evento"], TEXTO["interrupcao"]), texto, "R24")
        self.assertIn(TEXTO["imagem"], texto, "R24")
        self.assertIn("Fica pendente escolher o formato do gráfico.", texto, "R24")
        sessao = "aaaa2222-0000-4000-8000-000000000002"
        c = self.amb.conversa_claude(sessao, [
            usuario("u1", "início", "2026-09-28T10:00:00.000Z"),
            {"type": "user", "uuid": "r1", "timestamp": "2026-09-28T10:00:10.000Z",
             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "q1", "content": "answered"}]},
             "toolUseResult": {"questions": [], "answers": {"Which model?": "Luna"},
                               "annotations": {"Which model?": {"notes": "only for now"}}}},
            {"type": "user", "uuid": "p1", "timestamp": "2026-09-28T10:00:11.000Z",
             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "p1", "content": "approved"}]},
             "toolUseResult": {"plan": "# Plan\nStep one.", "filePath": "/p.md"}},
            {"type": "user", "uuid": "p2", "timestamp": "2026-09-28T10:00:12.000Z",
             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "p2", "is_error": True,
                                                      "content": "no"}]},
             "toolUseResult": {"plan": "# Rejected plan"}},
            {"type": "attachment", "uuid": "f1", "timestamp": "2026-09-28T10:00:13.000Z",
             "attachment": {"type": "queued_command", "prompt": "Also send it on Tuesdays.", "commandMode": "prompt",
                            "origin": {"kind": "human"}}},
            {"type": "attachment", "uuid": "f2", "timestamp": "2026-09-28T10:00:14.000Z",
             "attachment": {"type": "queued_command", "prompt": [{"type": "text", "text": "And keep it short."}],
                            "commandMode": "prompt"}},
            {"type": "attachment", "uuid": "f3", "timestamp": "2026-09-28T10:00:15.000Z",
             "attachment": {"type": "queued_command", "prompt": "<task-notification>done</task-notification>",
                            "commandMode": "task-notification"}},
            usuario("u9", [{"type": "text", "text": "veja o arquivo"},
                           {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                           "data": "JVBER"}, "title": "relatorio.pdf"}],
                    "2026-09-28T10:00:16.000Z")], data="2026-09-28")
        self.amb.rodada(c)
        texto = self.d2(c, "R24")
        self.assertIn(" · %s\n<!-- registros: r1 r1 -->\n\n- Which model? → Luna (only for now)\n" % a["resposta"], texto,
                      "R24: resposta a pergunta estruturada")
        self.assertIn(" · %s\n<!-- registros: p1 p1 -->\n\n# Plan\nStep one.\n" % a["plano_aprovado"], texto,
                      "R24: plano aprovado")
        self.assertNotIn("Rejected plan", texto, "R24")
        self.assertIn("Also send it on Tuesdays.", texto, "R24")
        self.assertIn("And keep it short.", texto, "R24")
        self.assertNotIn("task-notification", texto, "R24")
        self.assertIn(TEXTO["arquivo"] + "relatorio.pdf]", texto, "R24")

    def test_R24_inclui_mensagens_planos_eventos_e_anexos_s2(self):
        """T24 em S2: caso B1 do openai, com usuário durante o trabalho, planos, interrupção, falha de turno e todos os
        anexos."""
        c = self.amb.instala("s2")
        self.amb.rodada(c)
        texto = self.d2(c, "R24")
        a = TEXTO["autores"]
        for autor in (a["usuario"], "Codex", a["plano"], a["evento"]):
            self.assertIn(" · " + autor + "\n", texto, "R24: autor " + autor)
        self.assertIn("1. Listar formatos.\n2. Comparar.", texto, "R24")
        anexo = item_usuario("anexos", "Confira os anexos.")
        anexo["content"] += [{"type": "image", "url": "data:image/png;base64,U0lOVEVUSUNP"},
                             {"type": "localImage", "path": "/tmp/foto.png"}, {"type": "audio", "url": "audio-sintetico"},
                             {"type": "localAudio", "path": "/tmp/voz.wav"},
                             {"type": "mention", "name": "relatorio.pdf", "path": "/tmp/relatorio.pdf"},
                             {"type": "skill", "name": "skill-sintetica", "path": "/tmp/skill-sintetica/SKILL.md"}]
        self.acrescenta_turno(self.amb, c, turno("t6", [anexo], 1773501000, "failed",
                                                 error={"message": "erro sintético de turno"}))
        self.amb.rodada(c)
        texto = le(c.d(2))
        novo = texto[texto.index("## M15-"):]
        self.assertEqual(novo.count(TEXTO["imagem"]), 2, "R24: imagens anexadas")
        self.assertEqual(novo.count(TEXTO["audio"]), 2, "R24: áudios anexados")
        self.assertIn(TEXTO["arquivo"] + "relatorio.pdf]", novo, "R24")
        self.assertIn(TEXTO["skill"] + "skill-sintetica]", novo, "R24")
        self.assertNotIn("U0lOVEVUSUNP", novo, "R24")
        self.assertIn(TEXTO["falha_de_turno"] + "erro sintético de turno", novo, "R24")

    def test_R24_inclui_os_tipos_de_cada_caso_b1(self):
        """T24: em cada caso B1, o documento 2 tem a mensagem do usuário, a resposta da IA com o autor da ferramenta,
        a imagem anexada e a linha de ferramenta com nota.txt."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                amb.rodada(c)
                texto = self.d2(c, "R24")
                self.assertIn(" · " + c.autor + "\n", texto, "R24")
                self.assertIn("sitema", texto, "R24")
                self.assertIn(TEXTO["imagem"], texto, "R24")
                self.assertRegex(texto, r"(?m)^" + re.escape(TEXTO["ferramenta"]) + r".*nota\.txt", "R24")

    # --- R25 ---------------------------------------------------------------------------------------------------
    def test_R25_exclui_o_que_nao_e_conversa_s1(self):
        """T25 em S1: lembretes, saídas de gatilho, notificações, ecos de comando, resumos de compactação, subagentes,
        raciocínio e resultados de ferramenta ficam fora."""
        c = self.amb.instala("s1")
        self.amb.rodada(c)
        texto = self.d2(c, "R25")
        for proibido in ("lembrete interno", "system-reminder", "task-notification", "tarefa concluída",
                         "Resumo da compactação", "texto de subagente", "raciocínio interno", "File created"):
            self.assertNotIn(proibido, texto, "R25: " + proibido)
        sessao = "aaaa3333-0000-4000-8000-000000000003"
        c = self.amb.conversa_claude(sessao, [
            usuario("h1", [{"type": "text", "text": "<user-prompt-submit-hook>saída do gatilho</user-prompt-submit-hook>"}],
                    "2026-03-14T15:00:00.000Z"),
            usuario("c1", [{"type": "text", "text": "<command-name>/clear</command-name><command-message>clear</command-message>"}],
                    "2026-03-14T15:00:01.000Z"),
            usuario("c2", [{"type": "text", "text": "<local-command-stdout>eco do comando</local-command-stdout>"}],
                    "2026-03-14T15:00:02.000Z"),
            usuario("u2", "mensagem real", "2026-03-14T15:00:03.000Z")])
        self.amb.rodada(c)
        texto = self.d2(c, "R25")
        for proibido in ("saída do gatilho", "command-name", "eco do comando"):
            self.assertNotIn(proibido, texto, "R25: " + proibido)
        self.assertIn("mensagem real", texto, "R25")
        self.assertEqual(len(mensagens(texto)), 1, "R25")

    def test_R25_exclui_o_que_nao_e_conversa_s2(self):
        """T25 em S2: marcadores de contexto, tipos excluídos e resultados de ferramenta ficam fora."""
        c = self.amb.instala("s2")
        marcadores = ["# AGENTS.md instructions", "<environment_context>", "<user_instructions>",
                      "<external_codex_apps_open_page>", "<turn_aborted>", "<subagent_notification>"]
        excluidos = ["reasoning", "functionCallOutput", "hookPrompt", "contextCompaction", "subAgentActivity", "sleep",
                     "enteredReviewMode", "exitedReviewMode"]
        itens = [item_usuario("ctx%d" % n, "  " + m + " EXCLUIR-MARCADOR-%d" % n) for n, m in enumerate(marcadores)]
        itens += [{"id": "ex%d" % n, "type": tipo, "text": "EXCLUIR-TIPO-%d" % n, "output": "EXCLUIR-TIPO-%d" % n}
                  for n, tipo in enumerate(excluidos)]
        itens.append(item_usuario("preservar", "Mensagem real preservada."))
        self.acrescenta_turno(self.amb, c, turno("t6", itens, 1773501000))
        self.amb.rodada(c)
        texto = self.d2(c, "R25")
        self.assertIn("Mensagem real preservada.", texto, "R25")
        for s in ("EXCLUIR-MARCADOR-", "EXCLUIR-TIPO-", "raciocínio interno", "regras do projeto"):
            self.assertNotIn(s, texto, "R25: " + s)
        self.assertNotRegex(texto, re.compile(r"^nota\.txt$", re.M), "R25: saída de comando no documento")

    def test_R25_exclui_resultados_e_raciocinio_de_cada_caso_b1(self):
        """T25: em cada caso B1, os textos que o caso marca como excluídos não aparecem no documento 2."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                amb.rodada(c)
                texto = self.d2(c, "R25")
                for proibido in c.caso.get("excluidos", []):
                    self.assertNotIn(proibido, texto, "R25: " + proibido)

    # --- R26 ---------------------------------------------------------------------------------------------------
    def test_R26_registros_repetidos_de_conversa_bifurcada_s1(self):
        """T26, caso herdado test_fork_and_rewritten_records do anth: o registro repetido entra 1 vez."""
        sessao = "aaaa4444-0000-4000-8000-000000000004"
        original = usuario("u-1", "Earlier decision: weekly report.", "2026-09-28T09:00:00.000Z")
        de_novo = dict(original, timestamp="2026-09-28T09:00:01.000Z")
        proprio = usuario("u-2", "New request in the fork.", "2026-09-28T10:00:00.000Z")
        origem = "origem00-0000-4000-8000-000000000000"
        c = self.amb.conversa_claude(sessao, [dict(original, sessionId=origem), dict(de_novo, sessionId=origem), proprio],
                                     data="2026-09-28")
        linhas = c.historico.read_text(encoding="utf-8").splitlines()
        linhas = [json.dumps(dict(json.loads(l), sessionId=origem) if n < 2 else json.loads(l)) for n, l in enumerate(linhas)]
        c.historico.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        self.amb.rodada(c)
        texto = self.d2(c, "R26")
        self.assertEqual(len(mensagens(texto)), 2, "R26")
        self.assertEqual(texto.count("Earlier decision: weekly report."), 1, "R26")
        self.assertIn("New request in the fork.", texto, "R26")

    def test_R26_conversa_bifurcada_s2(self):
        """T26, caso herdado fork.json do openai: a conversa bifurcada é identificada pelo nome do arquivo de
        transcript_path, e não pelo session_id da origem, e cada registro herdado entra 1 vez."""
        original = caso("s2")
        thread = json_de(original["pasta"] / original["app_server"])
        nova = "01a2b3c4-5d6e-7f80-9a1b-0c1d2e3f4a5b"
        fork = copy.deepcopy(thread)
        fork["thread"].update(id=nova, sessionId=original["conversa"], forkedFromId=original["conversa"])
        fork["turns"].append(turno("t6", [item_usuario("r23", "Pedido próprio do fork.")], 1773501600))
        self.amb.grava_thread_codex(thread)
        self.amb.grava_thread_codex(fork)
        rollout = self.amb.rollout_codex(nova)
        self.amb.grava_rollout(rollout, nova, rollout_de_thread(thread) + rollout_de_thread(fork))
        evento = json_de(original["pasta"] / original["fork"])
        entrada = entrada_b5("codex.json", self.amb, conversa=evento["session_id"], historico=rollout)
        self.amb.limite_baixo(1)
        self.amb.verificar(entrada, respostas=[self.amb.neutra()], extra={"CODEX_THREAD_ID": original["conversa"]})
        pasta = self.amb.doc / TEXTO["conversas"] / "2026-03-14-2e3f4a5b"
        self.assertTrue((pasta / TEXTO["d2"]).is_file(), "R26: documento 2 da conversa bifurcada")
        texto = le(pasta / TEXTO["d2"])
        self.assertIn(nova, texto, "R26")
        self.assertEqual(texto.count("Quero seguir o sitema"), 1, "R26")
        self.assertIn("M15-2e3f4a5b", texto, "R26")
        self.assertIn("Pedido próprio do fork.", texto, "R26")
        self.assertFalse((self.amb.doc / TEXTO["conversas"] / "2026-03-14-4e5f6a7b").exists(),
                         "R26: o session_id de origem foi usado para a conversa bifurcada")

    # --- R27 ---------------------------------------------------------------------------------------------------
    def test_R27_le_cada_superficie_e_confere_o_formato(self):
        """T27: o programa lê o histórico de cada caso B1 na fonte do Anexo I. Com o formato alterado, não copia."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                amb.rodada(c)
                self.assertEqual(sem_hora_do_historico(corpo_do_documento_2(self.d2(c, "R27")), c.caso),
                                 self.esperado(c), "R27")
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                altera_formato(amb, c)
                amb.rodada(c)
                self.assertFalse(amb.doc.exists(), "R27: cópia de um histórico de formato não reconhecido")
                self.assertEqual(amb.chamadas(), [], "R27")

    # --- R28 ---------------------------------------------------------------------------------------------------
    def test_R28_hora_da_primeira_verificacao_quando_o_historico_nao_tem_hora(self):
        """T28, caso B1 de S4: sem hora por linha, a hora do cabeçalho é a da 1ª verificação que leu a linha. Lidas
        depois do turno, as linhas trazem o fato no campo `motivo` do registro de verificações. A verificação que lê
        só o turno que acabou de terminar deixa o campo vazio."""
        if "s4" not in casos_b1():
            self.fail("R28: caso B1 de S4 ausente")
        c = self.amb.instala("s4")
        # A resposta neutra conclui a rodada do pedido do histórico (R17), para que o campo `motivo` não traga uma
        # falha do redator.
        self.sucesso(self.amb.verificar(c.entrada(), respostas=[self.amb.neutra()]), "R28")
        primeira = [l for l in self.amb.verificacoes() if l.get("tipo") == "verificacao"]
        self.assertTrue(primeira, "R28")
        # Caso de borda: a 1ª verificação lê de uma vez os 6 turnos do caso, cujos gatilhos não rodaram.
        self.assertTrue(primeira[0].get("motivo"), "R28: linhas lidas depois do turno sem o fato no campo `motivo`")
        hora = primeira[0]["data"][:16].replace("T", " ")
        time.sleep(1.1)
        self.amb.rodada(c)
        cabecalhos = [m[1] for m in mensagens(self.d2(c, "R28"))]
        self.assertTrue(cabecalhos, "R28")
        for cab in cabecalhos:
            self.assertTrue(cab.startswith(hora), "R28: %r não começa com a hora da 1ª verificação %r" % (cab, hora))
        # Controle: a verificação seguinte lê só o turno da 2ª rodada, logo depois do fim dele.
        self.amb.acrescenta_segunda_rodada(c)
        self.sucesso(self.amb.verificar(c.entrada(), respostas=[self.amb.neutra()]), "R28")
        seguinte = [l for l in self.amb.verificacoes() if l.get("tipo") == "verificacao"]
        self.assertGreater(len(seguinte), len(primeira), "R28")
        self.assertFalse(seguinte[-1].get("motivo"), "R28: leitura tardia registrada na verificação de 1 turno novo")


def sha256_bytes(dados):
    return hashlib.sha256(dados).hexdigest()


class CopiaDoPrimeiroTurno(CasoDeAceite):
    def test_R58_copia_no_1o_turno_sem_o_redator(self):
        """T58: a 1ª verificação de uma conversa sem pasta, abaixo do limite, copia a conversa para o documento 2 com
        o corpo de T21, cria os documentos 4, 5 e 6 e põe a conversa no documento 1 sem rodada e sem resultado. Ela
        não chama o redator, mantém o volume pendente e grava a cópia com o acionamento `inicio`. A verificação seguinte,
        com mensagem nova abaixo do limite, não copia de novo."""
        for nome in ("s1", "s2"):
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                ultima = c.caso["ultima_mensagem"]
                self.sucesso(amb.verificar(c.entrada()), "R58")
                linha = [l for l in amb.verificacoes() if l.get("tipo") == "verificacao"][-1]
                self.assertEqual(linha.get("rodada"), "inicio", "R58: campo rodada do registro de verificações")
                self.assertEqual(linha.get("volume_pendente"), linha.get("tokens_estimados"), "R58: volume pendente")
                self.assertEqual(amb.chamadas(), [], "R58: a cópia chamou o redator")
                texto = le(c.d(2))
                self.assertEqual([m[0] for m in mensagens(texto)], [c.M(n) for n in range(1, ultima + 1)], "R58")
                esperado = le(c.caso["pasta"] / c.caso["esperado"].format(idioma=IDIOMA))
                self.assertEqual(sem_hora_do_historico(corpo_do_documento_2(texto), c.caso), esperado, "R58: corpo")
                for n in (3, 7):
                    self.assertFalse(c.d(n).exists(), "R58: documento %d sem o redator" % n)
                for n in (4, 5, 6):
                    self.assertTrue(amb.d(n).is_file(), "R58: documento %d" % n)
                linhas = [l for l in le(amb.d(1)).splitlines() if l.startswith("| [%s](" % c.codigo)]
                self.assertEqual(len(linhas), 1, "R58: conversa fora do documento 1")
                celulas = [x.strip() for x in linhas[0].strip().strip("|").split("|")]
                self.assertEqual(celulas[1:6], [c.ferramenta, c.data, c.M(ultima), "", ""], "R58: linha do documento 1")
                self.assertEqual([(l.get("acionamento"), l.get("etapa"), l.get("resultado")) for l in amb.rodadas()],
                                 [("inicio", "copia", TEXTO["res_concluida"])], "R58: registro de rodadas")
                if nome == "s1":
                    amb.acrescenta_claude(c.conversa, registros_de(CASOS / "b1" / "s1" / "segunda-rodada.jsonl"))
                    self.sucesso(amb.verificar(c.entrada()), "R58")
                    self.assertEqual(le(c.d(2)), texto, "R58: a 2ª verificação copiou de novo")
                    self.assertEqual(len(amb.rodadas()), 1, "R58")
                    self.assertFalse(self.ultima_rodada(amb), "R58")

    def ultima_rodada(self, amb):
        return [l for l in amb.verificacoes() if l.get("tipo") == "verificacao"][-1].get("rodada")


if __name__ == "__main__":
    unittest.main()
