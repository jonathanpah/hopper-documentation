"""Testes do executor do adaptador do Grok Build (U6). Conferem os 2 leitores fora dos casos B1 (contexto da
ferramenta, resumo de compactação, banco refeito, posição antiga, imagem só com `[Image]`, fim de turno com outro
erro), as horas de R28, o redator `grok -p` e a nova leitura de R17 durante a rodada. Só biblioteca padrão, Python 3.9."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from carregar import CASOS, EXECUTAR, IDIOMA, N, PACOTE

GROK = N.carregar_adaptador("grok-build-terminal")
PEDIDO = 'python3 "/x/skills/hopper-documentation/scripts/hopper_documentation.py" pedido'
CONVERSA = "5b1c2d3e-0000-4000-8000-00000000000a"


def usuario(texto, **extra):
    return dict({"role": "user", "content": [{"type": "text", "text": texto}],
                 "providerOptions": {"cursor": {"requestId": "r"}}}, **extra)


def assistente(*blocos):
    return {"role": "assistant", "content": list(blocos)}


def banco(caminho, *valores):
    """SQLite no formato do terminal: cursorDiskKV com JSON em texto ou bytes, e blobs binários."""
    con = sqlite3.connect(str(caminho))
    con.execute("CREATE TABLE IF NOT EXISTS cursorDiskKV (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")
    for n, valor in enumerate(valores):
        dados = valor if isinstance(valor, bytes) else json.dumps(valor, ensure_ascii=False).encode("utf-8")
        con.execute("INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)", ("agentKv:blob:%d-%d" % (n, len(dados)), dados))
    con.commit()
    con.close()
    return caminho


class Ctx:
    def __init__(self, superficie, historico, estado=None):
        self.superficie, self.historico, self.estado, self.autor = superficie, str(historico), estado or {}, "Grok"
        self.observacoes = []


class Terminal(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="grok-terminal-"))
        self.addCleanup(shutil.rmtree, str(self.pasta), True)
        self.caminho = self.pasta / "session.sqlite"

    def ident(self):
        return {"superficie": "grok-build-terminal", "historico": str(self.caminho), "conversa": CONVERSA}

    def test_contexto_resumo_e_blobs_ficam_fora(self):
        """R25 e B6: a mensagem de contexto da ferramenta e o resumo de compactação ficam fora do documento 2 e da
        contagem de turnos; os blobs binários não contam como linhas; a imagem e a lista `<image_files>` da mesma
        imagem viram 1 texto fixo; o raciocínio fica fora."""
        contexto = {"role": "user", "content": "instruções da ferramenta",
                    "providerOptions": {"cursor": {"requestContextCompleteness": {"rules": True}}}}
        resumo = usuario("[Previous conversation summary]\nresumo da conversa anterior")
        real = {"role": "user", "providerOptions": {"cursor": {"requestId": "r1"}}, "content": [
            {"type": "image", "image": {"hex": "00"}, "mimeType": "image/png"},
            {"type": "text", "text": "<image_files>\nThe following images were provided:\n1. /tmp/a.png\n\nThese files "
                                     "can be read.\n</image_files>"},
            {"type": "text", "text": "<timestamp>agora</timestamp>\n<user_query>\nOlá\n</user_query>"}]}
        resposta = assistente({"type": "reasoning", "text": "pensando"}, {"type": "text", "text": "Feito."},
                              {"type": "tool-call", "toolName": "Shell", "args": {"command": PEDIDO, "description": "Roda"}})
        resultado = {"role": "tool", "content": [{"type": "tool-result", "toolName": "Shell", "result": "ok"}]}
        banco(self.caminho, {"role": "system", "content": "sistema"}, contexto, b"\x00\xffblob", resumo, real,
              resposta, b"\x01\x02", resultado)
        leitura = GROK.ler(self.ident(), 0, {})
        self.assertEqual((leitura["linhas"], leitura["posicao"], leitura["pedidos"], leitura["motivo"]),
                         (6, 8, [""], ""))
        self.assertEqual((leitura["hora_desde"], leitura["hora_ate"]), (0, 8))
        ctx = Ctx("grok-build-terminal", self.caminho, {"horas_lidas": [[8, "2026-12-09T10:00:00+00:00"]]})
        mensagens = GROK.mensagens_da_copia(GROK.registros_da_copia(ctx), ctx)
        self.assertEqual([(m["autor"], m["texto"], m["primeiro"], m["ultimo"], m["hora"]) for m in mensagens], [
            (N.T["autores"]["usuario"], "Olá\n\n" + N.T["imagem"], "5", "5", "2026-12-09T10:00:00+00:00"),
            ("Grok", "Feito.\n\n" + N.T["ferramenta"] + "Shell · Roda", "6", "6", "2026-12-09T10:00:00+00:00")])
        self.assertEqual(GROK.ler(self.ident(), 8, {})["linhas"], 0, "R13: o 2º disparo não acha linhas novas")
        banco(self.caminho, b"\x03blob do fechamento")
        self.assertEqual(GROK.ler(self.ident(), 8, {})["linhas"], 0, "R13: blob gravado no fechamento")

    def test_banco_refeito_recomeca_do_inicio(self):
        """R09, caso de borda: o maior rowid menor que a posição gravada recomeça a leitura do início."""
        banco(self.caminho, usuario("<user_query>\nA\n</user_query>"), assistente({"type": "text", "text": "B"}))
        leitura = GROK.ler(self.ident(), 500, {})
        self.assertEqual((leitura["linhas"], leitura["posicao"], leitura["hora_desde"]), (2, 2, 0))

    def test_formato_e_historico_ausente(self):
        """C13 e R14: sem a tabela, com arquivo que não é SQLite ou com objetos JSON sem `role`, o formato não é
        reconhecido; sem o arquivo, o histórico não existe."""
        with self.assertRaises(N.HistoricoNaoEncontrado):
            GROK.ler(self.ident(), 0, {})
        self.caminho.write_bytes(b"texto que nao e sqlite\n" * 10)
        with self.assertRaises(N.FormatoNaoReconhecido):
            GROK.ler(self.ident(), 0, {})
        self.caminho.unlink()
        con = sqlite3.connect(str(self.caminho))
        con.execute("CREATE TABLE outra (valor TEXT)")
        con.commit()
        con.close()
        with self.assertRaises(N.FormatoNaoReconhecido):
            GROK.ler(self.ident(), 0, {})
        self.caminho.unlink()
        banco(self.caminho, {"papel": "user", "conteudo": "x"})
        with self.assertRaises(N.FormatoNaoReconhecido):
            GROK.ler(self.ident(), 0, {})

    def test_leitura_tardia_vai_para_o_motivo(self):
        """R28, caso de borda: 2 mensagens do usuário na parte nova mostram que o gatilho de um turno não rodou. A
        leitura que recomeça do início, com o banco refeito, não é turno perdido."""
        banco(self.caminho, usuario("<user_query>\nA\n</user_query>"), assistente({"type": "text", "text": "B"}),
              usuario("<user_query>\nC\n</user_query>"))
        self.assertEqual(GROK.ler(self.ident(), 0, {})["motivo"], N.T["motivo_leitura_tardia"])
        self.assertEqual(GROK.ler(self.ident(), 2, {})["motivo"], "")
        refeito = GROK.ler(self.ident(), 50, {})
        self.assertEqual((refeito["hora_desde"], refeito["linhas"], refeito["motivo"]), (0, 3, ""))

    def test_mensagens_que_mudaram_de_forma_nao_avancam_em_silencio(self):
        """C13 e R14: um banco só com valores binários, sem nenhuma mensagem, tem formato não reconhecido; blobs
        binários novos em um banco com mensagens continuam fora da conta, inclusive o hash de 32 bytes que começa como
        gzip (`1f 8b`), como as linhas `agentHost:*` do editor (2ª passada da revisão de U6)."""
        banco(self.caminho, b"\x0a\x20" + b"x" * 40, b"\x0a\x21" + b"y" * 40)
        with self.assertRaises(N.FormatoNaoReconhecido):
            GROK.ler(self.ident(), 0, {})
        self.caminho.unlink()
        banco(self.caminho, usuario("<user_query>\nA\n</user_query>"), b"\x0a\x20blob")
        self.assertEqual(GROK.ler(self.ident(), 1, {})["linhas"], 0)
        banco(self.caminho, b"\x1f\x8b" + bytes(range(30)), usuario("<user_query>\nB\n</user_query>"))
        leitura = GROK.ler(self.ident(), 2, {})
        self.assertEqual((leitura["linhas"], leitura["posicao"]), (1, 4))

    def test_banco_travado_nao_e_formato(self):
        """C13: o banco travado por outro processo não é formato desconhecido; a verificação grava `erro` com o
        motivo, não avança a posição e não soma volume, e a cópia falha com o mesmo motivo."""
        banco(self.caminho, usuario("<user_query>\nA\n</user_query>"))
        trava = sqlite3.connect(str(self.caminho), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        self.addCleanup(trava.close)
        with self.assertRaises(N.HistoricoOcupado):
            GROK.ler(self.ident(), 0, {})
        with self.assertRaises(N.HistoricoOcupado):
            GROK.registros_da_copia(Ctx("grok-build-terminal", self.caminho))
        ctx = Ctx("grok-build-terminal", self.caminho)
        ctx.adaptador = GROK
        with self.assertRaises(N.Falha) as erro:
            N.copiar(ctx)
        self.assertEqual(str(erro.exception), N.T["motivo_ocupado"])

    def test_verificacao_com_banco_travado_grava_erro_e_junta_os_motivos(self):
        """Anexo E: a verificação com o banco travado grava `erro`, junta o motivo da trava aos de configuração e não
        muda o estado (2ª passada da revisão de U6, achado 4)."""
        class Travado:
            def ler(self, ident, posicao, estado):
                raise N.HistoricoOcupado("database is locked")
        linha = {"motivo": "motivo de configuração", "data": N.iso(N.agora())}
        ident = {"conversa": "7a6b5c4d-0000-4000-8000-0000000000aa", "historico": "", "projeto": str(self.pasta),
                 "superficie": "grok-build-terminal", "cwd": ""}
        N.processar(ident, Travado(), {}, linha)
        self.assertEqual((linha["resultado"], linha["motivo"]),
                         (N.V_ERRO, "motivo de configuração; " + N.T["motivo_ocupado"]))
        self.assertEqual(N.ler_estado(ident["conversa"]).get("posicao"), None)

    def test_bloco_desconhecido_conta_como_texto(self):
        """R09, caso de borda: um bloco de tipo que o leitor não conhece conta os textos dele como texto, nunca 0."""
        banco(self.caminho, {"role": "user", "content": [{"type": "file", "data": "a" * 100, "name": "b.pdf"}]})
        self.assertEqual(GROK.ler(self.ident(), 0, {})["caracteres"], 105)

    def test_resumo_depois_das_marcas_fica_fora(self):
        """R25: o resumo de compactação depois de `<timestamp>` ou de `<system_reminder>` no mesmo bloco fica fora."""
        for texto in ("<timestamp>t</timestamp>\n[Previous conversation summary]\nresumo",
                      "<system_reminder>r</system_reminder>\n\n[Previous conversation summary] resumo"):
            self.assertEqual(GROK.texto_do_usuario([{"type": "text", "text": texto}]), "")

    def test_pedido_recusado_nao_conta(self):
        """C09: a chamada com o pedido cujo resultado traz `isError` e a recusa do usuário não conta; a que falhou por
        outro motivo conta."""
        def resultado(chamada, texto):
            return {"role": "tool", "content": [{"type": "tool-result", "toolCallId": chamada, "toolName": "Shell",
                                                 "result": texto}],
                    "providerOptions": {"cursor": {"highLevelToolCallResult": {"isError": True, "output": {
                        "error": {"errorMessage": texto}}}}}}
        banco(self.caminho, usuario("<user_query>\nA\n</user_query>"),
              assistente({"type": "tool-call", "toolCallId": "c1", "toolName": "Shell", "args": {"command": PEDIDO}}),
              resultado("c1", "Tool call rejected by user."),
              assistente({"type": "tool-call", "toolCallId": "c2", "toolName": "Shell", "args": {"command": PEDIDO}}),
              resultado("c2", "python3: can't open file"),
              assistente({"type": "tool-call", "toolCallId": "c3", "toolName": "Shell", "args": {"command": PEDIDO}}),
              {"role": "tool", "content": [{"type": "tool-result", "toolCallId": "c3", "toolName": "Shell",
                                            "result": "Pedido registrado. (the call was not rejected by user)"}]})
        self.assertEqual(GROK.ler(self.ident(), 0, {})["pedidos"], ["", ""])
        self.assertEqual(GROK.ler(self.ident(), 3, {})["pedidos"], ["", ""])


class Editor(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="grok-editor-"))
        self.addCleanup(shutil.rmtree, str(self.pasta), True)
        self.jsonl = self.pasta / "conversa.jsonl"
        casa = self.pasta / "casa"
        self.banco = casa / ".grok" / "agent-host-daemon" / "sessions" / CONVERSA / "session.sqlite"
        antiga = os.environ.get("HOME")
        os.environ["HOME"] = str(casa)
        self.addCleanup(lambda: os.environ.__setitem__("HOME", antiga) if antiga else os.environ.pop("HOME", None))

    def ident(self):
        return {"superficie": "grok-build-editor", "historico": str(self.jsonl), "conversa": CONVERSA}

    def grava(self, *linhas, modo="w"):
        with self.jsonl.open(modo, encoding="utf-8") as f:
            for linha in linhas:
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")

    def test_volume_pelo_banco_com_2_posicoes_e_pelo_jsonl_sem_ele(self):
        """C06 e C13: com o banco do editor, o volume vem dele, e o estado guarda as 2 posições e até onde o JSONL já
        teve o volume contado pelo banco; sem o banco, vem do JSONL. Uma posição antiga inteira vale para o JSONL."""
        linha = {"role": "user", "message": {"content": [{"type": "text", "text": "<user_query>\nOi\n</user_query>"}]}}
        self.grava(linha)
        sem_banco = GROK.ler(self.ident(), 0, {})
        self.assertEqual((sem_banco["caracteres"], sem_banco["posicao"]["banco"]), (len(linha["message"]["content"][0]["text"]), None))
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("12345"), assistente({"type": "text", "text": "678"}))
        com_banco = GROK.ler(self.ident(), 0, {})
        fim = self.jsonl.stat().st_size
        self.assertEqual((com_banco["caracteres"], com_banco["posicao"]), (8, {"jsonl": fim, "banco": 2, "contado": fim}))
        self.grava({"role": "assistant", "message": {"content": [{"type": "text", "text": "Resposta"}]}}, modo="a")
        banco(self.banco, assistente({"type": "text", "text": "abcd"}))
        seguinte = GROK.ler(self.ident(), com_banco["posicao"], {})
        self.assertEqual((seguinte["linhas"], seguinte["caracteres"], seguinte["posicao"]["banco"]), (1, 4, 3))
        antiga = GROK.ler(self.ident(), com_banco["posicao"]["jsonl"], {})
        self.assertEqual((antiga["linhas"], antiga["hora_desde"]), (1, com_banco["posicao"]["jsonl"]))

    def test_banco_que_aparece_depois_nao_e_usado(self):
        """C13, desde a 3.3.1 (achado B10): a fonte do volume é escolhida na 1ª leitura da conversa. O banco que aparece
        depois de verificações pelo JSONL não é usado, e a conversa segue pelo JSONL: nada soma de novo, e o texto que
        o banco tinha à frente conta quando chega ao JSONL. Um bloco de tipo desconhecido conta como texto (R09)."""
        self.grava({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        primeira = GROK.ler(self.ident(), 0, {})
        self.assertEqual((primeira["caracteres"], primeira["posicao"]["banco"], primeira["posicao"].get("fonte")),
                         (2, None, "jsonl"))
        self.grava({"role": "assistant", "message": {"content": [{"type": "novo", "texto": "abc"}]}}, modo="a")
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("12345"), assistente({"type": "text", "text": "678"}), assistente({"type": "text", "text": "abcd"}))
        segunda = GROK.ler(self.ident(), primeira["posicao"], {})
        self.assertEqual((segunda["caracteres"], segunda["posicao"]["banco"], segunda["posicao"]["fonte"]), (3, None, "jsonl"))
        terceira = GROK.ler(self.ident(), segunda["posicao"], {})
        self.assertEqual((terceira["linhas"], terceira["caracteres"]), (0, 0))
        self.grava({"role": "assistant", "message": {"content": [{"type": "text", "text": "abcd"}]}}, modo="a")
        quarta = GROK.ler(self.ident(), terceira["posicao"], {})
        self.assertEqual((quarta["caracteres"], quarta["posicao"]["fonte"]), (4, "jsonl"))

    def test_banco_que_some_e_volta_adiantado_nao_perde_volume(self):
        """C13 (achado B10): o banco some e volta com 1 texto que o JSONL ainda não tem. O volume fica no JSONL, e a
        soma das leituras é a dos textos da conversa, 1 + 4 + 5 = 10, sem repetir e sem perder."""
        self.grava({"role": "user", "message": {"content": [{"type": "text", "text": "a"}]}})
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("a"))
        leituras = [GROK.ler(self.ident(), 0, {})]
        self.banco.unlink()
        self.grava({"role": "assistant", "message": {"content": [{"type": "text", "text": "bbbb"}]}}, modo="a")
        leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        banco(self.banco, usuario("a"), assistente({"type": "text", "text": "bbbb"}), assistente({"type": "text", "text": "ccccc"}))
        leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        self.grava({"role": "assistant", "message": {"content": [{"type": "text", "text": "ccccc"}]}}, modo="a")
        leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        self.assertEqual([l["caracteres"] for l in leituras], [1, 4, 0, 5])
        self.assertEqual(leituras[-1]["posicao"]["fonte"], "jsonl")

    def test_banco_travado_e_depois_ausente_conta_o_jsonl_inteiro(self):
        """C13 (piora C10 da revisão da 3.3.1): o banco fica travado na 1ª leitura e some antes de contar. O volume do
        que o JSONL já tinha entra na leitura em que o banco faltou, 4 + 4 + 4 = 12, e a conversa segue pelo JSONL."""
        self.grava(*[{"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}} for _ in range(3)])
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("abcd"), usuario("abcd"), usuario("abcd"))
        trava = sqlite3.connect(str(self.banco), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        leituras = [GROK.ler(self.ident(), 0, {})]
        trava.close()
        self.banco.unlink()
        leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        banco(self.banco, usuario("abcd"), usuario("abcd"), usuario("abcd"))
        for _ in range(2):
            leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        self.assertEqual([l["caracteres"] for l in leituras], [0, 12, 0, 0])
        self.assertEqual(leituras[-1]["posicao"]["fonte"], "jsonl")

    def test_banco_travado_depois_de_contar_e_ausente_conta_so_o_que_faltava(self):
        """C13 (variante de C10 na revisão da 3.3.2): o banco conta 1 mensagem, depois fica travado enquanto chegam 3 e
        some antes de contar. O volume das 3 entra na leitura em que o banco faltou, 4 + 4 + 4 = 12, sem repetir a 1ª."""
        mensagem = {"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}}
        self.grava(mensagem)
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("abcd"))
        leituras = [GROK.ler(self.ident(), 0, {})]
        self.grava(mensagem, mensagem, mensagem, modo="a")
        banco(self.banco, usuario("abcd"), usuario("abcd"), usuario("abcd"))
        trava = sqlite3.connect(str(self.banco), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        trava.close()
        self.banco.unlink()
        for _ in range(2):
            leituras.append(GROK.ler(self.ident(), leituras[-1]["posicao"], {}))
        self.assertEqual([leitura["caracteres"] for leitura in leituras], [4, 0, 12, 0])
        self.assertEqual(leituras[-1]["posicao"]["fonte"], "jsonl")

    def test_banco_travado_na_1a_leitura_conta_na_seguinte(self):
        """C13: o banco travado na 1ª leitura continua a fonte do volume. O volume dele fica para a leitura seguinte,
        desde o início do banco, sem contar o JSONL no lugar."""
        self.grava({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("12345"))
        trava = sqlite3.connect(str(self.banco), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        travada = GROK.ler(self.ident(), 0, {})
        self.assertEqual((travada["caracteres"], travada["posicao"]["banco"], travada["posicao"].get("fonte")), (0, 0, None))
        self.assertIn(N.T["motivo_ocupado"], travada["motivo"])
        trava.close()
        seguinte = GROK.ler(self.ident(), travada["posicao"], {})
        self.assertEqual((seguinte["caracteres"], seguinte["posicao"]["banco"]), (5, 1))

    def test_banco_travado_com_jsonl_legivel(self):
        """C13 e R17: no editor, o banco serve só para o volume. Travado, o pedido e a posição do JSONL seguem, o
        volume do banco fica para a verificação seguinte, e o motivo registra a trava (2ª passada, achado 3)."""
        self.grava({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
        self.banco.parent.mkdir(parents=True)
        banco(self.banco, usuario("12345"))
        primeira = GROK.ler(self.ident(), 0, {})
        self.grava({"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "Shell",
                                                                    "input": {"command": PEDIDO}}]}}, modo="a")
        banco(self.banco, assistente({"type": "text", "text": "678"}))
        trava = sqlite3.connect(str(self.banco), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        travada = GROK.ler(self.ident(), primeira["posicao"], {})
        self.assertEqual((travada["pedidos"], travada["linhas"], travada["caracteres"], travada["posicao"]["banco"]),
                         ([""], 1, 0, primeira["posicao"]["banco"]))
        self.assertEqual(travada["posicao"]["jsonl"], self.jsonl.stat().st_size)
        self.assertIn(N.T["motivo_ocupado"], travada["motivo"])
        trava.close()
        seguinte = GROK.ler(self.ident(), travada["posicao"], {})
        self.assertEqual((seguinte["linhas"], seguinte["caracteres"], seguinte["motivo"]), (0, 3, ""))

    def test_conteudo_em_texto_e_leitura_que_recomeca(self):
        """B6 e R28: o conteúdo em texto conta como texto, com as imagens de `<image_files>`; o JSONL reescrito, lido do
        início com mais de 1 mensagem do usuário, não marca a leitura tardia."""
        texto = "Veja\n<image_files>\nAnexos:\n1. /x/a.png\nFim.\n</image_files>"
        self.grava({"role": "user", "message": {"content": texto}}, {"role": "user", "message": {"content": "Mais"}})
        leitura = GROK.ler(self.ident(), 0, {})
        self.assertEqual((leitura["caracteres"], leitura["imagens"]), (len(texto) + 4, 1))
        tardia = GROK.ler(self.ident(), 0, {})
        self.assertEqual(tardia["motivo"], N.T["motivo_leitura_tardia"])
        refeita = GROK.ler(self.ident(), self.jsonl.stat().st_size + 50, {})
        self.assertEqual((refeita["hora_desde"], refeita["motivo"]), (0, ""))

    def test_imagem_so_com_marca_e_fim_de_turno_com_outro_erro(self):
        """Anexo B: `[Image]` sem `<image_files>` vira o texto fixo de imagem anexada; `turn_ended` com outro erro não
        vira mensagem e fecha a mensagem do Grok; a interrupção pelo usuário vira 1 mensagem Evento (R24)."""
        self.grava({"role": "user", "message": {"content": [{"type": "text", "text": "[Image]\n<user_query>\nVeja\n</user_query>"}]}},
                   {"role": "assistant", "message": {"content": [{"type": "text", "text": "Um"}]}},
                   {"type": "turn_ended", "status": "error", "error": "outro_erro"},
                   {"role": "assistant", "message": {"content": [{"type": "tool_use", "name": "Glob", "input": {"glob_pattern": "*"}}]}},
                   {"type": "turn_ended", "status": "error", "error": "composer_abort_controller_aborted"},
                   {"type": "turn_ended", "status": "success"})
        ctx = Ctx("grok-build-editor", self.jsonl)
        mensagens = GROK.mensagens_da_copia(GROK.registros_da_copia(ctx), ctx)
        self.assertEqual([(m["autor"], m["texto"], m["primeiro"], m["ultimo"]) for m in mensagens], [
            (N.T["autores"]["usuario"], "Veja\n\n" + N.T["imagem"], "L1", "L1"),
            ("Grok", "Um", "L2", "L2"),
            ("Grok", N.T["ferramenta"] + "Glob", "L4", "L4"),
            (N.T["autores"]["evento"], N.T["interrupcao"], "L5", "L5")])

    def test_formato_alterado_no_meio_da_conversa(self):
        """C13: o 1º registro novo sem os campos do editor para a leitura."""
        self.grava({"role": "user", "message": {"content": []}})
        posicao = GROK.ler(self.ident(), 0, {})["posicao"]
        self.grava({"x_role": "assistant"}, modo="a")
        with self.assertRaises(N.FormatoNaoReconhecido):
            GROK.ler(self.ident(), posicao, {})


class Hora(unittest.TestCase):
    def test_horas_lidas_no_estado(self):
        """R28 e C06: cada verificação com linhas novas guarda até onde leu e a hora dela; uma leitura do início
        recomeça a lista; um leitor com hora por linha não grava nada."""
        primeira = N.horas_lidas({}, {"linhas": 3, "hora_desde": 0, "hora_ate": 100}, "h1")
        self.assertEqual(primeira, [[100, "h1"]])
        estado = {"horas_lidas": primeira}
        self.assertEqual(N.horas_lidas(estado, {"linhas": 1, "hora_desde": 100, "hora_ate": 150}, "h2"),
                         [[100, "h1"], [150, "h2"]])
        self.assertEqual(N.horas_lidas(estado, {"linhas": 2, "hora_desde": 0, "hora_ate": 60}, "h3"), [[60, "h3"]])
        self.assertIsNone(N.horas_lidas(estado, {"linhas": 0, "hora_desde": 100, "hora_ate": 100}, "h4"))
        self.assertIsNone(N.horas_lidas(estado, {"linhas": 5}, "h5"))
        self.assertEqual(N.mudancas_da_leitura(estado, {"linhas": 1, "hora_desde": 100, "hora_ate": 120,
                                                        "extra": {"x": 1}}, "h6"),
                         {"x": 1, "horas_lidas": [[100, "h1"], [120, "h6"]]})

    def test_hora_de_cada_linha_pela_verificacao_que_a_leu(self):
        """R28: a linha ganha a hora da 1ª verificação que a leu; a que nenhuma verificação leu ganha a hora da cópia."""
        pasta = Path(tempfile.mkdtemp(prefix="grok-hora-"))
        self.addCleanup(shutil.rmtree, str(pasta), True)
        jsonl = pasta / "c.jsonl"
        linhas = [json.dumps({"role": "user", "message": {"content": [{"type": "text", "text": t}]}}) + "\n"
                  for t in ("um", "dois", "tres")]
        jsonl.write_text("".join(linhas), encoding="utf-8")
        fim1 = len(linhas[0].encode("utf-8"))
        fim2 = fim1 + len(linhas[1].encode("utf-8"))
        ctx = Ctx("grok-build-editor", jsonl, {"horas_lidas": [[fim1, "2026-01-01T10:00:00+00:00"],
                                                               [fim2, "2026-01-01T11:00:00+00:00"]]})
        registros = GROK.registros_da_copia(ctx)
        self.assertEqual([(r["_id"], r["_hora"]) for r in registros], [("L1", None), ("L2", None), ("L3", None)])
        self.assertEqual([r["_hora_lida"] for r in registros][:2], ["2026-01-01T10:00:00+00:00", "2026-01-01T11:00:00+00:00"])
        self.assertTrue(registros[2]["_hora_lida"].startswith(N.iso(N.agora())[:10]))
        self.assertEqual(ctx.observacoes, [N.T["motivo_hora_da_copia"]], "R28: hora da cópia sem registro do fato")
        todas = Ctx("grok-build-editor", jsonl, {"horas_lidas": [[fim2 + 100, "2026-01-01T10:00:00+00:00"]]})
        GROK.registros_da_copia(todas)
        self.assertEqual(todas.observacoes, [], "R28: fato anotado com todas as linhas lidas")
        sqlite = banco(pasta / "session.sqlite", usuario("<user_query>\nA\n</user_query>"),
                       assistente({"type": "text", "text": "B"}))
        terminal = Ctx("grok-build-terminal", sqlite, {"horas_lidas": [[1, "2026-01-01T10:00:00+00:00"]]})
        horas = [r["_hora_lida"] for r in GROK.registros_da_copia(terminal)]
        self.assertEqual(horas[0], "2026-01-01T10:00:00+00:00")
        self.assertTrue(horas[1].startswith(N.iso(N.agora())[:10]))
        self.assertEqual(terminal.observacoes, [N.T["motivo_hora_da_copia"]], "R28: terminal sem registro do fato")


class Redator(unittest.TestCase):
    def test_comando_ambiente_e_entrada(self):
        """Anexo D, C10: as opções e as 2 listas da `p2d-final`, as 6 variáveis e a entrada com a instrução, o
        esquema e a frase final."""
        argv = GROK.comando_do_redator("/bin/grok", "grok-4.6", "high", "instrução", {"type": "object"}, "/a", "/t")
        self.assertEqual(argv[:12], ["/bin/grok", "-p", "-m", "grok-4.6", "--effort", "high", "--disable-web-search",
                                     "--no-subagents", "--output-format", "json", "--tools", ""])
        self.assertEqual(argv[-2:], ["--permission-mode", "dontAsk"])
        self.assertIn("SendToCall", argv[argv.index("--disallowed-tools") + 1].split(","))
        self.assertEqual(len(argv[argv.index("--disallowed-tools") + 3].split(",")), 15)
        ambiente = GROK.ambiente_do_redator({"PATH": "/bin", "GROK_VOICE_MODE": "1"})
        self.assertEqual([ambiente[v] for v in GROK.VARIAVEIS_DESLIGADAS], ["0"] * 6)
        entrada = GROK.entrada_completa("<trecho_novo>x</trecho_novo>", "instrução", {"type": "object"})
        self.assertTrue(entrada.startswith("<instrucao>instrução</instrucao>\n\n<esquema>{\"type\": \"object\"}</esquema>"))
        self.assertTrue(entrada.endswith("\n\n" + N.T["responda"]))

    def test_saida_do_grok(self):
        """R30: o objeto que abre `result` vale, com chaves ou colchetes de fechamento soltos depois; prosa, outro
        texto, erro no envelope ou código de saída diferente de 0 falham com o motivo; os modelos vêm de
        `modelUsage`, e as tentativas ficam vazias."""
        def envelope(texto, **extra):
            return json.dumps(dict({"type": "result", "is_error": False, "result": texto,
                                    "modelUsage": {"grok-4.6": {"outputTokens": 7}}}, **extra))
        resposta, modelos, tentativas = GROK.interpretar_saida(0, envelope('  {"a": 1}\n}\n] '), "", "", "grok-4.6")
        self.assertEqual((resposta, modelos, tentativas), ({"a": 1}, {"grok-4.6": 7}, ""))
        for texto in ('Aqui está {"a": 1}', '{"a": 1}\nPronto.', "[1]", "", '{"a": '):
            with self.assertRaises(N.Falha):
                GROK.interpretar_saida(0, envelope(texto), "", "", "grok-4.6")
        # U+2028 cru dentro de um texto do JSON não parte o envelope, mesmo com outra linha antes dele.
        cru = "aviso\n" + json.dumps({"type": "result", "result": '{"a": "x\u2028y"}',
                                      "modelUsage": {"grok-4.6": {"outputTokens": 7}}}, ensure_ascii=False)
        self.assertEqual(GROK.interpretar_saida(0, cru, "", "", "grok-4.6")[0], {"a": "x\u2028y"})
        sem_uso = json.dumps({"type": "result", "result": '{"a": 1}'})
        self.assertEqual(GROK.interpretar_saida(0, sem_uso, "", "", "grok-4.6")[1], {"grok-4.6": N.T["nao_informado"]})
        sem_tokens = json.dumps({"type": "result", "result": '{"a": 1}', "modelUsage": {"grok-4.6": {}}})
        self.assertEqual(GROK.interpretar_saida(0, sem_tokens, "", "", "grok-4.6")[1], {"grok-4.6": None})
        erro = json.dumps({"type": "error", "message": "Not signed in."})
        for codigo in (0, 1):
            with self.assertRaises(N.Falha) as falha:
                GROK.interpretar_saida(codigo, erro, "Error: Not signed in.", "", "grok-4.6")
            self.assertIn("Not signed in", str(falha.exception.args[0]))


# Redator simulado do Grok: na 1ª chamada, grava no histórico 1 mensagem nova com outro pedido da mesma conversa, como
# uma resposta que chega durante a rodada (R17).
REDATOR = r'''#!/usr/bin/env python3
import json, os, sqlite3, sys, time
sys.stdin.read()
chamadas = os.environ["REDATOR_CHAMADAS"]
n = len(open(chamadas).read().splitlines()) if os.path.exists(chamadas) else 0
open(chamadas, "a").write("chamada\n")
if n == 0:
    time.sleep(1.1)
    con = sqlite3.connect(os.environ["REDATOR_BANCO"])
    valor = {"role": "assistant", "content": [{"type": "tool-call", "toolName": "Shell",
             "args": {"command": os.environ["REDATOR_PEDIDO"]}}]}
    con.execute("INSERT INTO cursorDiskKV (key, value) VALUES ('nova', ?)", (json.dumps(valor),))
    con.commit()
    con.close()
ref = "(M1-%s)" % os.environ["REDATOR_CODIGO"]
handoff = {k: "Sem mudança. " + ref for k in ("objetivo", "pautas_e_estado", "proximo_passo", "decisoes_e_autorizacoes",
                                               "restricoes", "descobertas", "pendencias", "lacunas", "como_retomar")}
resposta = {"nada_relevante": True, "resumo": "Sem conteúdo novo", "conversa_simplificada": "", "itens_novos": [],
            "mudancas": [], "handoff": handoff}
print(json.dumps({"type": "result", "is_error": False, "result": json.dumps(resposta),
                  "modelUsage": {"grok-4.6": {"outputTokens": 3}}}))
'''


class NovaLeituraDurante(unittest.TestCase):
    def test_pedido_gravado_durante_a_rodada_guarda_a_hora_da_nova_leitura(self):
        """R17 e R28: as linhas lidas de novo depois da rodada entram no estado com a posição e a hora dessa nova
        leitura, que não é anterior ao início da verificação, e o pedido delas faz a 2ª rodada."""
        raiz = Path(tempfile.mkdtemp(prefix="grok-seguinte-"))
        self.addCleanup(shutil.rmtree, str(raiz), True)
        dados, projeto, casa, bin_ = raiz / "dados", raiz / "projeto", raiz / "casa", raiz / "bin"
        for pasta in (dados, projeto, casa, bin_):
            pasta.mkdir()
        (dados / "config.json").write_text(json.dumps({"idioma": IDIOMA}), encoding="utf-8")
        historico = casa / ".grok" / "agent-host" / "sessions" / CONVERSA / "session.sqlite"
        historico.parent.mkdir(parents=True)
        banco(historico, usuario("<user_query>\nRode o pedido\n</user_query>"),
              assistente({"type": "tool-call", "toolName": "Shell", "args": {"command": PEDIDO}}),
              assistente({"type": "text", "text": "Pedido registrado."}))
        redator = bin_ / "grok"
        redator.write_text(REDATOR, encoding="utf-8")
        redator.chmod(0o755)
        entrada = json.loads((CASOS / "b5" / "grok-build-terminal.json").read_text(encoding="utf-8"))
        entrada = {k: (v.replace("{conversa}", CONVERSA).replace("{projeto}", str(projeto)).replace("{casa}", str(casa))
                       if isinstance(v, str) else v) for k, v in entrada.items()}
        arquivo = raiz / "entrada.json"
        arquivo.write_text(json.dumps(entrada), encoding="utf-8")
        env = {"PATH": str(bin_) + os.pathsep + "/usr/bin:/bin", "HOME": str(casa), "TZ": "UTC",
               "HOPPER_DOCUMENTATION_DADOS": str(dados), "HOPPER_DOCUMENTATION_ESCALA_DE_TEMPO": "0",
               "HOPPER_DOCUMENTATION_PACOTE": str(PACOTE),
               "PYTHONDONTWRITEBYTECODE": "1", "REDATOR_CHAMADAS": str(raiz / "chamadas.txt"),
               "REDATOR_BANCO": str(historico), "REDATOR_PEDIDO": PEDIDO, "REDATOR_CODIGO": CONVERSA[:8]}
        r = subprocess.run([sys.executable, str(EXECUTAR), "verificar", "--entrada", str(arquivo)], text=True,
                           capture_output=True, env=env, cwd=str(projeto), timeout=120)
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(len((raiz / "chamadas.txt").read_text().splitlines()), 2, "R17: 2ª rodada pelo pedido novo")
        linha = [json.loads(l) for l in (dados / "verificacoes.jsonl").read_text(encoding="utf-8").splitlines()][-1]
        estado = json.loads((dados / "conversas" / ("grok-build-terminal-%s.json" % CONVERSA)).read_text(encoding="utf-8"))
        self.assertEqual(estado["posicao"], 4)
        self.assertEqual([h[0] for h in estado["horas_lidas"]], [3, 4])
        self.assertEqual(estado["horas_lidas"][0][1], linha["data"])
        self.assertGreater(N.ler_data(estado["horas_lidas"][1][1]), N.ler_data(linha["data"]),
                           "R28: a linha gravada durante a rodada ficou com a hora do início da verificação")


if __name__ == "__main__":
    unittest.main()
