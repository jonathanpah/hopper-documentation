"""Testes do executor das correções da versão 3.3.2, que vêm da revisão da 3.3.1: os itens que seguiam abertos por uma
variante da falha e as pioras C01 a C18. Cada teste leva no nome o item que cobre e repete a prova da revisão. `ITENS`
liga cada um dos 46 itens da revisão e cada piora ao teste dele, e `test_B21` confere a lista inteira. Só biblioteca
padrão, Python 3.9."""
import fcntl
import hashlib
import io
import argparse
import contextlib
import json
import os
import re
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

from carregar import CASOS, CLAUDE, IDIOMA, N, RAIZ
from test_revisao import CODIGO, CONVERSA, INFO, PROGRAMA, Cena, neutra, pedido, redator, registro
from test_revisao_331 import conclusoes, recusa, relevante, ultima_mensagem_da_entrada

CODEX = N.carregar_adaptador("codex")
AQUI, T331, GROK, GATILHO, CONFERIDOR, REPOSITORIO, AVALIACOES, REDATOR = (
    "dev/tests/test_revisao_332.py", "dev/tests/test_revisao_331.py", "dev/tests/test_grok_build.py",
    "dev/aceite/testes/test_gatilho.py", "dev/aceite/testes/test_conferidor.py", "dev/aceite/testes/test_repositorio.py",
    "dev/aceite/testes/test_avaliacoes.py", "dev/aceite/testes/test_redator.py")

# Item da revisão da 3.3.1 -> arquivo e teste que falha se o defeito voltar.
ITENS = {
    "A01": (T331, "test_A01_baixa_sob_a_trava_da_rodada"),
    "A05": (AQUI, "test_A05_pasta_trocada_durante_a_espera_da_trava"),
    "A06": (T331, "test_A06_B08_nome_de_modelo_sensivel"),
    "A07": (AQUI, "test_A07_C15_substituicao_por_si_mesmo_e_motivo_do_encerramento"),
    "A08": (T331, "test_A08_retorno_de_carro_no_cabecalho_citado"),
    "A09": (AQUI, "test_C09_leitor_igual_ao_bash"),
    "A12": (AQUI, "test_A12_B07_documento_2_de_outro_codigo_e_bloco_que_nao_e_neutro"),
    "A13": (T331, "test_A13_troca_antes_dos_ultimos_bytes_e_impressao_antiga"),
    "A17": (GATILHO, "test_R09_lista_na_fila_e_tipo_desconhecido_calculados_a_mao"),
    "A19": (AQUI, "test_A19_valor_colado_na_marca_e_aspas_curvas"),
    "A22": (AQUI, "test_A22_copia_do_codex_para_no_item_medido"),
    "A26": (GATILHO, "test_R09_referencia_le_banco_com_sinais_no_caminho"),
    "A30": (AQUI, "test_A30_nome_da_saida_nao_volta_no_processo"),
    "A33": (CONFERIDOR, "test_F9_inversoes_do_roteiro_nos_2_idiomas"),
    "A35": (CONFERIDOR, "test_F4_origem_e_situacao_por_inteiro"),
    "A36": (AQUI, "test_A36_parte_nova_de_outra_sessao_nao_e_copiada"),
    "A42": (REDATOR, "test_R31_redator_nao_grava_fora_da_pasta_de_dados"),
    "A43": (REPOSITORIO, "test_R55_formatos_do_texto_inteiro_em_casos_comuns"),
    "A45": (AQUI, "test_C14_resumo_da_ci_roda_a_etapa_inteira"),
    "A46": (AVALIACOES, "test_C27_so_a_chamada_da_ia_conta"),
    "A50": (AQUI, "test_A50_B20_C17_guias"),
    "A51": (AQUI, "test_A51_spec_sem_aprovacao_pendente"),
    "A53": (AVALIACOES, "test_C27_saida_fora_da_pasta_de_aceite"),
    "A54": (AQUI, "test_C05_C18_A54_escapes_do_json_na_saida_bruta"),
    "A57": (T331, "test_A30_A57_saida_ativa_fica_e_reabre_privada"),
    "B01": (AQUI, "test_B01_limpeza_usa_o_descritor_da_pasta"),
    "B02": (AQUI, "test_B02_C07_origem_do_diario_pelas_ancoras_e_pela_pasta_fisica"),
    "B03": (AQUI, "test_B03_mudanca_ja_feita_nao_volta_na_recuperacao"),
    "B04": (AQUI, "test_B04_recusa_lida_pela_medicao_da_rodada"),
    "B05": (T331, "test_B05_pedido_proprio_volta_quando_a_rodada_sincrona_falha"),
    "B06": (T331, "test_B06_historico_reescrito_nao_repete_pedido_atendido"),
    "B07": (AQUI, "test_A12_B07_documento_2_de_outro_codigo_e_bloco_que_nao_e_neutro"),
    "B08": (T331, "test_A06_B08_nome_de_modelo_sensivel"),
    "B09": (T331, "test_B09_leitura_antiga_nao_recua_a_posicao"),
    "B10": (GROK, "test_banco_que_some_e_volta_adiantado_nao_perde_volume"),
    "B11": (AQUI, "test_B11_parada_entre_a_linha_final_e_a_marca_nao_duplica"),
    "B12": (AQUI, "test_B12_codigo_do_codex_com_chave_entre_aspas"),
    "B13": (CONFERIDOR, "test_F9_inversoes_do_roteiro_nos_2_idiomas"),
    "B14": (AQUI, "test_C14_resumo_da_ci_roda_a_etapa_inteira"),
    "B15": (AQUI, "test_B15_turno_sem_modelo_fica_nao_informado"),
    "B16": (T331, "test_B16_falha_da_data_nao_tira_a_linha_do_gatilho"),
    "B17": (T331, "test_B17_aviso_da_leitura_da_rodada_vai_ao_registro"),
    "B18": (T331, "test_B02_B18_diario_de_outra_origem_nao_entra"),
    "B19": (T331, "test_B19_primeira_linha_do_rollout_sem_objeto"),
    "B20": (AQUI, "test_A50_B20_C17_guias"),
    "B21": (AQUI, "test_B21_cada_item_tem_o_teste_dele"),
    "C01": (AQUI, "test_C01_comentario_nao_leva_o_pedido_a_outra_conversa"),
    "C02": (AQUI, "test_C02_diario_da_3_3_0_e_aplicado"),
    "C03": (AQUI, "test_C03_pedido_que_chega_depois_da_copia_fica_na_fila"),
    "C04": (AQUI, "test_C04_leitura_mais_longa_e_relida"),
    "C05": (AQUI, "test_C05_C18_A54_escapes_do_json_na_saida_bruta"),
    "C06": (AQUI, "test_C06_trava_antiga_exclui_a_nova"),
    "C07": (AQUI, "test_B02_C07_origem_do_diario_pelas_ancoras_e_pela_pasta_fisica"),
    "C08": (AQUI, "test_C08_falha_da_rodada_nao_vira_pedido_atendido"),
    "C09": (AQUI, "test_C09_mesma_reescrita_lida_2_vezes_soma_1_vez"),
    "C10": (GROK, "test_banco_travado_e_depois_ausente_conta_o_jsonl_inteiro"),
    "C11": (AQUI, "test_C09_leitor_igual_ao_bash"),
    "C12": (AQUI, "test_C09_leitor_igual_ao_bash"),
    "C13": (CONFERIDOR, "test_F9_inversoes_do_roteiro_nos_2_idiomas"),
    "C14": (AQUI, "test_C14_resumo_da_ci_roda_a_etapa_inteira"),
    "C15": (AQUI, "test_A07_C15_substituicao_por_si_mesmo_e_motivo_do_encerramento"),
    "C16": (AQUI, "test_C16_estado_guarda_a_impressao_da_chamada"),
    "C17": (AQUI, "test_A50_B20_C17_guias"),
    "C18": (AQUI, "test_C05_C18_A54_escapes_do_json_na_saida_bruta"),
}
TODOS = (["A01", "A05", "A06", "A07", "A08", "A09", "A12", "A13", "A17", "A19", "A22", "A26", "A30", "A33", "A35", "A36",
          "A42", "A43", "A45", "A46", "A50", "A51", "A53", "A54", "A57"]
         + ["B%02d" % n for n in range(1, 22)] + ["C%02d" % n for n in range(1, 19)])


def ident(cena):
    return {"superficie": "claude-code", "conversa": CONVERSA, "historico": str(cena.historico), "projeto": str(cena.projeto)}


def ultima(cena):
    return N.Documento2(cena.pasta() / N.T["d2"]).mensagens()[-1]["n"]


def pendencia(n=1):
    return {"ref": "N1", "tipo": "PD", "texto": "Escolher o formato.", "origem": ["M%d-%s" % (n, CODIGO)],
            "situacao": N.T["situacoes"]["PD"][0], "recomendacao": "", "depende_de": ""}


def para_na_1a_chamada(original):
    chamadas = []

    def funcao(*args, **kw):
        chamadas.append(1)
        if len(chamadas) == 1:
            raise KeyboardInterrupt
        return original(*args, **kw)
    return funcao


def pedido_da_testemunha(registro_):
    if not registro_.exists():
        return None
    for linha in registro_.read_text(encoding="utf-8").splitlines():
        argumentos = json.loads(linha)
        if argumentos[:1] == ["pedido"]:
            # Os argumentos como o programa os lê (Anexo I): só `--conversa`, e o argumento que ele não conhece o faz
            # sair com erro, sem pedido.
            leitor = argparse.ArgumentParser(add_help=False)
            leitor.add_argument("--conversa", default="")
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    return leitor.parse_args(argumentos[1:]).conversa
            except SystemExit:
                continue
    return None


class Pedidos(unittest.TestCase):
    @unittest.skipUnless(os.path.exists("/bin/bash"), "sem /bin/bash para a testemunha")
    def test_C09_leitor_igual_ao_bash(self):
        """C09: cada comando de `dev/aceite/casos/c09/comandos.json` roda de verdade no bash, com um programa testemunha no
        lugar do programa do plugin, que só grava os argumentos que recebeu. O leitor do programa acha o pedido, com o
        mesmo código, exatamente nos comandos em que a testemunha rodou. Os casos trazem as provas da revisão: o
        comentário, o separador entre aspas, a continuação de linha, o redirecionamento, o heredoc, o shell com
        variáveis antes e, da revisão da 3.3.3, a cerquilha depois de um separador escapado (E06) e as crases."""
        raiz = Path(tempfile.mkdtemp(prefix="c09-")).resolve()
        self.addCleanup(shutil.rmtree, str(raiz), True)
        observado = raiz / "observado"
        codigo = "import json, sys\nwith open(%r, 'a') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n" % str(observado)
        (raiz / "com espaco").mkdir()
        sem_espaco, com_espaco = raiz / "hopper_documentation.py", raiz / "com espaco" / "hopper_documentation.py"
        for programa in (sem_espaco, com_espaco):
            programa.write_text(codigo, encoding="utf-8")
        trocas = (("{E}", str(com_espaco).replace(" ", "\\ ")), ("{Q}", str(com_espaco)), ("{P}", str(sem_espaco)))
        ambiente = {"HOME": str(raiz), "PATH": os.path.dirname(sys.executable) + ":/bin:/usr/bin",
                    "PYTHONDONTWRITEBYTECODE": "1"}
        casos = json.loads((CASOS / "c09" / "comandos.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(casos), 80)
        for caso in casos:
            with self.subTest(caso=caso["nome"]):
                if observado.exists():
                    observado.unlink()
                pasta = Path(tempfile.mkdtemp(dir=str(raiz)))
                comando = caso.get("argv") or caso["comando"]
                for marca, valor in trocas:
                    comando = [p.replace(marca, valor) for p in comando] if isinstance(comando, list) \
                        else comando.replace(marca, valor)
                argumentos = comando if isinstance(comando, list) else ["/bin/bash", "--noprofile", "--norc", "-c", comando]
                subprocess.run(argumentos, cwd=str(pasta), env=ambiente, capture_output=True, timeout=60)
                real = pedido_da_testemunha(observado)
                self.assertEqual(real, caso["pedido"], "o arquivo de casos diverge da execução no bash")
                self.assertEqual(N.codigo_do_pedido(comando), real)

    def test_C01_comentario_nao_leva_o_pedido_a_outra_conversa(self):
        """C09: o comentário depois do pedido acaba no fim da linha. A opção `--conversa` do comando da linha seguinte
        não entra no pedido, que segue sendo o da própria conversa, e a rodada é a desta conversa."""
        comando = 'python3 "%s" pedido # fim\necho --conversa deadbeef' % PROGRAMA
        self.assertEqual(N.codigo_do_pedido(comando), "")
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1", comando))
        with mock.patch.object(N, "rodada_do_pedido", return_value=None) as outra, redator():
            linha = cena.verificar()
        self.assertEqual((outra.call_count, linha["pedido"], linha["rodada"]), (0, True, "pedido"))

    def test_B12_codigo_do_codex_com_chave_entre_aspas(self):
        """C09: no código do `exec` do Codex, a chave `cmd` vale com ou sem aspas, e a chave dentro de um comentário
        ou de outra cadeia não é comando."""
        def pedidos(codigo):
            achados = []
            CODEX.pedidos_do_item({"type": "custom_tool_call", "name": "exec", "call_id": "c1", "input": codigo},
                                  achados, set())
            return [c for _, c in achados]
        chamada = "python3 %s pedido" % PROGRAMA
        self.assertEqual(pedidos('await tools.exec_command({"cmd":"%s"})' % chamada), [""])
        self.assertEqual(pedidos("await tools.exec_command({ 'command' : '%s --conversa abc12345' })" % chamada),
                         ["abc12345"])
        self.assertEqual(pedidos('// exemplo {cmd: "%s"}\nconsole.log(1)' % chamada), [])
        self.assertEqual(pedidos('/* {cmd: "%s"} */ f()' % chamada), [])
        self.assertEqual(pedidos("const exemplo = 'cmd: \"%s\"';" % chamada), [])
        self.assertEqual(pedidos('({cmd: "curl https://example.com/a && %s"})' % chamada), [""])

    def test_B04_recusa_lida_pela_medicao_da_rodada(self):
        """C09: a recusa do pedido chega depois da leitura da verificação e antes da rodada. A leitura que a rodada faz
        antes da cópia acha a recusa, e não existe rodada nem chamada ao redator."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1"))
        original = N.decidir_e_rodar

        def chega_a_recusa(*args):
            cena.acrescentar(recusa("t-p1"))
            return original(*args)
        with mock.patch.object(N, "decidir_e_rodar", side_effect=chega_a_recusa), \
                mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            linha = cena.verificar()
        estado = cena.estado()
        self.assertEqual((chamada.call_count, linha["pedido"], linha["rodada"]), (0, False, ""))
        self.assertEqual((estado["pedidos_pendentes"], estado.get("pedidos_feitos") or []), ([], []))
        self.assertFalse((cena.pasta() / N.T["d7"]).exists())

    def test_C03_pedido_que_chega_depois_da_copia_fica_na_fila(self):
        """C06: a rodada síncrona já copiou M6 e espera o redator. Chegam M7 e 1 pedido, e outra verificação grava o
        pedido na fila e para antes de decidir. A rodada, ao terminar, não dá baixa nesse pedido, e a verificação
        seguinte faz a rodada dele."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem da 1ª rodada."))
        feito = []

        def chega_o_pedido(ctx, entrada):
            if not feito:
                feito.append(1)
                cena.acrescentar(registro("n2", "Mensagem nova."), pedido("p1"))
                with mock.patch.object(N, "decidir_e_rodar", side_effect=KeyboardInterrupt), \
                        self.assertRaises(KeyboardInterrupt):
                    cena.verificar()
            return neutra(), INFO
        with mock.patch.object(N, "chamar_redator", side_effect=chega_o_pedido):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        chamada = N.identificador_de_chamada("t-p1")
        estado = cena.estado()
        self.assertEqual(estado["pedidos_pendentes"], [[chamada, ""]])
        self.assertNotIn(chamada, estado.get("pedidos_feitos") or [])
        with redator():
            linha = cena.verificar()
        self.assertEqual((linha["pedido"], linha["rodada"]), (True, "pedido"))
        self.assertIn("Mensagem nova.", (cena.pasta() / N.T["d2"]).read_text(encoding="utf-8"))
        self.assertEqual(cena.estado()["pedidos_pendentes"], [])

    def test_C04_leitura_mais_longa_e_relida(self):
        """C06 e R12: a verificação leu até o pedido, mas outra leitura, mais curta, gravou a posição antes dela. A
        verificação descarta a leitura atrasada, deixa a marca de releitura e lê de novo a partir da posição gravada:
        o pedido é atendido no mesmo turno, e a posição chega ao fim do arquivo."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem antes do pedido."))
        curta = N.ler_parte_nova(ident(cena), CLAUDE, cena.estado())
        cena.acrescentar(pedido("p1"))
        original, feito = N.ler_parte_nova, []

        def outra_grava_antes(ident_, adaptador, estado):
            leitura = original(ident_, adaptador, estado)
            if not feito:
                feito.append(1)
                N.gravar_estado(CONVERSA, dict(curta["extra"], posicao=curta["posicao"]), "claude-code")
            return leitura
        with mock.patch.object(N, "ler_parte_nova", side_effect=outra_grava_antes), redator():
            linha = cena.verificar()
        estado = cena.estado()
        self.assertEqual((linha["pedido"], linha["rodada"]), (True, "pedido"))
        self.assertEqual(estado["posicao"], cena.historico.stat().st_size)
        self.assertEqual((estado["pedidos_pendentes"], bool(estado.get("releitura"))), ([], False))

    def test_C08_falha_da_rodada_nao_vira_pedido_atendido(self):
        """C06: a rodada do pedido falha na cópia. O pedido sai da fila sem entrar nos atendidos, e o histórico relido
        do início traz o pedido de volta e a rodada dele."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1"))
        with mock.patch.object(N, "copiar", side_effect=N.Falha("cópia de teste")):
            linha = cena.verificar()
        estado = cena.estado()
        self.assertEqual((linha["pedido"], estado["pedidos_pendentes"], estado.get("pedidos_feitos") or []), (True, [], []))
        self.assertFalse((cena.pasta() / N.T["d7"]).exists())
        linhas = [json.loads(l) for l in cena.historico.read_text(encoding="utf-8").splitlines() if l.strip()]
        cena.historico.write_text("".join(json.dumps(l, ensure_ascii=False, separators=(", ", ":  ")) + "\n"
                                          for l in linhas), encoding="utf-8")
        N.gravar_estado(CONVERSA, {"ultima_falha": None}, "claude-code")
        with redator(relevante(1)):
            linha = cena.verificar()
        self.assertEqual((linha["pedido"], linha["rodada"]), (True, "pedido"))
        self.assertTrue((cena.pasta() / N.T["d7"]).is_file())
        self.assertEqual(cena.estado()["pedidos_feitos"], [N.identificador_de_chamada("t-p1")])

    def test_C09_mesma_reescrita_lida_2_vezes_soma_1_vez(self):
        """C06: o começo do histórico muda sem mudar o tamanho, e 2 leituras partem da impressão antiga. A 1ª grava o
        volume do arquivo relido. A 2ª acha no estado a impressão nova e não soma o mesmo volume de novo."""
        cena = Cena(self)
        cena.verificar()
        N.gravar_estado(CONVERSA, {"pendente": 0}, "claude-code")
        dados = cena.historico.read_bytes()
        alvo = dados.index(b"2026-")
        cena.historico.write_bytes(dados[:alvo] + b"2027-" + dados[alvo + 5:])
        original, feito, somado = N.ler_parte_nova, [], []

        def outra_grava_antes(ident_, adaptador, estado):
            leitura = original(ident_, adaptador, estado)
            if not feito:
                feito.append(1)
                outra = original(ident_, adaptador, cena.estado())
                somado.append(N.tokens_da_leitura(outra, "claude-code"))
                N.gravar_estado(CONVERSA, dict(outra["extra"], posicao=outra["posicao"], pendente=somado[0]), "claude-code")
            return leitura
        with mock.patch.object(N, "ler_parte_nova", side_effect=outra_grava_antes):
            cena.config["limite_tokens"] = 10 ** 9
            (cena.dados / "config.json").write_text(json.dumps({"idioma": IDIOMA, "limite_tokens": 10 ** 9}), encoding="utf-8")
            cena.verificar()
        self.assertGreater(somado[0], 0)
        self.assertEqual(cena.estado()["pendente"], somado[0])

    def test_C16_estado_guarda_a_impressao_da_chamada(self):
        """R23: o identificador da chamada vem do histórico sem ocultação. O estado guarda só a impressão dele, na fila
        e nos atendidos, e a recusa segue tirando o pedido pela impressão."""
        cena = Cena(self)
        cena.verificar()
        sensivel = "glpat" + "-" + "Zy9" * 8
        chamada = pedido("p1")
        chamada["message"]["content"][0]["id"] = sensivel
        cena.acrescentar(chamada)
        with mock.patch.object(N, "decidir_e_rodar", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            cena.verificar()
        self.assertNotIn(sensivel, json.dumps(cena.estado()))
        self.assertEqual(cena.estado()["pedidos_pendentes"], [[N.identificador_de_chamada(sensivel), ""]])
        with redator():
            cena.verificar()
        self.assertNotIn(sensivel, json.dumps(cena.estado()))
        self.assertEqual(cena.estado()["pedidos_feitos"], [N.identificador_de_chamada(sensivel)])
        # O estado gravado pela 3.3.1, com o identificador sem impressão, vale do mesmo jeito.
        self.assertEqual(N.chamadas_feitas({"pedidos_feitos": [sensivel]}), [N.identificador_de_chamada(sensivel)])

    def test_A36_parte_nova_de_outra_sessao_nao_e_copiada(self):
        """C05: só as linhas novas do histórico são de outra sessão. A rodada do pedido para na leitura que faz antes da
        cópia: o texto alheio não vai ao documento 2 nem ao redator. A cópia sem redator faz a mesma conferência."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("o1", "Texto de outra sessão.", sessao="outra-sessao"))
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            motivo = N.fazer_rodada(cena.estado(), "pedido", cena.config)
            copia = N.fazer_rodada(cena.estado(), "parada", cena.config, so_copia=True)
        self.assertIn(CONVERSA, motivo)
        self.assertIn(CONVERSA, copia)
        self.assertEqual(chamada.call_count, 0)
        self.assertNotIn("outra sessão", (cena.pasta() / N.T["d2"]).read_text(encoding="utf-8"))

    def test_A22_copia_do_codex_para_no_item_medido(self):
        """C06 e R24 (A22 e D08 da revisão da 3.3.2): no Codex lido pelo app-server, a cópia da rodada para no último
        item que a leitura da própria rodada mediu, mesmo que outra verificação já tenha avançado o estado, e leva junto o registro de interrupção
        desse turno. Sem item medido, não copia nada. Sem a medição, ou com a leitura pelo JSONL, a cópia leva tudo."""
        Cena(self)
        turnos = [{"id": "t1", "startedAt": 1, "completedAt": 2, "status": "interrupted",
                   "items": [{"id": "i1"}, {"id": "i2"}]},
                  {"id": "t2", "startedAt": 3, "status": "inProgress", "items": [{"id": "i3"}]}]
        N.gravar_estado("c-codex", {"superficie": "codex", "leitura_codex": "app-server", "ultimo_item": "t2/i3"})

        def copiados(limite, extra):
            ctx = types.SimpleNamespace(conversa="c-codex", superficie="codex", config={}, limite_da_copia=limite,
                                        extra_da_leitura=extra)
            with mock.patch.object(CODEX, "AppServer"), mock.patch.object(CODEX, "executavel_do_codex", return_value="codex"), \
                    mock.patch.object(CODEX, "turno_da_ancora", return_value=None), \
                    mock.patch.object(CODEX, "ler_conversa", return_value=({}, turnos)):
                return [r["_id"] for r in CODEX.registros_da_copia(ctx)]

        servidor = {"leitura_codex": "app-server"}
        self.assertEqual(copiados(2, dict(servidor, ultimo_item="t1/i2")), ["t1/i1", "t1/i2", "t1/status"])
        self.assertEqual(copiados(1, dict(servidor, ultimo_item="t1/i1")), ["t1/i1"])
        self.assertEqual(copiados(0, dict(servidor, ultimo_item="")), [])
        tudo = ["t1/i1", "t1/i2", "t1/status", "t2/i3"]
        self.assertEqual(copiados(None, dict(servidor, ultimo_item="t1/i1")), tudo)
        self.assertEqual(copiados(2, {"leitura_codex": "jsonl"}), tudo)
        self.assertEqual(copiados(2, {}), tudo)


class Recuperacao(unittest.TestCase):
    def test_C02_diario_da_3_3_0_e_aplicado(self):
        """R47: o diário que a 3.3.0 deixou, com o nome só pelo identificador e sem a origem, é aplicado depois da
        atualização. A rodada que parou depois do documento 3 ganha os itens, o handoff, o índice e 1 conclusão só."""
        cena = Cena(self)
        cena.verificar()
        n = ultima(cena)
        resposta = relevante(n, itens=[pendencia()])
        with N.trava_da_pasta(cena.doc):
            N.gravar_documento_3(cena.pasta(), CODIGO, resposta, 1, n, N.reservar_itens(cena.doc, CODIGO, resposta))
        antigo = N.subpasta("diarios") / ("%s-M1-M%d.json" % (N.nome_seguro(CONVERSA), n))
        antigo.write_text(json.dumps({"resposta": resposta, "mapa": N.reservar_itens(cena.doc, CODIGO, resposta),
                                      "modelos": {"m1": 3}, "executavel": "simulado", "tentativas": ""}),
                          encoding="utf-8")
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 0)
        self.assertIn("### PD1-" + CODIGO, (cena.doc / N.T["d6"]).read_text(encoding="utf-8"))
        self.assertTrue((cena.pasta() / N.T["d7"]).is_file())
        self.assertTrue((cena.doc / N.T["d1"]).is_file())
        self.assertEqual(len(conclusoes(cena)), 1)
        self.assertEqual(list((cena.dados / "diarios").iterdir()), [])

    def test_B02_C07_origem_do_diario_pelas_ancoras_e_pela_pasta_fisica(self):
        """C05 e R47: o diário guarda os registros da 1ª e da última mensagem do intervalo. Com outra conversa no mesmo
        caminho, as âncoras não conferem, e o diário sai sem ser aplicado. Com a mesma pasta escrita de outro jeito no
        estado, o diário vale."""
        cena = Cena(self)
        cena.verificar()
        n = ultima(cena)
        with mock.patch.object(N, "gravar_itens", side_effect=KeyboardInterrupt), redator(relevante(n, itens=[pendencia()])), \
                self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        diario = next((cena.dados / "diarios").iterdir())
        valor = json.loads(diario.read_text(encoding="utf-8"))
        mensagens = N.Documento2(cena.pasta() / N.T["d2"]).mensagens()
        self.assertEqual(valor["ancoras"], [mensagens[0]["primeiro"], mensagens[-1]["ultimo"]])
        ctx = N.Contexto(cena.estado(), "pedido", cena.config)
        self.assertFalse(N.diario_desta_conversa(ctx, cena.pasta(), dict(valor, ancoras=["outro", "registro"]), 1, n))
        maiuscula = cena.projeto.with_name(cena.projeto.name.upper())
        if maiuscula.exists() and os.path.samefile(str(maiuscula), str(cena.projeto)):
            outro = dict(valor, projeto=str(maiuscula / N.PASTA_DOC))
            self.assertNotEqual(outro["projeto"], valor["projeto"])
            self.assertTrue(N.diario_desta_conversa(ctx, cena.pasta(), outro, 1, n))
        self.assertFalse(N.diario_desta_conversa(ctx, cena.pasta(), dict(valor, projeto=str(cena.raiz / "outro")), 1, n))
        # A recuperação aplica o diário desta conversa e conclui a rodada.
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 0)
        self.assertIn("### PD1-" + CODIGO, (cena.doc / N.T["d6"]).read_text(encoding="utf-8"))

    def test_B03_mudanca_ja_feita_nao_volta_na_recuperacao(self):
        """R47: a rodada encerra PD1 e para antes do handoff. Outra rodada reabre PD1. A recuperação refaz o que
        faltava e não encerra PD1 de novo, porque a mudança só vale para o item que segue na situação de antes."""
        cena = Cena(self)
        cena.verificar()
        aberta, encerrada = N.T["situacoes"]["PD"][0], N.T["situacoes"]["PD"][1]
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        cena.acrescentar(registro("n1", "Pode encerrar a pendência."))
        n = ultima(cena) + 1
        mudanca = {"id": "PD1-" + CODIGO, "situacao": "%sM%d-%s" % (encerrada, n, CODIGO), "origem": ["M%d-%s" % (n, CODIGO)]}
        with mock.patch.object(N, "gravar_documento_7", side_effect=KeyboardInterrupt), \
                redator(relevante(n, mudancas=[mudanca])), self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        d6 = cena.doc / N.T["d6"]
        self.assertIn(mudanca["situacao"], d6.read_text(encoding="utf-8"))
        reabre = {"id": "PD1-" + CODIGO, "situacao": aberta, "origem": ["M%d-%s" % (n, CODIGO)]}
        with N.trava_da_pasta(cena.doc):
            N.aplicar_mudancas(cena.doc, {"mudancas": [reabre]}, {})
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 0)
        self.assertNotIn(mudanca["situacao"], d6.read_text(encoding="utf-8"))
        self.assertIn("M%d-%s" % (n, CODIGO), (cena.pasta() / N.T["d7"]).read_text(encoding="utf-8"))

    def test_B11_parada_entre_a_linha_final_e_a_marca_nao_duplica(self):
        """R47: a rodada para depois de gravar a linha final e antes de marcar o diário. A recuperação acha a conclusão
        no registro de rodadas e não grava outra."""
        cena = Cena(self)
        cena.verificar()
        original = N.marcar_diario

        def para_na_marca_da_linha(diario, **marcas):
            if marcas.get("registrado"):
                raise KeyboardInterrupt
            return original(diario, **marcas)
        with mock.patch.object(N, "marcar_diario", side_effect=para_na_marca_da_linha), redator(relevante(1)), \
                self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertEqual(len(conclusoes(cena)), 1)
        self.assertTrue(list((cena.dados / "diarios").iterdir()))
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual((chamada.call_count, len(conclusoes(cena))), (0, 1))
        self.assertEqual(list((cena.dados / "diarios").iterdir()), [])

    def test_A12_B07_documento_2_de_outro_codigo_e_bloco_que_nao_e_neutro(self):
        """R61: a retomada só estende a cobertura do handoff pelo bloco que é inteiro o texto fixo da rodada sem
        conteúdo novo, com as 2 pontas no código da conversa e sem passar da última mensagem. O documento 2 com outro
        código não tem mensagens desta conversa. A resposta com conteúdo relevante não pode usar o assunto fixo."""
        cena = Cena(self)
        cena.verificar()
        n = ultima(cena)
        with redator(relevante(n)):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        cena.acrescentar(registro("n1", "Nada de novo."))
        with redator(neutra()):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        em_dia, atrasada = N.T["retomar_em_dia"].split("{")[0], N.T["retomar_atrasada"].split("{")[0]

        def situacao():
            return N.situacao_da_documentacao(N.conversas_da_pasta(cena.doc)[0], {})
        self.assertTrue(situacao().startswith(em_dia))
        d3, d2 = cena.pasta() / N.T["d3"], cena.pasta() / N.T["d2"]
        texto = d3.read_text(encoding="utf-8")
        ponta = " a M%d-%s" % (n + 1, CODIGO)
        for troca in (" a M%d-deadbeef" % (n + 1), " a M99-" + CODIGO):
            d3.write_text(texto.replace(ponta, troca), encoding="utf-8")
            self.assertTrue(situacao().startswith(atrasada), troca)
        d3.write_text(texto.replace(N.T["sem_conteudo"], "Decidimos a cor azul do painel."), encoding="utf-8")
        self.assertTrue(situacao().startswith(atrasada), "bloco com o assunto fixo e outro corpo")
        d3.write_text(texto, encoding="utf-8")
        self.assertTrue(situacao().startswith(em_dia))
        d2.write_text(d2.read_text(encoding="utf-8").replace("-" + CODIGO, "-deadbeef").replace("· " + CODIGO, "· deadbeef"),
                      encoding="utf-8")
        self.assertTrue(situacao().startswith(atrasada), "documento 2 de outro código")
        m = {"M1-abcd1234"}
        falsa = relevante(1)
        falsa["conversa_simplificada"] = "%s%s.**\n\nDecidimos a cor azul. (M1-abcd1234)" % (N.T["assunto"], N.T["sem_conteudo_assunto"])
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(falsa, m, set(), m)

    def test_A07_C15_substituicao_por_si_mesmo_e_motivo_do_encerramento(self):
        """R40 e Anexo E: só a substituição não pode citar o próprio item. O motivo de um encerramento que cita a
        pendência vale e é gravado. 2 decisões novas de mesmo texto ficam com 1 identificador só, e a que dizia
        "substituída" pela outra nasce vigente."""
        cena = Cena(self)
        cena.verificar()
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        cena.acrescentar(registro("n1", "A pendência foi resolvida."))
        n = ultima(cena) + 1
        encerrada = "%sM%d-%s (PD1-%s resolvida)" % (N.T["situacoes"]["PD"][1], n, CODIGO, CODIGO)
        mudanca = {"id": "PD1-" + CODIGO, "situacao": encerrada, "origem": ["M%d-%s" % (n, CODIGO)]}
        with mock.patch.object(N, "chamar_redator", return_value=(relevante(n, mudancas=[mudanca]), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 1)
        self.assertIn(encerrada, (cena.doc / N.T["d6"]).read_text(encoding="utf-8"))
        vigente, substituida = N.T["situacoes"]["D"][0], N.T["situacoes"]["D"][1]
        cena.acrescentar(registro("n2", "Decidimos usar a cor azul."))
        n += 1
        origem = ["M%d-%s" % (n, CODIGO)]
        decisoes = [{"ref": "N1", "tipo": "D", "texto": "Usar a cor azul.", "origem": origem, "situacao": substituida + "N4",
                     "recomendacao": "", "depende_de": ""},
                    {"ref": "N4", "tipo": "D", "texto": "Usar a cor azul.", "origem": origem, "situacao": vigente,
                     "recomendacao": "", "depende_de": ""}]
        with redator(relevante(n, itens=decisoes)):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        d4 = (cena.doc / N.T["d4"]).read_text(encoding="utf-8")
        self.assertEqual(d4.count("### D"), 1)
        self.assertIn("- %s: %s" % (N.T["situacao"], vigente), d4)
        self.assertNotIn(substituida + "D1-" + CODIGO, d4)

    def test_A05_pasta_trocada_durante_a_espera_da_trava(self):
        """R03: a pasta da conversa é trocada por um link enquanto a cópia espera a trava da pasta de documentação. A
        cópia confere a pasta de novo com a trava presa e não grava o documento 2 fora do projeto."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem nova."))
        fora = cena.raiz / "fora"
        fora.mkdir()
        original, feito = N.trava_da_pasta, []

        def troca_durante_a_espera(pasta_doc):
            trava = original(pasta_doc)
            if not feito:
                feito.append(1)
                pasta = cena.pasta()
                pasta.rename(pasta.with_name(pasta.name + ".real"))
                pasta.symlink_to(fora, target_is_directory=True)
            return trava
        with mock.patch.object(N, "trava_da_pasta", side_effect=troca_durante_a_espera), redator():
            motivo = N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(motivo)
        self.assertEqual(list(fora.iterdir()), [])

    def test_B01_limpeza_usa_o_descritor_da_pasta(self):
        """C08: a pasta de entradas é trocada por um link depois de aberta. A limpeza remove pelo descritor da pasta
        que abriu, e o arquivo de mesmo nome na pasta para onde o link aponta fica. Só o nome que o gatilho dá,
        `<nanossegundos>-<processo>.json`, entra na limpeza."""
        cena = Cena(self)
        entradas = cena.dados / "entradas"
        entradas.mkdir(exist_ok=True)
        velho = time.time() - 2 * 60 * 60
        nome = "%d-%d.json" % (time.time_ns() - 3 * 60 * 60 * 10 ** 9, os.getpid())
        fora = cena.raiz / "fora"
        fora.mkdir()
        for arquivo in (entradas / nome, fora / nome, entradas / "123-4.json", entradas / "2026-10.json"):
            arquivo.write_text("{}", encoding="utf-8")
            os.utime(str(arquivo), (velho, velho))
        original, feito = os.listdir, []

        def troca_depois_de_listar(pasta):
            nomes = original(pasta)
            if not feito and not isinstance(pasta, (str, bytes, os.PathLike)):
                feito.append(1)
                entradas.rename(cena.dados / "entradas.real")
                entradas.symlink_to(fora, target_is_directory=True)
            return nomes
        with mock.patch.object(os, "listdir", side_effect=troca_depois_de_listar):
            N.apagar_entradas_antigas()
        self.assertEqual(feito, [1])
        self.assertTrue((fora / nome).exists(), "a limpeza seguiu o link")
        self.assertEqual(sorted(p.name for p in (cena.dados / "entradas.real").iterdir()), ["123-4.json", "2026-10.json"])

    def test_C06_trava_antiga_exclui_a_nova(self):
        """C14: um processo da versão anterior, com a trava pelo nome antigo, exclui a trava nova da mesma conversa e a
        da mesma pasta, e a trava nova prende também o nome antigo."""
        cena = Cena(self)
        travas = N.subpasta("travas")
        antigos = ["%s-%s" % (tipo, N.nome_seguro(CONVERSA)) for tipo in ("rodada", "verificacao", "parada")]
        antigos.append("pasta-" + hashlib.sha256(os.path.realpath(str(cena.doc)).encode("utf-8")).hexdigest())
        novas = [lambda t=tipo: N.trava_da_conversa(t, "claude-code", CONVERSA) for tipo in ("rodada", "verificacao", "parada")]
        novas.append(lambda: N.trava_da_pasta(cena.doc))
        for antigo, nova in zip(antigos, novas):
            with self.subTest(trava=antigo.split("-")[0]):
                with (travas / (antigo + ".lock")).open("a+") as arquivo:
                    fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX)
                    trava = nova()
                    self.assertFalse(trava.tentar())
                    fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)
                    self.assertTrue(trava.tentar())
                    with self.assertRaises(OSError):
                        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    trava.soltar()

    def test_C06_travas_de_superficies_diferentes_convivem(self):
        """C14: o nome antigo é preso em modo compartilhado. A mesma conversa em 2 superfícies, que tinham o mesmo nome
        antigo, não se exclui, e a mesma conversa na mesma superfície se exclui."""
        Cena(self)
        primeira = N.trava_da_conversa("rodada", "claude-code", CONVERSA)
        segunda = N.trava_da_conversa("rodada", "grok-build-terminal", CONVERSA)
        self.assertTrue(primeira.tentar())
        try:
            self.assertTrue(segunda.tentar(), "a trava de outra superfície ficou presa pelo nome antigo")
            self.assertFalse(N.trava_da_conversa("rodada", "claude-code", CONVERSA).tentar())
        finally:
            segunda.soltar()
            primeira.soltar()


class Ocultacao(unittest.TestCase):
    def setUp(self):
        N.usar_idioma(IDIOMA)

    def test_C05_C18_A54_escapes_do_json_na_saida_bruta(self):
        """R23: a saída bruta com a barra escapada (`\\/`) não esconde da ocultação a senha de um endereço, o caractere
        escrito em 2 escapes `\\uXXXX` fica inteiro, e o valor escapado dentro de um JSON aninhado é ocultado."""
        cena = Cena(self)
        estado = {"superficie": "claude-code", "conversa": CONVERSA, "codigo": CODIGO, "projeto": str(cena.projeto)}
        senha, chave = "S3nh4" + "Fict1c1a", "glpat" + "-" + "z" * 22
        endereco = json.dumps({"text": "redis://:" + senha + "@cache.example.com"}).replace("/", "\\/")
        astral = json.dumps({"mensagem": "a\U0001F600b"})
        aninhado = json.dumps({"erro": json.dumps({"detalhe": chave}).replace("-", "\\u002d")})
        self.assertIn("\\ud83d", astral)
        ctx = N.Contexto(estado, "pedido", cena.config)
        N.guardar_saida(ctx, 0, "\n".join((endereco, astral, aninhado)), endereco)
        salvo = ctx.saida_bruta.read_text(encoding="utf-8")
        self.assertNotIn(senha, salvo)
        self.assertNotIn("zzzzzzzz", salvo)
        self.assertIn("a\U0001F600b", salvo)
        self.assertNotIn(senha, N.detalhe_da_falha(N.cauda(endereco)))
        self.assertEqual(N.json_legivel("\\ud83d sozinha"), "\\ud83d sozinha")

    def test_A19_valor_colado_na_marca_e_aspas_curvas(self):
        """R23: o valor entre aspas colado na marca de negrito, o valor entre aspas curvas e o rótulo dentro de um texto
        JSON saem inteiros. O título em negrito que só termina no nome do campo fica (caso B2)."""
        campo, marca = "sen" + "ha:", "**"
        for texto in (marca + campo + marca + '"primeira SEGUNDA" resto', marca + campo + marca + " “primeira SEGUNDA” resto",
                      campo + " “primeira SEGUNDA” resto", json.dumps({"text": marca + campo + marca + ' "primeira SEGUNDA"'}),
                      marca + campo + marca + "primeira"):
            oculto = N.ocultar(texto)
            self.assertNotIn("SEGUNDA", oculto, texto)
            self.assertNotIn("primeira", oculto, texto)
        titulo = marca + "2-Trocar a " + campo + marca + " recomendo trocar hoje."
        self.assertEqual(N.ocultar(titulo), titulo)
        self.assertEqual(N.ocultar(marca + campo + marca + "\nlinha seguinte"), marca + campo + marca + "\nlinha seguinte")

    def test_A19_marca_antes_dos_dois_pontos_sublinhado_e_crases(self):
        """R23: o rótulo com a marca fechada antes dos dois-pontos, o rótulo com sublinhado duplo e o valor entre crases
        saem inteiros. O título em negrito com outras palavras antes do campo fica, e a crase que fecha o rótulo não
        abre um valor (caso B2)."""
        campo, marca = "sen" + "ha", "**"
        for texto in (marca + campo + marca + ': "primeira SEGUNDA" resto', marca + campo + marca + ' = "primeira SEGUNDA" resto',
                      marca + campo + marca + ":“primeira SEGUNDA” resto", "__" + campo + ':__ "primeira SEGUNDA" resto',
                      campo + ": `primeira SEGUNDA` resto", marca + campo + ":" + marca + " `primeira SEGUNDA` resto",
                      "`" + campo + '`: "primeira SEGUNDA" resto'):
            oculto = N.ocultar(texto)
            self.assertNotIn("SEGUNDA", oculto, texto)
            self.assertNotIn("primeira", oculto, texto)
            self.assertIn("resto", oculto, texto)
        titulo = marca + "Troca de " + campo + marca + ": feita ontem"
        self.assertEqual(N.ocultar(titulo), titulo)
        self.assertIn("`outro texto`", N.ocultar("`" + campo + ":` use o cofre e `outro texto`"))

    def test_A30_nome_da_saida_nao_volta_no_processo(self):
        """Glossário: a saída de uma rodada em andamento some da pasta. Outra rodada do mesmo processo, no mesmo
        segundo e com o mesmo código, não recebe o nome dela, e as 2 saídas não se misturam."""
        cena = Cena(self)
        estado = {"superficie": "claude-code", "conversa": CONVERSA, "codigo": CODIGO, "projeto": str(cena.projeto)}
        fixo = N.agora()
        with mock.patch.object(N, "agora", return_value=fixo):
            primeira = N.Contexto(estado, "pedido", cena.config)
            N.guardar_saida(primeira, 0, "primeira", "")
            primeira.saida_bruta.unlink()
            segunda = N.Contexto(estado, "pedido", cena.config)
            N.guardar_saida(segunda, 0, "segunda", "")
            N.guardar_saida(primeira, 0, "continuação da primeira", "")
        self.assertNotEqual(primeira.saida_bruta, segunda.saida_bruta)
        self.assertNotIn("primeira", segunda.saida_bruta.read_text(encoding="utf-8"))
        self.assertNotIn("segunda", primeira.saida_bruta.read_text(encoding="utf-8"))

    def test_B15_turno_sem_modelo_fica_nao_informado(self):
        """R32: no Codex, o modelo vale para o turno em que foi informado. O turno seguinte, sem modelo, fica com o
        modelo pedido, não informado, nas 2 ordens."""
        com = [{"type": "turn.started", "model": "modelo-a"}, {"type": "turn.completed", "usage": {"output_tokens": 2}}]
        sem = [{"type": "turn.started"}, {"type": "turn.completed", "usage": {"output_tokens": 3}}]
        esperado = {"modelo-a": 2, "pedido": N.T["nao_informado"]}
        self.assertEqual(CODEX.modelos_dos_eventos(com + sem, "pedido"), esperado)
        self.assertEqual(CODEX.modelos_dos_eventos(sem + com, "pedido"), esperado)


class Documentos(unittest.TestCase):
    def test_C14_resumo_da_ci_roda_a_etapa_inteira(self):
        """C17: a etapa de resumo da verificação do GitHub existe e, rodada inteira sobre 2 registros com reprovações
        conhecidas, imprime o método, com o ID do requisito, e a classe de cada uma, nas 2 formas do unittest, e não
        imprime os testes aprovados."""
        fluxo = (RAIZ / ".github" / "workflows" / "verificar.yml").read_text(encoding="utf-8")
        etapas = [l.strip() for l in fluxo.splitlines() if "aceite.log" in l and "executor.log" in l and "FAIL|ERROR" in l]
        self.assertEqual(len(etapas), 1, "a etapa que resume as reprovações dos 2 registros")
        pasta = Path(tempfile.mkdtemp(prefix="ci-"))
        self.addCleanup(shutil.rmtree, str(pasta), True)
        (pasta / "aceite.log").write_text("test_R01_ok (test_local.Prova) ... ok\n"
                                          "FAIL: test_R11_volume (test_local.Prova)\n"
                                          "FAIL: test_R11_volume (test_local.Prova)\n", encoding="utf-8")
        (pasta / "executor.log").write_text("ERROR: test_R12_trava (test_local.Prova.test_R12_trava)\nOK\n", encoding="utf-8")
        saida = subprocess.run(["/bin/sh", "-c", etapas[0]], cwd=str(pasta), capture_output=True, text=True).stdout
        linhas = [" ".join(l.split()) for l in saida.splitlines()]
        self.assertEqual(linhas, ["1 ERROR test_R12_trava test_local.Prova.test_R12_trava",
                                  "2 FAIL test_R11_volume test_local.Prova"])

    def test_A50_B20_C17_guias(self):
        """Os guias dizem que a rodada da conversa parada vem da verificação de outra conversa, do começo ao fim do
        item; que o código tem 8 ou 12 caracteres ou é o identificador inteiro; e que as saídas das últimas 2 horas
        ficam além das 200 mais recentes."""
        pacote = RAIZ / "hopper-documentation" / "skills" / "hopper-documentation"
        frases = {
            RAIZ / "README.md": ["the next turn of another conversation", "the whole identifier", "last 2 hours"],
            RAIZ / "docs" / "README.pt-br.md": ["o próximo turno de outra conversa", "o identificador inteiro", "últimas 2 horas"],
            pacote / "SKILL.md": ["the whole identifier"],
        }
        for caminho, lista in frases.items():
            texto = caminho.read_text(encoding="utf-8")
            for frase in lista:
                self.assertTrue(frase in texto, "%s sem a frase: %s" % (caminho.name, frase))
        for caminho in (RAIZ / "README.md", RAIZ / "docs" / "README.pt-br.md"):
            texto = caminho.read_text(encoding="utf-8")
            self.assertFalse("next turn of any conversation" in texto or "próximo turno de qualquer conversa" in texto,
                             caminho.name)

    def test_A51_spec_sem_aprovacao_pendente(self):
        """A spec não se apresenta mais como em aprovação, e o glossário define o código da conversa com os 3 tamanhos."""
        spec = (RAIZ / "dev" / "SPEC.md").read_text(encoding="utf-8")
        self.assertIn("- Situação: aprovada e em vigor.", spec)
        codigo = next(l for l in spec.splitlines() if l.startswith("| Código da conversa |"))
        for trecho in ("8", "12", "identificador inteiro"):
            self.assertIn(trecho, codigo)

    def test_B21_cada_item_tem_o_teste_dele(self):
        """Cada um dos 46 itens da revisão da 3.3.1 e cada uma das 18 pioras aponta para um teste que existe, e a lista
        está completa: um item a mais ou a menos reprova."""
        self.assertEqual(sorted(ITENS), sorted(TODOS))
        self.assertEqual(len(TODOS), 64)
        for item, (arquivo, teste) in sorted(ITENS.items()):
            texto = (RAIZ / arquivo).read_text(encoding="utf-8")
            self.assertTrue(re.search(r"^    def %s\(self" % re.escape(teste), texto, flags=re.M),
                            "%s: %s não está em %s" % (item, teste, arquivo))


if __name__ == "__main__":
    unittest.main()
