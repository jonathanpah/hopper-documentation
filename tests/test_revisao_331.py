"""Testes do executor das correções da versão 3.3.1, que vêm da revisão da 3.3.0 (achados A que seguiam abertos e
B01 a B21). Cada teste leva no nome o achado que cobre e repete a prova da revisão, para falhar se o defeito voltar.
`ACHADOS` liga cada achado ao teste dele, neste arquivo ou em outro, e `test_B21` confere que o teste existe. Só
biblioteca padrão, Python 3.9."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
import unicodedata
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from carregar import CLAUDE, IDIOMA, N, RAIZ
from test_revisao import CODIGO, CONVERSA, INFO, PROGRAMA, Cena, neutra, pedido, redator, registro

CODEX = N.carregar_adaptador("codex")
CHAVE = "claude-code-" + CONVERSA

# Achado da revisão da 3.3.0 -> arquivo e teste que falha se o defeito voltar.
ACHADOS = {
    "A01": ("tests/test_revisao_331.py", "test_A01_baixa_sob_a_trava_da_rodada"),
    "A05": ("tests/test_revisao_331.py", "test_A05_trava_pela_identidade_e_link_durante_a_resposta"),
    "A06": ("tests/test_revisao_331.py", "test_A06_B08_nome_de_modelo_sensivel"),
    "A07": ("tests/test_revisao_331.py", "test_A07_lacuna_e_substituicao_por_si_mesmo"),
    "A08": ("tests/test_revisao_331.py", "test_A08_retorno_de_carro_no_cabecalho_citado"),
    "A09": ("tests/test_revisao_331.py", "test_A09_B12_formas_do_comando"),
    "A12": ("tests/test_revisao_331.py", "test_A12_B07_handoff_de_outra_mensagem_ou_sem_identidade"),
    "A13": ("tests/test_revisao_331.py", "test_A13_troca_antes_dos_ultimos_bytes_e_impressao_antiga"),
    "A17": ("aceite/testes/test_gatilho.py", "test_R09_lista_na_fila_e_tipo_desconhecido_calculados_a_mao"),
    "A19": ("tests/test_revisao_331.py", "test_A19_A54_valor_entre_aspas_e_corte_do_detalhe"),
    "A22": ("tests/test_revisao_331.py", "test_A22_copia_para_na_posicao_medida"),
    "A26": ("aceite/testes/test_gatilho.py", "test_R09_referencia_le_banco_com_sinais_no_caminho"),
    "A30": ("tests/test_revisao_331.py", "test_A30_A57_saida_ativa_fica_e_reabre_privada"),
    "A33": ("aceite/testes/test_conferidor.py", "test_F9_inversao_antes_e_depois_da_cor"),
    "A35": ("aceite/testes/test_conferidor.py", "test_F4_origem_e_situacao_por_inteiro"),
    "A36": ("tests/test_revisao_331.py", "test_A36_copia_recusa_historico_de_outra_sessao"),
    "A43": ("aceite/testes/test_repositorio.py", "test_R55_formatos_do_texto_inteiro_em_casos_comuns"),
    "A45": ("tests/test_revisao_331.py", "test_A45_B14_resumo_da_ci_guarda_o_metodo"),
    "A46": ("aceite/testes/test_avaliacoes.py", "test_C27_so_a_chamada_da_ia_conta"),
    "A53": ("aceite/testes/test_avaliacoes.py", "test_C27_saida_fora_da_pasta_de_aceite"),
    "A54": ("tests/test_revisao_331.py", "test_A19_A54_valor_entre_aspas_e_corte_do_detalhe"),
    "A57": ("tests/test_revisao_331.py", "test_A30_A57_saida_ativa_fica_e_reabre_privada"),
    "B01": ("tests/test_revisao_331.py", "test_B01_limpeza_das_entradas_so_apaga_o_que_o_gatilho_criou"),
    "B02": ("tests/test_revisao_331.py", "test_B02_B18_diario_de_outra_origem_nao_entra"),
    "B03": ("tests/test_revisao_331.py", "test_B03_recuperacao_nao_repete_a_mudanca_ja_gravada"),
    "B04": ("tests/test_revisao_331.py", "test_B04_recusa_lida_depois_tira_o_pedido_da_fila"),
    "B05": ("tests/test_revisao_331.py", "test_B05_pedido_proprio_volta_quando_a_rodada_sincrona_falha"),
    "B06": ("tests/test_revisao_331.py", "test_B06_historico_reescrito_nao_repete_pedido_atendido"),
    "B07": ("tests/test_revisao_331.py", "test_A12_B07_handoff_de_outra_mensagem_ou_sem_identidade"),
    "B08": ("tests/test_revisao_331.py", "test_A06_B08_nome_de_modelo_sensivel"),
    "B09": ("tests/test_revisao_331.py", "test_B09_leitura_antiga_nao_recua_a_posicao"),
    "B10": ("tests/test_grok_build.py", "test_banco_que_some_e_volta_adiantado_nao_perde_volume"),
    "B11": ("tests/test_revisao_331.py", "test_B11_recuperacao_com_1_conclusao_e_os_modelos_das_partes"),
    "B12": ("aceite/testes/test_avaliacoes.py", "test_C09_formas_do_comando"),
    "B13": ("aceite/testes/test_conferidor.py", "test_F9_inversoes_do_roteiro_nos_2_idiomas"),
    "B14": ("tests/test_revisao_331.py", "test_A45_B14_resumo_da_ci_guarda_o_metodo"),
    "B15": ("tests/test_revisao_331.py", "test_B15_tokens_de_cada_turno_no_modelo_dele"),
    "B16": ("tests/test_revisao_331.py", "test_B16_falha_da_data_nao_tira_a_linha_do_gatilho"),
    "B17": ("tests/test_revisao_331.py", "test_B17_aviso_da_leitura_da_rodada_vai_ao_registro"),
    "B18": ("tests/test_revisao_331.py", "test_B02_B18_diario_de_outra_origem_nao_entra"),
    "B19": ("tests/test_revisao_331.py", "test_B19_primeira_linha_do_rollout_sem_objeto"),
    "B20": ("tests/test_revisao_331.py", "test_B20_guias_citam_os_3_tamanhos_do_codigo"),
    "B21": ("tests/test_revisao_331.py", "test_B21_cada_achado_tem_o_teste_dele"),
}


def relevante(*mensagens, itens=(), mudancas=()):
    """Resposta válida com conteúdo novo, com as mensagens dadas na origem do parágrafo."""
    origem = ", ".join("M%d-%s" % (n, CODIGO) for n in mensagens)
    return {"nada_relevante": False, "resumo": "Resumo da rodada",
            "conversa_simplificada": "%steste.**\n\nParágrafo da rodada. (%s)" % (N.T["assunto"], origem),
            "itens_novos": list(itens), "mudancas": list(mudancas),
            "handoff": {k: "Texto de %s." % k for k in N.ESQUEMA_HANDOFF}}


def ultima_mensagem_da_entrada(entrada):
    return max(int(n) for n in re.findall(r"^## M(\d+)-%s · " % CODIGO, entrada, flags=re.M))


def recusa(chamada):
    """Registro do usuário com a recusa da chamada, como o Claude Code o grava."""
    return {"type": "user", "uuid": "r-" + chamada, "sessionId": CONVERSA, "timestamp": "2026-03-14T15:22:00.000Z",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": chamada, "is_error": True,
                                                    "content": CLAUDE.RECUSA + "."}]}}


def conclusoes(cena):
    return [r for r in cena.rodadas() if r["etapa"] == "escrita" and r["resultado"] == N.T["res_concluida"]]


class Pedidos(unittest.TestCase):
    def test_A09_B12_formas_do_comando(self):
        """C09: o comando é lido como o shell lê. Valem as variáveis, o `env`, o Python com opções, o caminho com
        escape ou entre aspas, o texto de `-lc` e a lista de argumentos; a citação dentro de aspas não é pedido."""
        sim = {
            "env python3 /x/hopper_documentation.py pedido": "",
            "python3 /Meu\\ Drive/hopper_documentation.py pedido": "",
            'python3 "/Meu Drive/hopper_documentation.py" pedido': "",
            "A=1 B=2 python3.12 -B /x/hopper_documentation.py pedido": "",
            "cd /p && python3 %s pedido --conversa abc12345" % PROGRAMA: "abc12345",
            "python3 %s pedido --conversa=abc12345; echo fim" % PROGRAMA: "abc12345",
            "bash -lc 'python3 \"%s\" pedido'" % PROGRAMA: "",
            "x=$(python3 %s pedido)" % PROGRAMA: "",
            "echo antes\npython3 %s pedido" % PROGRAMA: "",
            "python3 %s \\\n  pedido --conversa abc12345" % PROGRAMA: "abc12345",
            "cat <<'EOF' > nota.txt\ntexto\nEOF\npython3 %s pedido" % PROGRAMA: "",
            "cat <<< 'texto' && python3 %s pedido" % PROGRAMA: "",
        }
        for comando, codigo in sim.items():
            self.assertEqual(N.codigo_do_pedido(comando), codigo, comando)
        self.assertEqual(N.codigo_do_pedido(["python3", PROGRAMA, "pedido"]), "")
        self.assertEqual(N.codigo_do_pedido(["bash", "-lc", "python3 %s pedido --conversa abc12345" % PROGRAMA]),
                         "abc12345")
        nao = ['echo "exemplo; python3 hopper_documentation.py pedido"',
               "echo 'a' ; echo \"python3 %s pedido\"" % PROGRAMA,
               "grep -n 'hopper_documentation.py pedido' SKILL.md",
               "python3 /x/outro_hopper_documentation.py pedido",
               "python3 %s pedidos" % PROGRAMA,
               "python3 -c \"print('hopper_documentation.py pedido')\"",
               'python3 "%s pedido' % PROGRAMA,
               "cat %s pedido" % PROGRAMA,
               "cat <<'EOF' > guia.md\npython3 %s pedido\nEOF" % PROGRAMA,
               "python3 - <<PY\nprint(1)\npython3 %s pedido\nPY\necho fim" % PROGRAMA]
        for comando in nao:
            self.assertIsNone(N.codigo_do_pedido(comando), comando)
        self.assertIsNone(N.codigo_do_pedido(["echo", "python3 %s pedido" % PROGRAMA]))

    def test_A09_B12_codigo_do_codex(self):
        """C09: no código do `exec` do Codex, só o valor de `cmd` ou `command` é comando; o resto do código não."""
        def pedidos(codigo):
            achados = []
            CODEX.pedidos_do_item({"type": "custom_tool_call", "name": "exec", "call_id": "c1", "input": codigo},
                                  achados, set())
            return [c for _, c in achados]
        chamada = "python3 %s pedido" % PROGRAMA
        self.assertEqual(pedidos('({cmd: "%s"})' % chamada), [""])
        self.assertEqual(pedidos("await tools.exec_command({command: `env %s --conversa abc12345`})" % chamada),
                         ["abc12345"])
        self.assertEqual(pedidos('({cmd: "echo \\"exemplo; %s\\""})' % chamada), [])
        self.assertEqual(pedidos("// %s\nconsole.log(1)" % chamada), [])

    def test_B04_recusa_lida_depois_tira_o_pedido_da_fila(self):
        """C09 e R17: o processo para depois de ler o pedido. A recusa do usuário chega antes da retomada, e a
        verificação seguinte tira o pedido da fila sem chamar o redator."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1"))
        with mock.patch.object(N, "decidir_e_rodar", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            cena.verificar()
        self.assertEqual(cena.estado()["pedidos_pendentes"], [["t-p1", ""]])
        cena.acrescentar(recusa("t-p1"))
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            linha = cena.verificar()
        self.assertEqual((chamada.call_count, linha["pedido"], cena.estado()["pedidos_pendentes"]), (0, False, []))

    def test_B05_pedido_proprio_volta_quando_a_rodada_sincrona_falha(self):
        """R60: o `pedido --conversa` da própria conversa falha na cópia. O pedido fica na fila, e a verificação do
        fim do turno faz a rodada. Quando a rodada síncrona termina bem, o fim do turno não a repete."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("u1", "Documente a conversa."),
                         pedido("p1", 'python3 "%s" pedido --conversa %s' % (PROGRAMA, CODIGO)))
        with mock.patch.object(N, "copiar", side_effect=N.Falha("cópia de teste")), redirect_stdout(io.StringIO()):
            resposta = N.documentar_conversa(CODIGO)
        N.usar_idioma(IDIOMA)
        self.assertIn("cópia de teste", resposta)
        self.assertEqual(cena.estado()["pedidos_pendentes"], [["t-p1", CODIGO]])
        with redator(relevante(1)):
            linha = cena.verificar()
        self.assertEqual((linha["pedido"], linha["rodada"]), (True, "pedido"))
        self.assertTrue((cena.pasta() / N.T["d7"]).is_file())
        self.assertEqual(cena.estado()["pedidos_pendentes"], [])
        # Controle: a rodada síncrona que termina bem atende o pedido, e o fim do turno não faz outra.
        cena.acrescentar(registro("u2", "Documente de novo."),
                         pedido("p2", 'python3 "%s" pedido --conversa %s' % (PROGRAMA, CODIGO)))
        with redator():
            N.documentar_conversa(CODIGO)
        N.usar_idioma(IDIOMA)
        self.assertEqual(cena.estado()["pedidos_pendentes"], [])
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            linha = cena.verificar()
        self.assertEqual((chamada.call_count, linha["pedido"]), (0, False))

    def test_B06_historico_reescrito_nao_repete_pedido_atendido(self):
        """C06 e C09: o histórico reescrito com outra formatação volta ao início, e a chamada já atendida, com o
        mesmo identificador, não vira pedido de novo. Um pedido novo continua valendo."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1", 'python3 "%s" pedido --conversa 00000000' % PROGRAMA))
        with mock.patch.object(N, "rodada_do_pedido", return_value=None) as rodada:
            cena.verificar()
            self.assertEqual(rodada.call_count, 1)
            linhas = [json.loads(l) for l in cena.historico.read_text(encoding="utf-8").splitlines() if l.strip()]
            cena.historico.write_text("".join(json.dumps(l, ensure_ascii=False, separators=(", ", ":  ")) + "\n"
                                              for l in linhas), encoding="utf-8")
            linha = cena.verificar()
            self.assertEqual((rodada.call_count, linha["pedido"]), (1, False))
            cena.acrescentar(pedido("p9", 'python3 "%s" pedido --conversa 00000000' % PROGRAMA))
            cena.verificar()
            self.assertEqual(rodada.call_count, 2)


class Volume(unittest.TestCase):
    def test_A01_baixa_sob_a_trava_da_rodada(self):
        """R11 e C06: a baixa do volume acontece com a trava da rodada ainda presa, para 2 rodadas não descontarem o
        mesmo saldo."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem nova."))
        original, livres = N.gravar_estado, []

        def confere(conversa, mudancas, superficie=None):
            if callable(mudancas) and mudancas.__name__ == "baixa":
                trava = N.Trava("rodada-" + CHAVE)
                livres.append(trava.tentar())
                trava.soltar()
            return original(conversa, mudancas, superficie)
        with mock.patch.object(N, "gravar_estado", side_effect=confere), redator():
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(livres, [False])
        self.assertEqual(cena.estado()["pendente"], 0)

    def test_A22_copia_para_na_posicao_medida(self):
        """C06: a mensagem que chega entre a medição e a cópia fica fora desta rodada. A verificação seguinte a conta
        1 vez, e a retomada não diz que a documentação está em dia."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem da rodada."))
        original = N.copiar

        def chega_antes_da_copia(ctx):
            cena.acrescentar(registro("n2", "Chegou entre a medição e a cópia."))
            return original(ctx)
        with mock.patch.object(N, "copiar", side_effect=chega_antes_da_copia), redator():
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        d2 = (cena.pasta() / N.T["d2"]).read_text(encoding="utf-8")
        self.assertIn("Mensagem da rodada.", d2)
        self.assertNotIn("Chegou entre", d2)
        self.assertEqual(cena.estado()["pendente"], 0)
        linha = cena.verificar()
        self.assertGreater(linha["tokens_estimados"], 0)
        self.assertEqual(linha["volume_pendente"], linha["tokens_estimados"])
        conversa = N.conversas_da_pasta(cena.doc)[0]
        situacao = N.situacao_da_documentacao(conversa, N.volumes_pendentes(str(cena.projeto)))
        self.assertTrue(situacao.startswith(N.T["retomar_atrasada"].split("{")[0]), situacao)
        self.assertEqual(cena.verificar()["tokens_estimados"], 0)

    def test_B09_leitura_antiga_nao_recua_a_posicao(self):
        """C06: outra leitura avança a posição enquanto esta ainda não gravou. A posição não recua, o volume não soma
        2 vezes, e a verificação seguinte não lê de novo."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Primeira mensagem nova."))
        original, feito = N.ler_parte_nova, []

        def outra_leitura_no_meio(ident, adaptador, estado):
            leitura = original(ident, adaptador, estado)
            if not feito:
                feito.append(1)
                cena.acrescentar(registro("n2", "Segunda mensagem nova."))
                outra = original(ident, adaptador, cena.estado())
                N.gravar_estado(CONVERSA, dict(outra["extra"], posicao=outra["posicao"], pendente=99), "claude-code")
            return leitura
        with mock.patch.object(N, "ler_parte_nova", side_effect=outra_leitura_no_meio):
            linha = cena.verificar()
        estado = cena.estado()
        self.assertEqual(estado["posicao"], cena.historico.stat().st_size)
        self.assertEqual((estado["pendente"], linha["tokens_estimados"]), (99, 0))
        self.assertEqual(cena.verificar()["tokens_estimados"], 0)

    def test_A13_troca_antes_dos_ultimos_bytes_e_impressao_antiga(self):
        """C06: a troca de mesmo tamanho antes dos últimos 64 bytes faz a leitura recomeçar. A impressão gravada pela
        3.3.0, só com os 64 bytes finais, segue valendo depois da atualização."""
        cena = Cena(self)
        caminho = cena.raiz / "h.jsonl"
        caminho.write_text("".join(json.dumps({"n": i, "texto": "linha %03d" % i}) + "\n" for i in range(12)),
                           encoding="utf-8")
        leitor = N.LeitorJsonl(str(caminho), 0)
        list(leitor.registros())
        posicao, impressao = leitor.posicao, leitor.impressao()
        self.assertGreater(posicao, 200)
        dados = caminho.read_bytes()
        antiga = hashlib.sha256(dados[posicao - 64:posicao]).hexdigest()[:16]
        self.assertEqual(N.LeitorJsonl(str(caminho), posicao, antiga).inicio, posicao)
        self.assertEqual(N.LeitorJsonl(str(caminho), posicao, impressao).inicio, posicao)
        caminho.write_bytes(dados[:20] + b"X" + dados[21:])
        self.assertEqual(N.LeitorJsonl(str(caminho), posicao, impressao).inicio, 0)

    def test_B17_aviso_da_leitura_da_rodada_vai_ao_registro(self):
        """C13: a leitura que a rodada faz antes da cópia acha 1 linha que não é JSON, e o aviso vai para a linha da
        rodada, porque a verificação seguinte já não lê essa linha."""
        cena = Cena(self)
        cena.verificar()
        with cena.historico.open("a", encoding="utf-8") as f:
            f.write("{quebrado}\n")
        cena.acrescentar(registro("n1", "Depois da linha ruim."))
        with redator():
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        aviso = N.T["motivo_linhas_invalidas"].format(n=1)
        self.assertTrue(any(aviso in o for r in cena.rodadas() for o in r["observacoes"]), cena.rodadas())

    def test_B15_tokens_de_cada_turno_no_modelo_dele(self):
        eventos = [{"type": "turn.started", "model": "modelo-a"},
                   {"type": "turn.completed", "usage": {"output_tokens": 2}},
                   {"type": "turn.started", "model": "modelo-b"},
                   {"type": "turn.completed", "usage": {"output_tokens": 3}}]
        self.assertEqual(CODEX.modelos_dos_eventos(eventos, "pedido"), {"modelo-a": 2, "modelo-b": 3})
        self.assertEqual(CODEX.modelos_dos_eventos(eventos[1:2], "pedido"), {"pedido": N.T["nao_informado"]})


class Recuperacao(unittest.TestCase):
    def diario(self, cena, **troca):
        """Diário de uma rodada relevante das mensagens da conversa, com a origem trocada pelos campos dados."""
        ctx = N.Contexto(cena.estado(), "pedido", cena.config)
        n = N.Documento2(cena.pasta() / N.T["d2"]).mensagens()[-1]["n"]
        valor = {"resposta": relevante(n), "mapa": {}, "modelos": {}, "modelos_da_rodada": {}, "executavel": "",
                 "tentativas": "", "superficie": "claude-code", "projeto": os.path.realpath(str(cena.doc)),
                 "idioma": IDIOMA, "concluido": False, "registrado": False}
        valor.update(troca)
        caminho = N.caminho_do_diario(ctx, 1, n)
        caminho.write_text(json.dumps(valor, ensure_ascii=False), encoding="utf-8")
        return ctx, caminho

    def test_B02_B18_diario_de_outra_origem_nao_entra(self):
        """C05 e R47: o diário de outra ferramenta, de outra pasta ou de outro idioma, e o diário da 3.3.0, que não
        guarda a origem, não são aplicados e saem. O diário desta conversa é aplicado."""
        cena = Cena(self)
        cena.verificar()
        d3 = cena.pasta() / N.T["d3"]
        outro_idioma = next(i for i in N.TEXTOS if i != IDIOMA)
        for troca in ({"superficie": "codex"}, {"projeto": str(cena.raiz / "outro")}, {"idioma": outro_idioma}):
            with self.subTest(troca=troca):
                ctx, caminho = self.diario(cena, **troca)
                self.assertEqual(N.reaplicar_diarios(ctx, cena.pasta()), [])
                self.assertFalse(caminho.exists() or d3.exists())
        ctx, caminho = self.diario(cena)
        antigo = caminho.with_name(caminho.name[len("claude-code-"):])
        antigo.write_text(json.dumps({"resposta": relevante(1), "mapa": {}}), encoding="utf-8")
        self.assertEqual(N.reaplicar_diarios(ctx, cena.pasta()), [caminho])
        self.assertTrue(d3.is_file())
        self.assertFalse(antigo.exists())
        # A pasta que já tem a subpasta de conversas em um idioma segue nele, mesmo sem o índice (R48).
        indice = cena.doc / N.T["d1"]
        if indice.exists():
            indice.unlink()
        self.assertEqual(N.idioma_da_pasta(cena.doc, {"idioma": outro_idioma}), IDIOMA)

    def test_B03_recuperacao_nao_repete_a_mudanca_ja_gravada(self):
        """R47: a rodada que encerra PD1 para antes do índice. Outra rodada reabre PD1. A recuperação refaz só o
        índice e não encerra PD1 de novo."""
        cena = Cena(self)
        cena.verificar()
        aberta, encerrada = N.T["situacoes"]["PD"][0], N.T["situacoes"]["PD"][1]
        item = {"ref": "N1", "tipo": "PD", "texto": "Escolher o formato.", "origem": ["M1-" + CODIGO],
                "situacao": aberta, "recomendacao": "", "depende_de": ""}
        with redator(relevante(1, itens=[item])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        d6 = cena.doc / N.T["d6"]
        self.assertIn("- %s: %s" % (N.T["situacao"], aberta), d6.read_text(encoding="utf-8"))
        cena.acrescentar(registro("n1", "Pode encerrar a pendência."))
        n = N.Documento2(cena.pasta() / N.T["d2"]).mensagens()[-1]["n"] + 1
        mudanca = {"id": "PD1-" + CODIGO, "situacao": "%sM%d-%s" % (encerrada, n, CODIGO),
                   "origem": ["M%d-%s" % (n, CODIGO)]}
        original, chamadas = N.gravar_documento_1, []

        def para_antes_do_indice(*args):
            chamadas.append(1)
            if len(chamadas) == 1:
                raise KeyboardInterrupt
            return original(*args)
        with mock.patch.object(N, "gravar_documento_1", side_effect=para_antes_do_indice), \
                redator(relevante(n, mudancas=[mudanca])), self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        texto = d6.read_text(encoding="utf-8")
        self.assertIn(mudanca["situacao"], texto)
        d6.write_text(texto.replace(mudanca["situacao"], aberta), encoding="utf-8")
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 0)
        self.assertNotIn(mudanca["situacao"], d6.read_text(encoding="utf-8"))
        self.assertTrue((cena.doc / N.T["d1"]).is_file())
        self.assertEqual(list((cena.dados / "diarios").iterdir()), [])

    def test_B11_recuperacao_com_1_conclusao_e_os_modelos_das_partes(self):
        """R32 e R47: a rodada em 2 partes, com os modelos m1 e m2, para antes do índice. A recuperação não grava outra
        conclusão, e o handoff segue com os 2 modelos."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(*[registro("q%d" % i, "Mensagem longa %d " % i + "x" * 300) for i in range(3)])
        modelos = iter(["m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8"])
        usados = []

        def por_parte(ctx, entrada):
            usados.append(next(modelos))
            return relevante(ultima_mensagem_da_entrada(entrada)), {"modelos": {usados[-1]: 1}, "executavel": "simulado",
                                                                    "tentativas": 1}
        original, chamadas = N.gravar_documento_1, []

        def para_antes_do_indice(*args):
            chamadas.append(1)
            if len(chamadas) == 1:
                raise KeyboardInterrupt
            return original(*args)
        with mock.patch.object(N, "LIMITE_DA_PARTE", 400), mock.patch.object(N, "chamar_redator", side_effect=por_parte), \
                mock.patch.object(N, "gravar_documento_1", side_effect=para_antes_do_indice), \
                self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertGreaterEqual(len(usados), 2)
        antes = len(conclusoes(cena))
        self.assertEqual(antes, 1)
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual((chamada.call_count, len(conclusoes(cena))), (0, antes))
        handoff = (cena.pasta() / N.T["d7"]).read_text(encoding="utf-8")
        for modelo in usados:
            self.assertIn(modelo, handoff)
        self.assertEqual(conclusoes(cena)[-1]["tentativas_de_ferramenta"], len(usados))
        # A rodada que para depois da última parte e antes da linha final ganha 1 conclusão só, com os modelos somados.
        cena.acrescentar(*[registro("z%d" % i, "Outra mensagem longa %d " % i + "y" * 300) for i in range(3)])
        usados.clear()
        registrar = N.registrar_rodada

        def para_na_linha_final(ctx, etapa, resultado, *args, **kw):
            if etapa == "escrita" and resultado == "res_concluida":
                raise KeyboardInterrupt
            return registrar(ctx, etapa, resultado, *args, **kw)
        with mock.patch.object(N, "LIMITE_DA_PARTE", 400), mock.patch.object(N, "chamar_redator", side_effect=por_parte), \
                mock.patch.object(N, "registrar_rodada", side_effect=para_na_linha_final), \
                self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertGreaterEqual(len(usados), 2)
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual((chamada.call_count, len(conclusoes(cena))), (0, antes + 1))
        self.assertEqual(sorted(conclusoes(cena)[-1]["modelos"]), sorted(usados))


class Seguranca(unittest.TestCase):
    def test_B01_limpeza_das_entradas_so_apaga_o_que_o_gatilho_criou(self):
        """C08: a limpeza apaga só os arquivos `<hora>-<processo>.json` com mais de 1 hora. Um arquivo de outro nome
        fica, e a pasta de entradas trocada por um link não é percorrida."""
        cena = Cena(self)
        entradas = cena.dados / "entradas"
        entradas.mkdir(exist_ok=True)
        antiga, alheio, nova = entradas / "111-222.json", entradas / "alheio.md", entradas / "333-444.json"
        velho = time.time() - 2 * 60 * 60
        for arquivo in (antiga, alheio, nova):
            arquivo.write_text("{}", encoding="utf-8")
        for arquivo in (antiga, alheio):
            os.utime(str(arquivo), (velho, velho))
        N.apagar_entradas_antigas()
        self.assertEqual(sorted(p.name for p in entradas.iterdir()), ["333-444.json", "alheio.md"])
        shutil.rmtree(str(entradas))
        fora = cena.raiz / "fora"
        fora.mkdir()
        alvo = fora / "555-666.json"
        alvo.write_text("{}", encoding="utf-8")
        os.utime(str(alvo), (velho, velho))
        entradas.symlink_to(fora, target_is_directory=True)
        N.apagar_entradas_antigas()
        self.assertTrue(alvo.exists())

    def test_A05_trava_pela_identidade_e_link_durante_a_resposta(self):
        """C14 e R03: 2 nomes da mesma pasta, por caixa ou por forma Unicode, levam à mesma trava. A pasta da conversa
        trocada por um link durante a resposta do redator não recebe os documentos 3 e 7 fora do projeto."""
        cena = Cena(self)
        acento = cena.raiz / unicodedata.normalize("NFC", "ação")
        acento.mkdir()
        nomes = [(cena.projeto, cena.projeto.with_name(cena.projeto.name.upper())),
                 (acento, acento.with_name(unicodedata.normalize("NFD", acento.name)))]
        for real, outro in nomes:
            if outro.exists() and os.path.samefile(str(real), str(outro)):
                self.assertEqual(N.trava_da_pasta(real / N.PASTA_DOC).caminho, N.trava_da_pasta(outro / N.PASTA_DOC).caminho)
        self.assertEqual(N.trava_da_pasta(cena.doc).caminho,
                         N.trava_da_pasta(cena.projeto / N.PASTA_DOC.upper()).caminho)
        self.assertNotEqual(N.trava_da_pasta(cena.doc).caminho, N.trava_da_pasta(acento / N.PASTA_DOC).caminho)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem nova."))
        fora = cena.raiz / "fora"
        fora.mkdir()

        def troca_a_pasta(ctx, entrada):
            pasta = cena.pasta()
            pasta.rename(pasta.with_name(pasta.name + ".real"))
            pasta.symlink_to(fora, target_is_directory=True)
            return relevante(ultima_mensagem_da_entrada(entrada)), INFO
        with mock.patch.object(N, "chamar_redator", side_effect=troca_a_pasta):
            motivo = N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(motivo)
        self.assertEqual(list(fora.iterdir()), [])

    def test_A06_B08_nome_de_modelo_sensivel(self):
        """N05 e R32: o nome de modelo que a ferramenta informa só vale com a forma de nome de modelo e sem nada que a
        ocultação troque. O que não vale soma em "não informado" e não chega ao handoff nem ao registro."""
        segredo = "sk-" + "Ab1" * 12
        seguros = N.modelos_seguros({segredo: 5, "gpt-6-luna": 2, "nome com espaço": 1, "x" * 101: 1})
        self.assertEqual(seguros, {N.T["nao_informado"]: 7, "gpt-6-luna": 2})
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(registro("n1", "Mensagem nova."))

        class Processo:
            returncode = 0

            def communicate(self, entrada=None, timeout=None):
                return b"{}", b""

        def interpretar(codigo, saida, erro, arquivos, modelo):
            return relevante(N.Documento2(cena.pasta() / N.T["d2"]).mensagens()[-1]["n"]), {segredo: 3}, ""
        adaptador = N.carregar_adaptador("claude-code")
        with mock.patch.object(N, "executavel", return_value="/bin/echo"), \
                mock.patch.object(adaptador, "interpretar_saida", side_effect=interpretar), \
                mock.patch("subprocess.Popen", return_value=Processo()):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertIn(N.T["nao_informado"], (cena.pasta() / N.T["d7"]).read_text(encoding="utf-8"))
        self.assertNotIn(segredo, (cena.pasta() / N.T["d7"]).read_text(encoding="utf-8"))
        self.assertNotIn(segredo, (cena.dados / "rodadas.jsonl").read_text(encoding="utf-8"))

    def test_A19_A54_valor_entre_aspas_e_corte_do_detalhe(self):
        """R23: o valor entre aspas depois do rótulo em negrito sai inteiro. A saída de erro é ocultada inteira antes
        do corte, e uma chave privada cortada pelo limite não deixa o corpo no detalhe."""
        campo, marca = "sen" + "ha:", "**"
        texto = N.ocultar('%s%s%s "duas palavras" e o resto' % (marca, campo, marca))
        self.assertNotIn("duas", texto)
        self.assertNotIn("palavras", texto)
        self.assertIn("e o resto", texto)
        traco, nome = "-" * 5, "PRIVATE " + "KEY"
        chave = "%sBEGIN %s%s\n%s\n%s\n%sEND %s%s" % (traco, nome, traco, "QUJD" * 40, "REVG" * 40, traco, nome, traco)
        erro = "x " * 12000 + chave + " fim do erro"
        for tamanho in (100, 250, 400):
            detalhe = N.detalhe_da_falha(N.cauda(erro, tamanho))
            self.assertNotIn("QUJD", detalhe)
            self.assertNotIn("REVG", detalhe)
        escapado = json.dumps({"erro": {"detalhe": "glpat-" + "z" * 22}}, indent=2).replace("-", "\\u002d")
        self.assertNotIn("zzzzzzzz", N.cauda(escapado))

    def test_A30_A57_saida_ativa_fica_e_reabre_privada(self):
        """Glossário e R23: a rotação das saídas brutas não apaga a saída de uma rodada em andamento, e o arquivo que
        some no meio da rodada é recriado com modo 0600."""
        cena = Cena(self)
        estado = {"superficie": "claude-code", "conversa": CONVERSA, "codigo": CODIGO, "projeto": str(cena.projeto)}
        ativa = N.Contexto(estado, "pedido", cena.config)
        N.guardar_saida(ativa, 0, "primeira", "")
        pasta = ativa.saida_bruta.parent
        velho = time.time() - 3 * 60 * 60
        for i in range(N.SAIDAS_GUARDADAS + 5):
            arquivo = pasta / ("antiga-%03d.log" % i)
            arquivo.write_text("x", encoding="utf-8")
            os.utime(str(arquivo), (velho + i, velho + i))
        outra = N.Contexto(estado, "pedido", cena.config)
        N.guardar_saida(outra, 0, "outra rodada", "")
        self.assertTrue(ativa.saida_bruta.exists())
        self.assertNotEqual(ativa.saida_bruta, outra.saida_bruta)
        self.assertLessEqual(len(list(pasta.glob("*.log"))), N.SAIDAS_GUARDADAS + 1)
        ativa.saida_bruta.unlink()
        mascara = os.umask(0o022)
        try:
            N.guardar_saida(ativa, 0, "segunda", "")
        finally:
            os.umask(mascara)
        self.assertEqual(oct(ativa.saida_bruta.stat().st_mode & 0o777), "0o600")

    def test_B16_falha_da_data_nao_tira_a_linha_do_gatilho(self):
        """R57: a data do último gatilho e a linha do registro são gravações separadas. A falha da data vai para o
        motivo da linha."""
        cena = Cena(self)
        texto = json.dumps({"session_id": CONVERSA, "transcript_path": str(cena.historico), "cwd": str(cena.projeto),
                            "hook_event_name": "Stop"})
        with mock.patch.object(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(texto.encode()))), \
                mock.patch.object(subprocess, "Popen"), redirect_stdout(io.StringIO()), \
                mock.patch.object(N, "marcar_gatilho", side_effect=OSError("data de teste")), \
                mock.patch.dict(os.environ, {"HOPPER_DOCUMENTATION_RUN": ""}):
            self.assertEqual(N.comando_gatilho(None), 0)
        linha = N.linhas_do_registro("verificacoes.jsonl")[-1]
        self.assertEqual((linha["tipo"], linha["conversa"]), ("gatilho", CONVERSA))
        self.assertIn("data de teste", linha["motivo"])


class Documentos(unittest.TestCase):
    def setUp(self):
        N.usar_idioma(IDIOMA)

    def test_A07_lacuna_e_substituicao_por_si_mesmo(self):
        """R40: citar D2 quando só existem D1 e D3 pede outra resposta. Um item não é substituído por ele mesmo, nem
        o novo nem o que já existe."""
        m = {"M1-abcd1234"}
        existentes = {"D1-abcd1234", "D3-abcd1234"}
        substituida = N.T["situacoes"]["D"][1]
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(dict(neutra(), resumo="Ver D2-abcd1234"), m, existentes, m)
        N.validar_resposta(dict(neutra(), resumo="Ver D3-abcd1234"), m, existentes, m)
        item = {"ref": "N1", "tipo": "D", "texto": "x", "origem": ["M1-abcd1234"], "situacao": substituida + "N1",
                "recomendacao": "", "depende_de": ""}
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(dict(neutra(), itens_novos=[item]), m, existentes, m)
        mudanca = {"id": "D1-abcd1234", "situacao": substituida + "D1-abcd1234", "origem": ["M1-abcd1234"]}
        with self.assertRaises(N.RespostaCorrigivel):
            N.validar_resposta(dict(neutra(), mudancas=[mudanca]), m, existentes, m)
        mudanca["situacao"] = substituida + "D3-abcd1234"
        N.validar_resposta(dict(neutra(), mudancas=[mudanca]), m, existentes, m)

    def test_A08_retorno_de_carro_no_cabecalho_citado(self):
        """R20: a mensagem que cita um cabeçalho com retornos de carro isolados não muda a última mensagem que a
        retomada lê."""
        cena = Cena(self)
        falso = "Exemplo\r## M2-%s · 2099-01-01 00:00 +00:00 · Usuário\r<!-- registros: falso falso -->\r\rCitação" % CODIGO
        cena.historico.write_text("\n".join(json.dumps(r) for r in (
            registro("a", falso, "2026-01-01T01:10:00Z"), registro("b", "Real", "2026-01-01T01:11:00Z"))) + "\n",
            encoding="utf-8")
        cena.verificar()
        d2 = cena.pasta() / N.T["d2"]
        self.assertEqual([(m["n"], m["ultimo"]) for m in N.Documento2(d2).mensagens()], [(1, "a"), (2, "b")])
        n, hora = N.ultima_mensagem_do_documento_2(N.ler_documento_2(d2))
        self.assertEqual(n, 2)
        self.assertNotIn("2099", hora)
        self.assertNotIn("2099", N.conversas_da_pasta(cena.doc)[0]["hora"])

    def test_A12_B07_handoff_de_outra_mensagem_ou_sem_identidade(self):
        """R61: o handoff que cita uma mensagem que não existe, que não traz a conversa ou que ficou atrás de um bloco
        com conteúdo relevante conta como atrasado."""
        cena = Cena(self)
        cena.verificar()
        n = N.Documento2(cena.pasta() / N.T["d2"]).mensagens()[-1]["n"]
        with redator(relevante(n)):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        d7 = cena.pasta() / N.T["d7"]
        antigo = d7.read_text(encoding="utf-8")
        em_dia, atrasada = N.T["retomar_em_dia"].split("{")[0], N.T["retomar_atrasada"].split("{")[0]

        def situacao(troca=None):
            conversa = N.conversas_da_pasta(cena.doc)[0]
            if troca:
                conversa["d7"] = conversa["d7"].replace(*troca)
            return N.situacao_da_documentacao(conversa, {})
        self.assertTrue(situacao().startswith(em_dia))
        self.assertTrue(situacao(("M%d-%s" % (n, CODIGO), "M99-" + CODIGO)).startswith(atrasada))
        self.assertTrue(situacao(("- %s: %s" % (N.T["conversa"], CONVERSA), "- Outro: x")).startswith(atrasada))
        cena.acrescentar(registro("n1", "Decidimos a cor do painel."))
        with redator(relevante(n + 1)):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(situacao().startswith(em_dia))
        d7.write_text(antigo, encoding="utf-8")
        self.assertTrue(situacao().startswith(atrasada), "o bloco relevante depois do handoff pede o handoff novo")

    def test_A36_copia_recusa_historico_de_outra_sessao(self):
        """C05: o arquivo do histórico trocado pelo de outra sessão não é copiado pela rodada do pedido."""
        cena = Cena(self)
        cena.verificar()
        cena.historico.write_text(json.dumps(registro("o1", "Mensagem de outra sessão.", sessao="outra-sessao")) + "\n",
                                  encoding="utf-8")
        with redator():
            motivo = N.fazer_rodada(cena.estado(), "pedido", cena.config)
        self.assertTrue(motivo)
        self.assertNotIn("outra sessão", (cena.pasta() / N.T["d2"]).read_text(encoding="utf-8"))

    def test_B19_primeira_linha_do_rollout_sem_objeto(self):
        cena = Cena(self)
        rollout = cena.raiz / "rollout.jsonl"
        for linha in ("[]", "null", '"texto"', "7", "{quebrado"):
            rollout.write_text(linha + "\n", encoding="utf-8")
            self.assertEqual(N.conversa_do_rollout(str(rollout)), "", linha)

    def test_A45_B14_resumo_da_ci_guarda_o_metodo(self):
        """C17: a linha de resumo da verificação do GitHub guarda o método, com o ID do requisito, e a classe, nas 2
        formas em que o unittest escreve a reprovação (Python 3.9 e 3.11 em diante)."""
        fluxo = (RAIZ / ".github" / "workflows" / "verificar.yml").read_text(encoding="utf-8")
        expressao = re.search(r"sed -E '(s/[^']+)'", fluxo).group(1)
        entrada = ("FAIL: test_R11_volume (test_local.Prova)\n"
                   "ERROR: test_R12_trava (test_local.Prova.test_R12_trava)\n")
        saida = subprocess.run(["sed", "-E", expressao], input=entrada, capture_output=True, text=True).stdout
        linhas = saida.splitlines()
        self.assertEqual(len(linhas), 2)
        for linha, metodo in zip(linhas, ("test_R11_volume", "test_R12_trava")):
            self.assertIn(metodo, linha)
            self.assertIn("test_local.Prova", linha)

    def test_B20_guias_citam_os_3_tamanhos_do_codigo(self):
        """C05: os guias dizem que o código tem 8 ou 12 caracteres ou é o identificador inteiro, e mandam copiar o
        código como o índice o mostra."""
        pacote = RAIZ / "hopper-documentation" / "skills" / "hopper-documentation"
        for caminho, frase in ((pacote / "SKILL.md", "the whole identifier"), (RAIZ / "README.md", "the whole identifier"),
                               (RAIZ / "README.pt-br.md", "o identificador inteiro")):
            self.assertTrue(frase in caminho.read_text(encoding="utf-8"), "%s sem a frase: %s" % (caminho.name, frase))

    def test_B21_cada_achado_tem_o_teste_dele(self):
        """Cada achado da revisão da 3.3.0 tratado na 3.3.1 aponta para um teste que existe."""
        for achado, (arquivo, teste) in sorted(ACHADOS.items()):
            texto = (RAIZ / arquivo).read_text(encoding="utf-8")
            self.assertIn("    def %s(self" % teste, texto, "%s: %s não está em %s" % (achado, teste, arquivo))


if __name__ == "__main__":
    unittest.main()
