"""Testes do executor das correções da versão 3.3.4, que vêm da última revisão, a da 3.3.3: as pioras E01 a E06 e os
ajustes pequenos ligados a elas. `ITENS` liga cada piora e cada ajuste ao teste dele, e `test_mapa` confere a lista: o
teste existe e cita o item no nome ou na descrição. Só biblioteca padrão, Python 3.9."""
import ast
import json
import types
import unittest
from unittest import mock

from carregar import IDIOMA, N, RAIZ
from test_revisao import CODIGO, CONVERSA, INFO, PROGRAMA, Cena, neutra, redator, registro
from test_revisao_331 import relevante
from test_revisao_332 import pendencia, ultima

CODEX = N.carregar_adaptador("codex")
GROK = N.carregar_adaptador("grok-build-editor")
AQUI, AVALIACOES, PEDIDOS = "dev/tests/test_revisao_334.py", "dev/aceite/testes/test_avaliacoes.py", "dev/tests/test_revisao_332.py"
ITENS = {
    "E01": (AQUI, "test_E01_divisao_antes_de_comentario_nao_e_pedido"),
    "E02": (AQUI, "test_E02_E03_escapes_do_json_na_saida_bruta"),
    "E03": (AQUI, "test_E02_E03_escapes_do_json_na_saida_bruta"),
    "E04": (AQUI, "test_E04_copia_e_baixa_pela_mesma_leitura"),
    "E05": (AQUI, "test_E05_fim_de_turno_sem_itens_e_copiado"),
    "E06": (PEDIDOS, "test_C09_leitor_igual_ao_bash"),
    "D01": (AQUI, "test_D01_diario_da_3_3_0_so_onde_o_resumo_ja_foi_gravado"),
    "A07": (AQUI, "test_A07_origem_de_mudanca_que_e_o_proprio_item_sai"),
    "A46": (AVALIACOES, "test_C27_resposta_final_e_a_ultima"),
    "B03": (AQUI, "test_B03_diario_da_3_3_2_nao_repete_a_mudanca_ja_feita"),
    "C10": (AQUI, "test_C10_posicao_da_3_3_2_sem_o_campo_contado"),
}


class Pioras(unittest.TestCase):
    def setUp(self):
        N.usar_idioma(IDIOMA)

    def test_E01_divisao_antes_de_comentario_nao_e_pedido(self):
        """E01: no código do Codex, a barra de uma divisão não abre uma expressão regular. O exemplo com `cmd` dentro
        do comentário que vem depois da divisão não é pedido, e a chamada de verdade depois da divisão é."""
        chamada = "python3 /tmp/hopper_documentation.py pedido --conversa deadbeef"
        for inicio in ("const total={in:8}; const media=total.in / 2; ", "let i=1; i++ / 2; ", "const m = (a + b) / 2; "):
            comentario = inicio + '// await tools.exec_command({cmd:"%s"});' % chamada
            self.assertEqual(CODEX.texto_do_codigo(comentario), "", comentario)
            real = inicio + 'await tools.exec_command({cmd:"%s"});' % chamada
            self.assertEqual(CODEX.texto_do_codigo(real), chamada, real)

    def test_E02_E03_escapes_do_json_na_saida_bruta(self):
        """E02: na saída bruta, as aspas e a tabulação escritas em código Unicode valem como aspas e como espaço para a
        ocultação. E03: o endereço com só 1 das barras escapada, com os dois-pontos em código Unicode ou com o caminho
        escapado tem a credencial ocultada."""
        campo, marcador = "sen" + "ha", "MARCADOR" + "x9Z"
        for bruto in ('{"text":"%s: \\u0022inicio %s\\u0022"}' % (campo, marcador),
                      '{"text":"%s:\\u0009%s"}' % (campo, marcador),
                      '{"text":"%s:\\u000a%s"}' % (campo, marcador),
                      '{"text":"redis:/\\/:%s@cache"}' % marcador, '{"text":"redis:\\//:%s@cache"}' % marcador,
                      '{"text":"redis\\u003a\\/\\/:%s@cache"}' % marcador,
                      '{"text":"https:\\/\\/hooks.slack.com\\/services\\/T0000\\/B0000\\/%s%s"}' % (marcador, marcador)):
            self.assertNotIn(marcador, N.ocultar(N.json_legivel(bruto)), bruto)

    def test_E04_copia_e_baixa_pela_mesma_leitura(self):
        """E04 e C06: outra leitura avança o estado entre a leitura da rodada e a gravação dela. A rodada fica com o
        volume e os pedidos do estado, e a cópia segue o que o estado guarda, e não o que a leitura dela mediu. Sem
        outra leitura no meio, vale o que a leitura da rodada informou."""
        cena = Cena(self)
        cena.verificar()
        ctx = N.Contexto(cena.estado(), "pedido", cena.config)
        N.usar_idioma(IDIOMA)
        posicao = cena.estado()["posicao"]
        medida = {"posicao": posicao, "linhas": 0, "caracteres": 0, "imagens": 0, "pedidos": [], "projeto": "",
                  "extra": {"leitura_codex": "app-server", "ultimo_item": "t0/i0"}}

        def com_avanco(*_):
            N.gravar_estado(CONVERSA, {"posicao": posicao + 7, "ultimo_item": "t1/i1", "leitura_codex": "app-server"},
                            "claude-code")
            return medida
        with mock.patch.object(N, "ler_parte_nova", side_effect=com_avanco):
            _, limite, _ = N.volume_antes_da_rodada(ctx)
        self.assertEqual((limite, ctx.extra_da_leitura["ultimo_item"]), (posicao + 7, "t1/i1"))
        with mock.patch.object(N, "ler_parte_nova", return_value=dict(medida, posicao=posicao + 7)):
            N.volume_antes_da_rodada(ctx)
        self.assertEqual(ctx.extra_da_leitura["ultimo_item"], "t0/i0")

    def test_E05_fim_de_turno_sem_itens_e_copiado(self):
        """E05 e R24: no Codex, o turno interrompido sem nenhum item gera só o registro de fim de turno. A cópia de uma
        rodada que não mediu nenhum item leva esse registro, e a que mediu leva os registros de fim de turno que vêm
        logo depois do item medido, mas não o item que chegou depois."""
        Cena(self)

        def copiados(turnos, ultimo):
            ctx = types.SimpleNamespace(conversa="c-codex", superficie="codex", config={}, limite_da_copia=0,
                                        extra_da_leitura={"leitura_codex": "app-server", "ultimo_item": ultimo})
            with mock.patch.object(CODEX, "AppServer"), mock.patch.object(CODEX, "executavel_do_codex", return_value="codex"), \
                    mock.patch.object(CODEX, "turno_da_ancora", return_value=None), \
                    mock.patch.object(CODEX, "ler_conversa", return_value=({}, turnos)):
                return [r["_id"] for r in CODEX.registros_da_copia(ctx)]

        vazio = {"id": "t0", "startedAt": 1, "completedAt": 2, "status": "interrupted", "items": []}
        com_item = {"id": "t1", "startedAt": 3, "completedAt": 4, "status": "completed", "items": [{"id": "i1"}]}
        depois = {"id": "t2", "startedAt": 5, "status": "inProgress", "items": [{"id": "i2"}]}
        self.assertEqual(copiados([vazio], ""), ["t0/status"])
        self.assertEqual(copiados([vazio, com_item], ""), ["t0/status"])
        self.assertEqual(copiados([com_item, dict(vazio, id="t9"), depois], "t1/i1"), ["t1/i1", "t9/status"])


class Ajustes(unittest.TestCase):
    def test_D01_diario_da_3_3_0_so_onde_o_resumo_ja_foi_gravado(self):
        """D01 e R47: o diário da 3.3.0 não guarda a origem. Ele só se aplica na pasta em que o documento 3 já tem o
        bloco do intervalo dele. Em outra conversa com o mesmo identificador, mesmo com as mensagens do intervalo, o
        diário fica onde está e não chega aos documentos."""
        cena = Cena(self)
        cena.verificar()
        n = ultima(cena)
        resposta = relevante(n, itens=[pendencia()])
        antigo = N.subpasta("diarios") / ("%s-M1-M%d.json" % (N.nome_seguro(CONVERSA), n))
        antigo.write_text(json.dumps({"resposta": resposta, "mapa": {"N1": "PD1-" + CODIGO}, "modelos": {},
                                      "executavel": "simulado", "tentativas": ""}), encoding="utf-8")
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 1)
        self.assertTrue(antigo.exists())
        self.assertNotIn("### PD1-" + CODIGO, N.ler_se_der(cena.doc / N.T["d6"]))

    def test_A07_origem_de_mudanca_que_e_o_proprio_item_sai(self):
        """A07 e R35: a mudança de um item não ganha o próprio item como origem. A origem que, depois de juntar 2 itens
        novos de mesmo texto, passa a ser o item mudado sai, e a mensagem de origem fica."""
        cena = Cena(self)
        cena.verificar()
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        alvo, m1 = "PD1-" + CODIGO, "M1-" + CODIGO
        encerrada = N.T["situacoes"]["PD"][1] + m1
        with N.trava_da_pasta(cena.doc):
            N.aplicar_mudancas(cena.doc, {"mudancas": [{"id": alvo, "situacao": encerrada, "origem": [m1, alvo]}]}, {})
        bloco = dict(N.blocos_de_itens((cena.doc / N.T["d6"]).read_text(encoding="utf-8")))[alvo]
        origem = [linha for linha in bloco.splitlines() if linha.startswith("- %s:" % N.T["origem"])]
        self.assertEqual(origem, ["- %s: %s" % (N.T["origem"], m1)])
        self.assertEqual(N.situacao_do_bloco(bloco), encerrada)

    def test_B03_diario_da_3_3_2_nao_repete_a_mudanca_ja_feita(self):
        """B03 e R47: o diário gravado pela 3.3.2 guarda só a situação de antes. A mudança cujas origens já estão no
        bloco do item já foi aplicada, e a recuperação não a repete, mesmo que outra rodada tenha devolvido o item à
        situação de antes."""
        cena = Cena(self)
        cena.verificar()
        aberta, encerrada = N.T["situacoes"]["PD"][0], N.T["situacoes"]["PD"][1]
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        alvo, m1, m2 = "PD1-" + CODIGO, "M1-" + CODIGO, "M2-" + CODIGO
        mudanca = {"id": alvo, "situacao": encerrada + m2, "origem": [m2]}
        with N.trava_da_pasta(cena.doc):
            N.aplicar_mudancas(cena.doc, {"mudancas": [mudanca]}, {})
            N.aplicar_mudancas(cena.doc, {"mudancas": [{"id": alvo, "situacao": aberta, "origem": [m1]}]}, {})
            N.aplicar_mudancas(cena.doc, {"mudancas": [mudanca]}, {}, antes={alvo: aberta})
        bloco = dict(N.blocos_de_itens((cena.doc / N.T["d6"]).read_text(encoding="utf-8")))[alvo]
        self.assertEqual(N.situacao_do_bloco(bloco), aberta)
        # Controle: a mesma mudança, ainda não aplicada, vale com o diário da 3.3.2.
        outra = {"id": alvo, "situacao": encerrada + "M3-" + CODIGO, "origem": ["M3-" + CODIGO]}
        with N.trava_da_pasta(cena.doc):
            N.aplicar_mudancas(cena.doc, {"mudancas": [outra]}, {}, antes={alvo: aberta})
        bloco = dict(N.blocos_de_itens((cena.doc / N.T["d6"]).read_text(encoding="utf-8")))[alvo]
        self.assertEqual(N.situacao_do_bloco(bloco), outra["situacao"])

    def test_C10_posicao_da_3_3_2_sem_o_campo_contado(self):
        """C10 e C13: a posição do editor do Grok Build gravada pela 3.3.2 não tem o campo `contado`. O banco já contou o
        que o JSONL tinha até ela, e esse ponto vale como o `contado` na 1ª leitura da versão nova, também quando o
        banco está travado nessa leitura."""
        import sqlite3
        import test_grok_build as apoio
        caso = apoio.Editor("test_banco_travado_na_1a_leitura_conta_na_seguinte")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        mensagem = {"role": "user", "message": {"content": [{"type": "text", "text": "abcd"}]}}
        caso.grava(mensagem)
        caso.banco.parent.mkdir(parents=True)
        apoio.banco(caso.banco, apoio.usuario("abcd"))
        antiga = {k: v for k, v in GROK.ler(caso.ident(), 0, {})["posicao"].items() if k != "contado"}
        caso.grava(mensagem, mensagem, mensagem, modo="a")
        apoio.banco(caso.banco, apoio.usuario("abcd"), apoio.usuario("abcd"), apoio.usuario("abcd"))
        trava = sqlite3.connect(str(caso.banco), isolation_level=None)
        trava.execute("PRAGMA locking_mode=EXCLUSIVE")
        trava.execute("BEGIN EXCLUSIVE")
        travada = GROK.ler(caso.ident(), antiga, {})
        trava.close()
        caso.banco.unlink()
        ausente = GROK.ler(caso.ident(), travada["posicao"], {})
        self.assertEqual((travada["caracteres"], ausente["caracteres"]), (0, 12))


class Documentos(unittest.TestCase):
    def test_mapa(self):
        """Cada piora E01 a E06 e cada ajuste aponta para um teste que existe e que cita o item no nome ou na
        descrição."""
        self.assertEqual(sorted(i for i in ITENS if i.startswith("E")), ["E%02d" % n for n in range(1, 7)])
        for item, (arquivo, metodo) in ITENS.items():
            arvore = ast.parse((RAIZ / arquivo).read_text(encoding="utf-8"))
            achados = [f for f in ast.walk(arvore) if isinstance(f, ast.FunctionDef) and f.name == metodo]
            self.assertEqual(len(achados), 1, "%s: %s não existe em %s" % (item, metodo, arquivo))
            self.assertIn(item, metodo + " " + (ast.get_docstring(achados[0]) or ""), "%s: %s não cita o item" % (item, metodo))


if __name__ == "__main__":
    unittest.main()
