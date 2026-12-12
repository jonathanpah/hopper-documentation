"""Testes do executor das correções da versão 3.3.3, que vêm da revisão da 3.3.2: os defeitos novos D01 a D14 e as
variantes dos itens abertos que acontecem no uso normal. `ITENS` liga cada defeito e cada variante corrigida ao teste
dele, e `test_mapa` confere a lista: o teste existe e cita o item no nome ou na descrição. Só biblioteca padrão,
Python 3.9."""
import ast
import hashlib
import json
import types
import unittest
from unittest import mock

from carregar import IDIOMA, N, RAIZ
from test_revisao import CODIGO, CONVERSA, INFO, PROGRAMA, Cena, neutra, pedido, redator, registro
from test_revisao_331 import conclusoes, relevante
from test_revisao_332 import pendencia, ultima

CODEX = N.carregar_adaptador("codex")
CLAUDE = N.carregar_adaptador("claude-code")
AQUI, T332, GROK, CONFERIDOR, AVALIACOES = (
    "tests/test_revisao_333.py", "tests/test_revisao_332.py", "tests/test_grok_build.py",
    "aceite/testes/test_conferidor.py", "aceite/testes/test_avaliacoes.py")
ITENS = {
    "D01": (AQUI, "test_D01_diario_da_3_3_0_de_outro_intervalo_fica"),
    "D02": (AQUI, "test_D02_citacao_depois_de_redirecionar_tudo_nao_e_pedido"),
    "D03": (AQUI, "test_D03_limite_das_versoes_misturadas_esta_registrado"),
    "D04": (AQUI, "test_D04_2_mudancas_do_mesmo_item_valem_na_1a_gravacao"),
    "D05": (AQUI, "test_D05_conclusao_de_outro_projeto_nao_conta"),
    "D06": (AQUI, "test_D06_D07_opcoes_agrupadas_e_expressao_regular"),
    "D07": (AQUI, "test_D06_D07_opcoes_agrupadas_e_expressao_regular"),
    "D08": (T332, "test_A22_copia_do_codex_para_no_item_medido"),
    "D09": (AVALIACOES, "test_C27_so_a_chamada_da_ia_conta"),
    "D10": (CONFERIDOR, "test_F9_inversoes_do_roteiro_nos_2_idiomas"),
    "D11": (AQUI, "test_D11_D14_identificador_com_a_forma_da_impressao"),
    "D12": (AQUI, "test_D12_A54_escapes_que_mudam_o_valor_ficam"),
    "D13": (AVALIACOES, "test_C27_saida_fora_da_pasta_de_aceite"),
    "D14": (AQUI, "test_D11_D14_identificador_com_a_forma_da_impressao"),
    "A07": (AQUI, "test_A07_origem_que_vira_o_proprio_item_sai"),
    "A19": (AQUI, "test_A19_crase_depois_do_rotulo_fechado_abre_o_valor"),
    "A22": (T332, "test_A22_copia_do_codex_para_no_item_medido"),
    "A36": (AQUI, "test_A36_copia_sem_redator_para_na_posicao_conferida"),
    "A46": (AVALIACOES, "test_C27_so_a_chamada_da_ia_conta"),
    "A53": (AVALIACOES, "test_C27_saida_fora_da_pasta_de_aceite"),
    "A54": (AQUI, "test_D12_A54_escapes_que_mudam_o_valor_ficam"),
    "B03": (AQUI, "test_B03_item_mexido_depois_nao_muda_na_recuperacao"),
    "B04": (AQUI, "test_B04_pedido_que_saiu_da_fila_nao_e_despachado"),
    "B12": (AQUI, "test_B12_argumentos_do_pedido_como_o_programa_os_le"),
    "C03": (AQUI, "test_C03_pedido_sem_identificador_que_chega_depois_fica"),
    "C10": (GROK, "test_banco_travado_depois_de_contar_e_ausente_conta_so_o_que_faltava"),
}


def impressao(bruto):
    """A impressão esperada de um identificador de chamada, calculada aqui, sem a função do programa."""
    return "h:" + hashlib.sha256(bruto.encode("utf-8")).hexdigest()[:16]


class Pedidos(unittest.TestCase):
    def test_D02_citacao_depois_de_redirecionar_tudo_nao_e_pedido(self):
        """D02 e C09: `&>arquivo` redireciona as 2 saídas e não separa comandos. O `echo` que cita o pedido depois
        dele não dispara a rodada desta conversa nem a da conversa citada, e o pedido de verdade com `&>` vale."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1", comando='echo &>arq python3 "%s" pedido --conversa deadbeef' % PROGRAMA))
        with mock.patch.object(N, "fazer_rodada") as rodada, mock.patch.object(N, "rodada_do_pedido") as outra:
            linha = cena.verificar()
        self.assertEqual((rodada.call_count, outra.call_count, cena.estado()["pedidos_pendentes"]), (0, 0, []))
        self.assertFalse(linha.get("pedido"))
        self.assertEqual(N.codigo_do_pedido('python3 "%s" pedido &>arq --conversa deadbeef' % PROGRAMA), "deadbeef")
        self.assertIsNone(N.codigo_do_pedido('echo >$(printf arq) python3 "%s" pedido' % PROGRAMA))

    def test_D06_D07_opcoes_agrupadas_e_expressao_regular(self):
        """D06: em `bash -eo pipefail -c`, o `o` leva o argumento seguinte, e o texto de `-c` é o comando. D07: no
        código do Codex, a aspa dentro de uma expressão regular não abre uma cadeia, e a barra de uma divisão não abre
        uma expressão regular."""
        chamada = 'python3 "%s" pedido' % PROGRAMA
        self.assertEqual(N.codigo_do_pedido("bash -eo pipefail -c '%s'" % chamada), "")
        self.assertEqual(N.codigo_do_pedido(["bash", "-eo", "pipefail", "-c", chamada]), "")
        self.assertIsNone(N.codigo_do_pedido("bash -eo pipefail '%s'" % chamada))
        self.assertEqual(N.codigo_do_pedido('python3 -W ignore "%s" pedido' % PROGRAMA), "")
        for codigo, esperado in (('const re = /"/; await tools.exec_command({cmd:"%s"});', chamada),
                                 ('const re = /[/"]+/g; f({command: "%s"})', chamada),
                                 ('const metade = total / 2; f({cmd: "%s"})', chamada),
                                 ('f(x.replace(/"/g, ""), {cmd: "%s"})', chamada),
                                 ('const exemplo = /cmd: "%s"/;', "")):
            self.assertEqual(CODEX.texto_do_codigo(codigo % chamada.replace('"', '\\"')), esperado, codigo)

    def test_B12_argumentos_do_pedido_como_o_programa_os_le(self):
        """B12 e C09: os argumentos do `pedido` valem como o programa os lê. Vale o último `--conversa`, também
        abreviado, e o argumento que o programa não conhece o faz sair com erro, sem pedido. As aspas `$'...'` têm
        os escapes do bash, e o nome do programa pode vir partido por aspas."""
        base = 'python3 "%s" pedido' % PROGRAMA
        for resto, esperado in ((" --conversa deadbeef --conversa abcd1111", "abcd1111"), (" --conv abc12345", "abc12345"),
                                (" --conversa=abc12345", "abc12345"), (" extra", None), (" --conversa", None),
                                (" -h", None), (" --conversa abc12345 --forca", None),
                                (" --conversa $'dead\\142eef'", "deadbeef")):
            self.assertEqual(N.codigo_do_pedido(base + resto), esperado, resto)
        self.assertEqual(N.codigo_do_pedido("python3 '%s' $'pe\\x64ido'" % PROGRAMA), "")
        partido = PROGRAMA.replace("hopper_documentation.py", 'hopper_"documentation".py')
        self.assertEqual(N.codigo_do_pedido("python3 %s pedido" % partido.replace(" ", "\\ ")), "")

    def test_D11_D14_identificador_com_a_forma_da_impressao(self):
        """D11: o identificador que vem do histórico sempre vira impressão, mesmo com a forma de uma. A chamada cujo
        identificador é igual à impressão de outra, já atendida, é outro pedido e ganha a rodada dela. D14: a
        impressão esperada é calculada no teste."""
        cena = Cena(self)
        cena.verificar()
        cena.acrescentar(pedido("p1"))
        with redator():
            cena.verificar()
        self.assertEqual(cena.estado()["pedidos_feitos"], [impressao("t-p1")])
        cena.acrescentar(registro("n1", "Mais uma mensagem."))
        segunda = pedido("p2")
        segunda["message"]["content"][0]["id"] = impressao("t-p1")
        cena.acrescentar(segunda)
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            cena.verificar()
        self.assertEqual(chamada.call_count, 1)
        self.assertEqual(cena.estado()["pedidos_feitos"], [impressao("t-p1"), impressao(impressao("t-p1"))])
        # Do estado gravado pela 3.3.1 vem o identificador sem impressão, e do estado atual, a impressão.
        self.assertEqual(N.chamadas_feitas({"pedidos_feitos": ["t-p1", impressao("t-p2")]}),
                         [impressao("t-p1"), impressao("t-p2")])

    def test_C03_pedido_sem_identificador_que_chega_depois_fica(self):
        """C03: no editor do Grok Build e no Antigravity o pedido não tem identificador. O pedido igual que chega
        durante a rodada entra na fila de novo, e a baixa da rodada tira só o que ela mediu."""
        fila = N.juntar_pedidos({"pedidos_pendentes": [[None, ""]]}, {"pedidos": [""]})
        self.assertEqual(fila, [[None, ""], [None, ""]])
        depois = N.baixar_pedidos({"pedidos_pendentes": fila}, [[None, ""]], [[None, ""]])
        self.assertEqual(depois["pedidos_pendentes"], [[None, ""]])
        # Com identificador, a mesma chamada lida 2 vezes entra 1 vez só.
        com_id = N.juntar_pedidos({"pedidos_pendentes": [[impressao("a"), ""]]}, {"chamadas": [[impressao("a"), ""]]})
        self.assertEqual(com_id, [[impressao("a"), ""]])

    def test_B04_pedido_que_saiu_da_fila_nao_e_despachado(self):
        """B04 e C09: outra rodada leu a recusa do pedido de outra conversa depois da leitura desta verificação. O
        pedido com identificador que já saiu da fila não é despachado; o que segue na fila é."""
        cena = Cena(self)
        cena.verificar()
        par = [impressao("t-x"), "deadbeef"]
        linha = N.nova_linha_de_verificacao()
        linha["limite"] = 10 ** 9
        with mock.patch.object(N, "rodada_do_pedido", return_value="") as outra:
            N.decidir_e_rodar(cena.estado(), [par], cena.config, linha)
            self.assertEqual(outra.call_count, 0)
            N.gravar_estado(CONVERSA, {"pedidos_pendentes": [par]}, "claude-code")
            N.decidir_e_rodar(cena.estado(), [par], cena.config, linha)
            self.assertEqual(outra.call_count, 1)

    def test_A36_copia_sem_redator_para_na_posicao_conferida(self):
        """A36 e C05: a cópia sem redator confere a parte nova e para na posição conferida. A mensagem que chega entre a
        conferência e a cópia fica para a verificação seguinte."""
        cena = Cena(self)
        original, chegou = N.copiar, []

        def copia(ctx):
            if not chegou:
                chegou.append(1)
                cena.acrescentar(registro("d9", "MENSAGEM QUE CHEGOU DEPOIS"))
            return original(ctx)
        with mock.patch.object(N, "copiar", side_effect=copia):
            cena.verificar()
        documento = cena.pasta() / N.T["d2"]
        self.assertNotIn("MENSAGEM QUE CHEGOU DEPOIS", documento.read_text(encoding="utf-8"))
        with redator():
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertIn("MENSAGEM QUE CHEGOU DEPOIS", documento.read_text(encoding="utf-8"))


class Recuperacao(unittest.TestCase):
    def test_D01_diario_da_3_3_0_de_outro_intervalo_fica(self):
        """D01 e R47: o diário da 3.3.0 não guarda a origem. Ele só se aplica quando o documento 2 desta pasta tem as 2
        mensagens do intervalo dele. O diário de um intervalo que esta conversa não tem, que pode ser de outro projeto
        com o mesmo identificador, fica onde está e não chega aos documentos."""
        cena = Cena(self)
        cena.verificar()
        n = ultima(cena)
        resposta = relevante(n, itens=[pendencia()])
        antigo = N.subpasta("diarios") / ("%s-M1-M%d.json" % (N.nome_seguro(CONVERSA), n + 5))
        antigo.write_text(json.dumps({"resposta": resposta, "mapa": {"N1": "PD1-" + CODIGO}, "modelos": {},
                                      "executavel": "simulado", "tentativas": ""}), encoding="utf-8")
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)) as chamada:
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        self.assertEqual(chamada.call_count, 1)
        self.assertTrue(antigo.exists())
        self.assertNotIn("### PD1-" + CODIGO, N.ler_se_der(cena.doc / N.T["d6"]))

    def test_D04_2_mudancas_do_mesmo_item_valem_na_1a_gravacao(self):
        """D04 e R36: a resposta traz 2 mudanças para o mesmo item. Na 1ª gravação valem as 2, na ordem: as 2 origens
        ficam, e o encerramento seguido da reabertura deixa o item aberto."""
        cena = Cena(self)
        cena.verificar()
        aberta, encerrada = N.T["situacoes"]["PD"][0], N.T["situacoes"]["PD"][1]
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        cena.acrescentar(registro("n1", "Pode encerrar."), registro("n2", "Melhor reabrir."))
        a = ultima(cena) + 1
        alvo, m1, m2 = "PD1-" + CODIGO, "M%d-%s" % (a, CODIGO), "M%d-%s" % (a + 1, CODIGO)
        mudancas = [{"id": alvo, "situacao": encerrada + m1, "origem": [m1]}, {"id": alvo, "situacao": aberta, "origem": [m2]}]
        with redator(relevante(a, a + 1, mudancas=mudancas)):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        bloco = dict(N.blocos_de_itens((cena.doc / N.T["d6"]).read_text(encoding="utf-8")))[alvo]
        self.assertEqual(N.situacao_do_bloco(bloco), aberta)
        self.assertIn(m1, bloco)
        self.assertIn(m2, bloco)

    def test_B03_item_mexido_depois_nao_muda_na_recuperacao(self):
        """B03 e R47: a rodada encerra PD1 e para antes da marca do diário. Outra rodada reabre PD1, que volta à situação
        de antes, mas com outra origem. A recuperação compara o bloco inteiro do item, e não só a situação, e não o
        encerra de novo."""
        cena = Cena(self)
        cena.verificar()
        aberta, encerrada = N.T["situacoes"]["PD"][0], N.T["situacoes"]["PD"][1]
        with redator(relevante(1, itens=[pendencia()])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        cena.acrescentar(registro("n1", "Pode encerrar a pendência."))
        n = ultima(cena) + 1
        alvo, origem = "PD1-" + CODIGO, "M%d-%s" % (n, CODIGO)
        mudanca = {"id": alvo, "situacao": encerrada + origem, "origem": [origem]}
        with mock.patch.object(N, "marcar_diario", side_effect=KeyboardInterrupt), \
                redator(relevante(n, mudancas=[mudanca])), self.assertRaises(KeyboardInterrupt):
            N.fazer_rodada(cena.estado(), "pedido", cena.config)
        d6 = cena.doc / N.T["d6"]
        self.assertIn(mudanca["situacao"], d6.read_text(encoding="utf-8"))
        with N.trava_da_pasta(cena.doc):
            N.aplicar_mudancas(cena.doc, {"mudancas": [{"id": alvo, "situacao": aberta, "origem": ["M1-" + CODIGO]}]}, {})
        with mock.patch.object(N, "chamar_redator", return_value=(neutra(), INFO)):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        bloco = dict(N.blocos_de_itens(d6.read_text(encoding="utf-8")))[alvo]
        self.assertEqual(N.situacao_do_bloco(bloco), aberta)

    def test_D05_conclusao_de_outro_projeto_nao_conta(self):
        """D05 e R47: a conclusão que dispensa outra linha na recuperação é a desta ferramenta e deste projeto. A linha de
        outro projeto, com o mesmo identificador, o mesmo código e o mesmo intervalo, não conta."""
        cena = Cena(self)
        cena.verificar()
        ctx = N.Contexto(cena.estado(), "pedido", cena.config)
        N.usar_idioma(IDIOMA)
        linha = {"data": N.iso(N.agora()), "conversa": CONVERSA, "ferramenta": ctx.ferramenta, "etapa": "escrita",
                 "pasta_do_projeto": str(cena.projeto) + "-outro", "resultado": N.T["res_concluida"],
                 "intervalo": N.intervalo_de(CODIGO, 1, 6)}
        N.anexar("rodadas.jsonl", linha)
        self.assertFalse(N.conclusao_registrada(ctx, 1, 6))
        N.anexar("rodadas.jsonl", dict(linha, ferramenta="Outra ferramenta", pasta_do_projeto=str(cena.projeto)))
        self.assertFalse(N.conclusao_registrada(ctx, 1, 6))
        N.anexar("rodadas.jsonl", dict(linha, pasta_do_projeto=str(cena.projeto)))
        self.assertTrue(N.conclusao_registrada(ctx, 1, 6))
        self.assertEqual(len(conclusoes(cena)), 3)

    def test_A07_origem_que_vira_o_proprio_item_sai(self):
        """A07 e R35: 2 decisões novas de mesmo texto ficam com 1 identificador só. A origem que era a outra decisão
        passaria a ser a própria decisão e sai, e a mensagem de origem fica."""
        cena = Cena(self)
        cena.verificar()
        vigente = N.T["situacoes"]["D"][0]

        def decisao(ref, origem):
            return {"ref": ref, "tipo": "D", "texto": "Usar a cor azul no painel.", "origem": origem, "situacao": vigente,
                    "recomendacao": "", "depende_de": ""}
        m1 = "M1-" + CODIGO
        with redator(relevante(1, itens=[decisao("N1", [m1, "N2"]), decisao("N2", [m1])])):
            self.assertEqual(N.fazer_rodada(cena.estado(), "pedido", cena.config), "")
        blocos = dict(N.blocos_de_itens((cena.doc / N.T["d4"]).read_text(encoding="utf-8")))
        self.assertEqual(list(blocos), ["D1-" + CODIGO])
        origem = [linha for linha in blocos["D1-" + CODIGO].splitlines() if linha.startswith("- %s:" % N.T["origem"])]
        self.assertEqual(origem, ["- %s: %s" % (N.T["origem"], m1)])


class Ocultacao(unittest.TestCase):
    def setUp(self):
        N.usar_idioma(IDIOMA)

    def test_A19_crase_depois_do_rotulo_fechado_abre_o_valor(self):
        """A19 e R23: depois do separador, só é marca o que fecha a abertura do rótulo, com os mesmos sinais. A crase
        depois de um rótulo já fechado abre o valor, que sai inteiro. O rótulo com o nome entre aspas dentro do negrito
        e a tabulação escrita como escape na saída bruta também valem."""
        campo, m = "sen" + "ha", "**"
        for texto in (m + campo + m + ": `primeira SEGUNDA` resto", m + campo + ":" + m + "`primeira SEGUNDA` resto",
                      "__" + campo + ":__`primeira SEGUNDA` resto", "__" + campo + "__: `primeira SEGUNDA` resto",
                      "`" + campo + "`: `primeira SEGUNDA` resto", m + '"' + campo + '":' + m + ' "primeira SEGUNDA" resto',
                      json.dumps({"text": m + campo + ":" + m + '\t"primeira SEGUNDA" resto'}),
                      json.dumps({"text": "__" + campo + ':__ "primeira SEGUNDA" resto'})):
            oculto = N.ocultar(texto)
            self.assertNotIn("SEGUNDA", oculto, texto)
            self.assertNotIn("primeira", oculto, texto)
            self.assertIn("resto", oculto, texto)

    def test_D12_A54_escapes_que_mudam_o_valor_ficam(self):
        """D12: na saída bruta, a barra literal antes de `/` fica como veio; só as 2 barras escapadas do começo de um
        endereço são trocadas, e a senha do endereço sai. A54: o escape das aspas dentro de um valor não vira aspas, e
        o valor sai inteiro."""
        self.assertEqual(N.json_legivel('{"m": "a\\\\/b"}'), '{"m": "a\\\\/b"}')
        valor = "S3nh4" + "Fict1c1a"
        endereco = json.dumps({"text": "redis://:" + valor + "@cache.example.com/0"}).replace("/", "\\/")
        self.assertNotIn(valor, N.ocultar(N.json_legivel(endereco)))
        campo = "pass" + "word"
        self.assertNotIn("SEGUNDA", N.ocultar(N.json_legivel('{"%s":"PRIMEIRA\\u0022SEGUNDA"}' % campo)))
        self.assertEqual(N.json_legivel("a\\u0041b \\u000a \\u0022"), "aAb \\u000a \\u0022")


class Documentos(unittest.TestCase):
    def test_D03_limite_das_versoes_misturadas_esta_registrado(self):
        """D03: o processo de uma versão anterior que ainda roda depois da atualização não entende o estado novo. Não
        existe correção no programa novo para o programa antigo: a spec registra a premissa e os 2 guias mandam esperar
        as rodadas e as verificações em andamento antes de atualizar."""
        spec = (RAIZ / "SPEC.md").read_text(encoding="utf-8")
        self.assertIn("versões misturadas", spec)
        self.assertIn("checks in progress", (RAIZ / "README.md").read_text(encoding="utf-8"))
        self.assertIn("verificações em andamento", (RAIZ / "README.pt-br.md").read_text(encoding="utf-8"))

    def test_mapa(self):
        """Cada defeito D01 a D14 e cada variante corrigida aponta para um teste que existe e que cita o item no nome
        ou na descrição."""
        self.assertEqual(sorted(i for i in ITENS if i.startswith("D")), ["D%02d" % n for n in range(1, 15)])
        for item, (arquivo, metodo) in ITENS.items():
            arvore = ast.parse((RAIZ / arquivo).read_text(encoding="utf-8"))
            achados = [f for f in ast.walk(arvore) if isinstance(f, ast.FunctionDef) and f.name == metodo]
            self.assertEqual(len(achados), 1, "%s: %s não existe em %s" % (item, metodo, arquivo))
            self.assertIn(item, metodo + " " + (ast.get_docstring(achados[0]) or ""), "%s: %s não cita o item" % (item, metodo))


if __name__ == "__main__":
    unittest.main()
