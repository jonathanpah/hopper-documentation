"""Testes do executor das correções da versão 3.3.0, que vêm da revisão da 3.2.0, no próprio processo, com o caso B1
de S1 e o redator trocado por uma função. O nome de cada teste traz o achado que ele cobre. Nem todo achado tem teste
aqui: parte da prova fica nos testes de aceite, e os achados que a revisão da 3.3.0 manteve abertos têm o teste em
`test_revisao_331.py`, com a relação de achado e teste. Só biblioteca padrão, Python 3.9."""
import errno
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from carregar import CASOS, CLAUDE, DADOS, IDIOMA, N

CONVERSA = "3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05"
CODIGO = "3f9c2a71"
PROGRAMA = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"
INFO = {"modelos": {"claude-sonnet-5-5": 10}, "executavel": "simulado", "tentativas": ""}


def neutra():
    """Resposta válida sem conteúdo novo, no idioma dos testes."""
    return {"nada_relevante": True, "resumo": "Sem conteúdo novo", "conversa_simplificada": "", "itens_novos": [],
            "mudancas": [], "handoff": {k: "Sem mudança." for k in N.ESQUEMA_HANDOFF}}


def registro(uuid, texto, hora="2026-03-14T15:20:00.000Z", tipo="user", sessao=CONVERSA, **extra):
    conteudo = texto if tipo == "user" else [{"type": "text", "text": texto}]
    return dict({"type": tipo, "uuid": uuid, "sessionId": sessao, "timestamp": hora,
                 "message": {"role": tipo, "content": conteudo}}, **extra)


def pedido(uuid, comando='python3 "%s" pedido' % PROGRAMA, **extra):
    return dict({"type": "assistant", "uuid": uuid, "sessionId": CONVERSA, "timestamp": "2026-03-14T15:21:00.000Z",
                 "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "t-" + uuid, "name": "Bash",
                                                               "input": {"command": comando}}]}}, **extra)


class Cena:
    """Pasta de dados, projeto e histórico do caso B1 de S1 em uma pasta temporária."""

    def __init__(self, teste):
        self.raiz = Path(tempfile.mkdtemp(dir=str(DADOS)))
        teste.addCleanup(shutil.rmtree, str(self.raiz), True)
        self.dados = self.raiz / "dados"
        self.projeto = self.raiz / "projeto"
        self.projeto.mkdir()
        os.environ["HOPPER_DOCUMENTATION_DADOS"] = str(self.dados)
        teste.addCleanup(os.environ.__setitem__, "HOPPER_DOCUMENTATION_DADOS", str(DADOS))
        N._DADOS.clear()
        teste.addCleanup(N._DADOS.clear)
        N.dados()
        (self.dados / "config.json").write_text(json.dumps({"idioma": IDIOMA}), encoding="utf-8")
        self.historico = self.raiz / (CONVERSA + ".jsonl")
        texto = (CASOS / "b1" / "s1" / "historico.jsonl").read_text(encoding="utf-8")
        self.historico.write_text(texto.replace("/tmp/projeto-teste", str(self.projeto)), encoding="utf-8")
        self.config = N.configuracao()[0]
        N.usar_idioma(IDIOMA)

    @property
    def doc(self):
        return self.projeto / N.PASTA_DOC

    def entrada(self, **extra):
        valor = {"session_id": CONVERSA, "transcript_path": str(self.historico), "cwd": str(self.projeto),
                 "hook_event_name": "Stop"}
        valor.update(extra)
        arquivo = self.raiz / ("entrada-%d.json" % time.time_ns())
        arquivo.write_text(json.dumps(valor), encoding="utf-8")
        return arquivo

    def verificar(self):
        linha = N.nova_linha_de_verificacao()
        N.verificar(str(self.entrada()), linha)
        N.usar_idioma(IDIOMA)
        return linha

    def acrescentar(self, *registros):
        with self.historico.open("a", encoding="utf-8") as f:
            for r in registros:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def estado(self):
        return N.ler_estado(CONVERSA, "claude-code")

    def pasta(self):
        return N.pasta_da_conversa(self.doc, CODIGO)

    def rodadas(self):
        return N.linhas_do_registro("rodadas.jsonl")


def redator(*respostas):
    fila = list(respostas)
    return mock.patch.object(N, "chamar_redator", side_effect=lambda ctx, entrada: (fila.pop(0) if fila else neutra(), INFO))


class Pedido(unittest.TestCase):
    def test_A09_citacao_do_comando_nao_e_pedido(self):
        """C09: só a chamada que roda o programa é pedido; a citação em `echo`, em busca ou em texto não é."""
        validos = ['python3 "%s" pedido' % PROGRAMA, "cd /x && python3 %s pedido" % PROGRAMA,
                   "bash -lc 'python3 \"%s\" pedido'" % PROGRAMA, '"%s" pedido' % PROGRAMA,
                   'text(await tools.exec_command({cmd:`python3 "%s" pedido --conversa abc12345`}))' % PROGRAMA,
                   'python3 "/Users/user/Meu Drive/s/hopper_documentation.py" pedido']
        for comando in validos:
            self.assertIsNotNone(N.codigo_do_pedido(comando), comando)
        for comando in ('echo "exemplo hopper_documentation.py pedido"', 'echo "python3 %s pedido"' % PROGRAMA,
                        'grep -n "hopper_documentation.py pedido" x', 'python3 "%s" pedidos' % PROGRAMA):
            self.assertIsNone(N.codigo_do_pedido(comando), comando)

    def test_A09_cadeia_de_subagente_nao_e_pedido(self):
        cena = Cena(self)
        cena.historico.write_text(json.dumps(pedido("s1", isSidechain=True)) + "\n", encoding="utf-8")
        leitura = CLAUDE.ler({"historico": str(cena.historico), "conversa": CONVERSA}, 0, {})
        self.assertEqual(leitura["pedidos"], [])

    def test_A03_pedido_fica_no_estado_ate_a_rodada(self):
        """R17 e R47: o processo interrompido depois de gravar a posição não perde o pedido."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1"))
        with mock.patch.object(N, "decidir_e_rodar", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            cena.verificar()
        self.assertEqual(cena.estado()["pedidos_pendentes"], [[N.identificador_de_chamada("t-p1"), ""]])
        with redator():
            linha = cena.verificar()
        self.assertEqual((linha["pedido"], linha["rodada"]), (True, "pedido"))
        self.assertEqual(cena.estado()["pedidos_pendentes"], [])

    def test_A04_pedido_durante_a_copia_inicial(self):
        """R12: a verificação que acha a trava ocupada deixa a marca, e a que tem a trava lê de novo antes de sair."""
        cena = Cena(self)
        original = N.fazer_rodada
        concorrentes = []

        def durante(estado, acionamento, config, so_copia=False, **kw):
            if acionamento == "inicio" and not concorrentes:
                cena.acrescentar(pedido("p2"))
                outra = N.nova_linha_de_verificacao()
                N.verificar(str(cena.entrada()), outra)
                concorrentes.append(outra["resultado"])
            return original(estado, acionamento, config, so_copia, **kw)
        with mock.patch.object(N, "fazer_rodada", side_effect=durante), redator():
            linha = cena.verificar()
        self.assertEqual(concorrentes, [N.V_ANDAMENTO])
        self.assertTrue(linha["pedido"])
        self.assertIn("pedido", [r["acionamento"] for r in cena.rodadas()])

    def test_A21_pedido_alheio_nao_tira_o_limite_local(self):
        cena = Cena(self)
        cena.verificar()
        cena.config["limite_tokens"] = 1
        estado = N.gravar_estado(CONVERSA, {"pendente": 5000}, "claude-code")
        linha = dict(N.nova_linha_de_verificacao(), limite=1)
        with mock.patch.object(N, "rodada_do_pedido", return_value=None), redator():
            feitas, locais, atendidos = N.decidir_e_rodar(estado, ["00000000"], cena.config, linha)
        self.assertEqual((feitas, locais, linha["rodada"], atendidos), (1, 1, "limite", {"00000000"}))


class Volume(unittest.TestCase):
    def test_A01_mensagem_durante_a_rodada_continua_pendente(self):
        """R11 e C06: a baixa tira só o volume do começo da rodada."""
        cena = Cena(self)
        cena.verificar()

        def chega_mensagem(ctx, entrada):
            N.gravar_estado(CONVERSA, lambda atual: {"pendente": (atual.get("pendente") or 0) + 17}, "claude-code")
            return neutra(), INFO
        cena.acrescentar(registro("n1", "Mensagem nova."))
        with mock.patch.object(N, "chamar_redator", side_effect=chega_mensagem):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(cena.estado()["pendente"], 17)

    def test_A22_posicao_acompanha_a_rodada_sincrona(self):
        """R60: depois do pedido com --conversa, a verificação seguinte não soma de novo o que a rodada documentou."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n2", "Outra mensagem."))
        with redator():
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        linha = cena.verificar()
        self.assertEqual((linha["tokens_estimados"], linha["volume_pendente"]), (0, 0))

    def test_A13_linha_invalida_e_reescrita_do_mesmo_tamanho(self):
        cena = Cena(self)
        caminho = cena.raiz / "h.jsonl"
        caminho.write_text('{"a": 1}\n{quebrado}\n{"b": 2}\n', encoding="utf-8")
        leitor = N.LeitorJsonl(str(caminho), 0)
        list(leitor.registros())
        self.assertEqual(leitor.invalidas, 1)
        self.assertIn("1", leitor.aviso())
        impressao = leitor.impressao()
        caminho.write_text('{"c": 1}\n{"d": 2}\n{"e": 30}\n', encoding="utf-8")
        self.assertEqual(N.LeitorJsonl(str(caminho), leitor.posicao, impressao).inicio, 0)


class Pastas(unittest.TestCase):
    def test_A05_link_na_raiz_e_mesma_trava(self):
        cena = Cena(self)
        fora = cena.raiz / "fora"
        fora.mkdir()
        cena.doc.symlink_to(fora, target_is_directory=True)
        linha = cena.verificar()
        self.assertEqual(list(fora.iterdir()), [])
        self.assertEqual(linha["resultado"], N.V_ERRO)
        self.assertIn(str(cena.doc), linha["motivo"])
        outra = cena.raiz / "atalho"
        outra.symlink_to(cena.projeto, target_is_directory=True)
        cena.doc.unlink()
        self.assertEqual(N.trava_da_pasta(outra / N.PASTA_DOC).caminho, N.trava_da_pasta(cena.doc).caminho)

    def test_A10_terceira_colisao_usa_o_identificador_inteiro(self):
        cena = Cena(self)
        codigos = []
        for conversa in ("3f9c2a71-aa11-4111-aaaa-123456789012", "3f9c2a71-bb22-4222-bbbb-123456789012",
                         "3f9c2a71-bb22-4333-cccc-123456789012"):
            codigo, _ = N.calcular_codigo(conversa, cena.doc)
            N.gravar_estado(conversa, {"codigo": codigo, "projeto": str(cena.projeto), "superficie": "claude-code"})
            codigos.append(codigo)
        self.assertEqual(len(set(codigos)), 3, codigos)

    def test_A08_cabecalho_citado_nao_muda_a_ancora(self):
        cena = Cena(self)
        falso = "Exemplo\n## M2-%s · 2099-01-01 00:00 +00:00 · Usuário\n<!-- registros: falso falso -->\n\nCitação" % CODIGO
        cena.historico.write_text("\n".join(json.dumps(r) for r in (
            registro("a", falso, "2026-01-01T01:10:00Z"), registro("b", "Real", "2026-01-01T01:11:00Z"))) + "\n",
            encoding="utf-8")
        cena.verificar()
        mensagens = N.Documento2(cena.pasta() / N.T["d2"]).mensagens()
        self.assertEqual([(m["n"], m["ultimo"]) for m in mensagens], [(1, "a"), (2, "b")])

    def test_A14_crlf_mantem_os_bytes(self):
        cena = Cena(self)
        cena.verificar()
        d2 = cena.pasta() / N.T["d2"]
        antes = d2.read_bytes().replace(b"\n", b"\r\n")
        d2.write_bytes(antes)
        cena.acrescentar(registro("c1", "Depois do CRLF."))
        N.fazer_rodada(cena.estado(), "parada", cena.config, so_copia=True)
        self.assertTrue(d2.read_bytes().startswith(antes))
        self.assertEqual(N.Documento2(d2).mensagens()[-1]["ultimo"], "c1")


class Validacao(unittest.TestCase):
    def setUp(self):
        N.usar_idioma(IDIOMA)

    def test_A07_situacao_origem_e_resumo(self):
        D = N.T["situacoes"]["D"]
        self.assertTrue(N.situacao_permitida("D", D[2] + "M3-abcd1234"))
        self.assertFalse(N.situacao_permitida("D", D[2] + "ontem"))
        self.assertTrue(N.situacao_permitida("D", D[1] + "D2-abcd1234"))
        self.assertTrue(N.situacao_permitida("PD", N.T["situacoes"]["PD"][1] + "M3-abcd1234 (feito)"))
        m = {"M1-abcd1234"}
        item = {"ref": "N1", "tipo": "D", "texto": "x", "origem": ["N1"], "situacao": D[0], "recomendacao": "",
                "depende_de": ""}
        resposta = dict(neutra(), itens_novos=[item])
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(resposta, m, set(), m)
        item["origem"] = ["M1-abcd1234"]
        self.assertEqual(N.validar_resposta(resposta, m, set(), m)["itens_novos"][0]["origem"], ["M1-abcd1234"])
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(dict(resposta, resumo="M999-abcd1234"), m, set(), m)
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(dict(neutra(), handoff=dict(neutra()["handoff"], objetivo="D0-abcd1234")), m,
                               {"D1-abcd1234"}, m)

    def test_A06_A19_A54_ocultacao(self):
        segredo = "glpat-" + "z" * 22
        self.assertNotIn(segredo, json.dumps(N.ocultar_valores({"a": [segredo], "b": {"c": segredo}})))
        for texto in ("hf_" + "aB" * 17, "npm_" + "xY" * 18):
            self.assertEqual(N.ocultar(texto), N.T["oculto"])
        campo, marca = "sen" + "ha:", "**"
        self.assertNotIn("amostra", N.ocultar(marca + campo + marca + " amostra"))
        titulo = marca + "2-Trocar a " + campo + marca + " recomendo trocar hoje."
        self.assertEqual(N.ocultar(titulo), titulo)
        escapado = json.dumps({"t": segredo}).replace("-", "\\u002d")
        self.assertNotIn("zzzzzzzzzz", N.ocultar(N.json_legivel(escapado)))
        self.assertNotIn("glpat", N.detalhe_da_falha("x " * 140 + segredo, 300))

    def test_A31_alvo_em_json_e_com_retorno_de_carro(self):
        self.assertIn("nota.txt", N.alvo_da_ferramenta(json.dumps({"Path": "nota.txt"})))
        self.assertNotIn("\r", N.alvo_da_ferramenta({"command": "a\rb"}))

    def test_A32_texto_que_cita_a_notificacao_fica(self):
        valor = CLAUDE.mensagem_de_usuario({"message": {"content": "Explique a marca <task-notification> no arquivo."}})
        self.assertIsNotNone(valor)

    def test_A27_A28_fuso_e_configuracao(self):
        self.assertIsNone(N.ler_data("2026-12-10 01:00 +25:00"))
        cena = Cena(self)
        (cena.dados / "config.json").write_text(json.dumps({"executaveis": {"outro": "/x"}}), encoding="utf-8")
        self.assertEqual(N.configuracao()[1], ["executaveis.outro"])


class Registros(unittest.TestCase):
    def test_A29_busca_sem_resultado_nao_cria_a_pasta(self):
        pasta = Path(tempfile.mkdtemp(dir=str(DADOS))) / "dados-novos"
        with mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_DADOS": str(pasta)}):
            N._DADOS.clear()
            self.addCleanup(N._DADOS.clear)
            N.documentar_conversa("00000000")
            self.assertFalse(pasta.exists())

    def test_A30_A57_saida_bruta_propria_e_privada(self):
        cena = Cena(self)
        estado = {"superficie": "claude-code", "conversa": CONVERSA, "codigo": CODIGO, "projeto": str(cena.projeto)}
        contextos = [N.Contexto(estado, "pedido", cena.config) for _ in range(2)]
        for ctx in contextos:
            N.guardar_saida(ctx, 0, "saída", "")
        self.assertNotEqual(contextos[0].saida_bruta, contextos[1].saida_bruta)
        self.assertEqual(oct(contextos[0].saida_bruta.stat().st_mode & 0o777), "0o600")

    def test_A20_gatilho_sem_verificacao_registra_e_apaga_a_entrada(self):
        cena = Cena(self)
        texto = json.dumps({"conversationId": CONVERSA, "terminationReason": "x", "cwd": str(cena.projeto)})
        with mock.patch.object(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(texto.encode()))), \
                mock.patch.object(subprocess, "Popen", side_effect=OSError("sonda")), redirect_stdout(io.StringIO()), \
                mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_RUN": ""}):
            self.assertEqual(N.comando_gatilho(None), 0)
        linha = N.linhas_do_registro("verificacoes.jsonl")[-1]
        self.assertEqual((linha["tipo"], linha["resultado"]), ("gatilho", N.V_ERRO))
        self.assertEqual(list((cena.dados / "entradas").iterdir()), [])

    def test_A40_data_do_gatilho_depois_da_rotacao(self):
        cena = Cena(self)
        N.marcar_gatilho("codex")
        (cena.dados / "verificacoes.jsonl").write_text("", encoding="utf-8")
        self.assertIn("codex", N.ultimos_gatilhos())

    def test_A38_erro_da_trava_sobe(self):
        Cena(self)
        trava = N.Trava("teste-erro")
        with mock.patch.object(N.fcntl, "flock", side_effect=OSError(errno.ENOLCK, "sem travas")), \
                self.assertRaises(OSError):
            trava.tentar()

    def test_A15_entrada_invalida_nao_procura_paradas(self):
        cena = Cena(self)
        cena.verificar()
        N.gravar_estado(CONVERSA, {"atividade": time.time() - 4000, "pendente": 300}, "claude-code")
        antes = len(cena.rodadas())
        with mock.patch.dict(os.environ, {}):
            N.comando_verificar(types.SimpleNamespace(entrada=str(cena.raiz / "nao-existe.json")))
        self.assertEqual(len(cena.rodadas()), antes)


class Historicos(unittest.TestCase):
    def test_A36_historico_de_outra_sessao(self):
        cena = Cena(self)
        cena.historico.write_text(json.dumps(registro("o1", "x", sessao="outra")) + "\n", encoding="utf-8")
        with self.assertRaises(N.HistoricoNaoEncontrado):
            CLAUDE.ler({"historico": str(cena.historico), "conversa": CONVERSA}, 0, {})

    def test_A59_identificador_pela_1a_linha_do_rollout(self):
        cena = Cena(self)
        rollout = cena.raiz / "rollout.jsonl"
        uuid = "019c0000-0000-7000-8000-0000000000aa"
        rollout.write_text(json.dumps({"type": "session_meta", "payload": {"id": uuid}}) + "\n", encoding="utf-8")
        self.assertEqual(N.conversa_do_rollout(str(rollout)), uuid)

    def test_A37_mesmo_identificador_em_2_ferramentas(self):
        Cena(self)
        N.gravar_estado("mesmo-id", {"superficie": "claude-code", "pendente": 1})
        N.gravar_estado("mesmo-id", {"superficie": "codex", "pendente": 42})
        self.assertEqual(N.ler_estado("mesmo-id", "claude-code")["pendente"], 1)
        self.assertEqual(N.ler_estado("mesmo-id", "codex")["pendente"], 42)


class Rodada(unittest.TestCase):
    def test_A02_diario_fica_ate_o_indice(self):
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("d1", "Mais uma."))
        original, chamadas = N.gravar_documento_1, []

        def falha_1_vez(*args):
            chamadas.append(1)
            if len(chamadas) == 1:
                raise KeyboardInterrupt
            return original(*args)
        with mock.patch.object(N, "gravar_documento_1", side_effect=falha_1_vez), redator(), \
                self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(list((cena.dados / "diarios").iterdir()))
        indice = cena.doc / N.T["d1"]
        indice.unlink()
        with redator():
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(indice.exists())
        self.assertEqual(list((cena.dados / "diarios").iterdir()), [])

    def test_A11_A12_retomar_com_nada_relevante_e_codigo_errado(self):
        cena = Cena(self)
        cena.verificar()
        with redator():
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        cena.acrescentar(registro("r1", "Nada relevante aqui."))
        with redator():
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        conversa = N.conversas_da_pasta(cena.doc)[0]
        self.assertTrue(N.situacao_da_documentacao(conversa, {}).startswith(N.T["retomar_em_dia"].split("{")[0]))
        conversa["d7"] = conversa["d7"].replace("-" + CODIGO, "-deadbeef")
        self.assertTrue(N.situacao_da_documentacao(conversa, {}).startswith(N.T["retomar_atrasada"].split("{")[0]))

    def test_A58_falha_em_parte_seguinte_diz_ate_onde_gravou(self):
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(*[registro("q%d" % i, "Mensagem longa %d " % i + "x" * 300) for i in range(3)])
        with mock.patch.object(N, "LIMITE_DA_PARTE", 400), redator(neutra(), {}, {}):
            motivo = N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(motivo)
        falha = [r for r in cena.rodadas() if r["resultado"] == N.T["res_falhou"]][-1]
        self.assertTrue(any(N.T["obs_parcial"].split("{")[0] in o for o in falha["observacoes"]), falha)

    def test_A39_releitura_atualiza_a_atividade(self):
        cena = Cena(self)
        cena.verificar()
        N.gravar_estado(CONVERSA, {"atividade": 1.0}, "claude-code")
        cena.acrescentar(pedido("a1"))

        momentos = []

        def grava_outro_pedido(*args, **kw):
            if not momentos:
                # A hora da 1ª leitura já passou: só a releitura grava uma atividade a partir daqui.
                time.sleep(0.02)
                momentos.append(time.time())
                cena.acrescentar(pedido("a2"))
            return neutra(), INFO
        with mock.patch.object(N, "chamar_redator", side_effect=grava_outro_pedido):
            cena.verificar()
        self.assertGreaterEqual(cena.estado()["atividade"], momentos[0])


class Adaptadores(unittest.TestCase):
    def test_A16_banco_do_editor_que_some_e_volta(self):
        cena = Cena(self)
        grok = N.carregar_adaptador("grok-build-editor")
        historico = cena.raiz / "editor.jsonl"
        historico.write_text(json.dumps({"role": "user", "message": {"content": [{"type": "text", "text": "Oi"}]}})
                             + "\n", encoding="utf-8")
        ident = {"superficie": "grok-build-editor", "conversa": "sem-banco", "historico": str(historico)}
        leitura = grok.ler(ident, {"jsonl": 0, "banco": 7}, {})
        self.assertIsNone(leitura["posicao"]["banco"], "a posição do banco que sumiu é esquecida")
        self.assertEqual((leitura["posicao"]["fonte"], leitura["caracteres"]), ("jsonl", 2),
                         "sem o banco, o volume passa para o JSONL")

    def test_A56_pasta_de_dados_relativa_vira_absoluta(self):
        with mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_DADOS": "relativa/dados"}):
            self.assertTrue(N.pasta_de_dados().is_absolute())

    def test_A61_duracao_inclui_a_partida(self):
        """R06: a duração gravada pelo gatilho, medida de fora do processo, cabe no tempo do processo inteiro e passa
        do tempo que o programa leva depois de carregado, porque soma a partida do Python."""
        cena = Cena(self)
        programa = Path(N.__file__)
        ambiente = dict(os.environ, HOPPER_DOCUMENTATION_DADOS=str(cena.dados), HOPPER_DOCUMENTATION_RUN="")
        inicio = time.monotonic()
        subprocess.run([sys.executable, str(programa), "gatilho"], input=b"{}", env=ambiente, check=True)
        total = (time.monotonic() - inicio) * 1000
        linha = [l for l in N.linhas_do_registro("verificacoes.jsonl") if l["tipo"] == "gatilho"][-1]
        self.assertGreater(linha["duracao_ms"], 0)
        self.assertLessEqual(linha["duracao_ms"], total + 1)
        # Dentro do mesmo processo, a parte da partida faz a duração ser maior que o tempo desde a 1ª instrução.
        self.assertGreater(N.PARTIDA, 0)
        self.assertGreaterEqual(N.duracao_ms(), int((time.monotonic() - N.INICIO) * 1000))


if __name__ == "__main__":
    unittest.main()
