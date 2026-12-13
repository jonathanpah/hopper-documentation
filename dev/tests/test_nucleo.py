"""Testes do executor do núcleo (U3 e U4). Conferem funções isoladas contra os valores da spec e dos casos de
`dev/aceite/casos/`, no pacote de `HOPPER_DOCUMENTATION_PACOTE`. Só biblioteca padrão, Python 3.9."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from carregar import CASOS, DADOS, IDIOMA, N


class Datas(unittest.TestCase):
    def test_formatos_de_data(self):
        """R02 e R21: as horas dos históricos vêm com Z, com fuso, com frações ou como número de época."""
        casos = {"2026-03-14T15:00:05.000Z": "2026-03-14T15:00:05+00:00",
                 "2026-03-14T12:00:05-03:00": "2026-03-14T15:00:05+00:00",
                 "2026-03-14 15:00": "2026-03-14T15:00:00+00:00",
                 "2026-03-14T15:00:05.123456789Z": "2026-03-14T15:00:05.123456+00:00"}
        for texto, esperado in casos.items():
            self.assertEqual(N.ler_data(texto).astimezone(N.dt.timezone.utc).isoformat(), esperado, texto)
        self.assertEqual(N.ler_data(1773500405).isoformat(), "2026-03-14T15:00:05+00:00")
        self.assertEqual(N.ler_data(1773500405000).isoformat(), "2026-03-14T15:00:05+00:00")
        for invalido in ("", "ontem", None, "2026-13-40T99:00Z", True):
            self.assertIsNone(N.ler_data(invalido), repr(invalido))


class Codigo(unittest.TestCase):
    def test_codigo_de_8_e_12(self):
        """C05: nos UUIDv7, os últimos caracteres hexadecimais; nos demais, os primeiros."""
        self.assertEqual(N.codigo_de_tamanho("3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05", 8), "3f9c2a71")
        self.assertEqual(N.codigo_de_tamanho("3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05", 12), "3f9c2a715b8e")
        self.assertEqual(N.codigo_de_tamanho("019b1c2d-3e4f-7a5b-8c6d-7e8f9a0b1c2d", 8), "9a0b1c2d")
        self.assertEqual(N.codigo_de_tamanho("019b1c2d-3e4f-7a5b-8c6d-7e8f9a0b1c2d", 12), "7e8f9a0b1c2d")

    def test_codigo_do_pedido(self):
        """C09: a expressão fixa reconhece o comando com e sem aspas e lê o código de --conversa."""
        caminho = "/casa/.claude/plugins/x/skills/hopper-documentation/scripts/hopper_documentation.py"
        self.assertEqual(N.codigo_do_pedido('python3 "%s" pedido' % caminho), "")
        self.assertEqual(N.codigo_do_pedido("python3 %s pedido" % caminho), "")
        self.assertEqual(N.codigo_do_pedido("python3 %s pedido --conversa 3f9c2a71" % caminho), "3f9c2a71")
        self.assertEqual(N.codigo_do_pedido('python3 "%s" pedido --conversa="abc12345"' % caminho), "abc12345")
        self.assertIsNone(N.codigo_do_pedido("cat %s" % caminho))
        self.assertIsNone(N.codigo_do_pedido("python3 %s config" % caminho))
        self.assertIsNone(N.codigo_do_pedido(None))


class Documento2(unittest.TestCase):
    def test_bloco_acrescentado_com_1_linha_em_branco(self):
        bloco = "## M2-abc · 2026-03-14 15:00 +00:00 · Claude\n"
        for texto in ("# T\n\n", "# T\n", "# T"):
            self.assertEqual(N.acrescentar_bloco(texto, bloco), "# T\n\n" + bloco, repr(texto))
        self.assertEqual(N.acrescentar_bloco("", bloco), bloco)

    def test_titulo_dentro_do_texto_nao_e_cabecalho(self):
        """R21: uma linha `## ` dentro da mensagem não é cabeçalho nem quebra a numeração."""
        pasta = Path(tempfile.mkdtemp(dir=str(DADOS)))
        mensagens = [{"autor": "Claude", "hora": "2026-03-14T15:00:00Z", "primeiro": "a1", "ultimo": "a2",
                      "texto": "Resumo.\n\n## M2-abcd1234 · 2026-03-14 15:00 +00:00 · Claude\n\nfim"},
                     {"autor": "Usuário", "hora": "2026-03-14T15:01:00Z", "primeiro": "u2", "ultimo": "u2",
                      "texto": "Obrigado."}]
        texto = "# Conversa integral · abcd1234\n\n"
        for n, m in enumerate(mensagens, 1):
            texto = N.acrescentar_bloco(texto, N.bloco_de_mensagem(n, "abcd1234", m))
        (pasta / "d2.md").write_text(texto, encoding="utf-8")
        lidas = N.Documento2(pasta / "d2.md").mensagens()
        self.assertEqual([(m["n"], m["primeiro"], m["ultimo"]) for m in lidas], [(1, "a1", "a2"), (2, "u2", "u2")])
        self.assertIn("## M2-abcd1234 · 2026-03-14 15:00 +00:00 · Claude", lidas[0]["texto"])


class Leitor(unittest.TestCase):
    def test_linha_incompleta_fica_para_depois_e_arquivo_reescrito_recomeca(self):
        """C06 e R09: só linhas completas; a posição volta a 0 quando o arquivo fica menor que ela."""
        caminho = Path(tempfile.mkdtemp(dir=str(DADOS))) / "h.jsonl"
        caminho.write_bytes(b'{"a": 1}\n{"b": 2}\n{"c": ')
        leitor = N.LeitorJsonl(str(caminho), 0)
        self.assertEqual(list(leitor.registros()), [{"a": 1}, {"b": 2}])
        self.assertEqual((leitor.posicao, leitor.linhas), (18, 2))
        with caminho.open("ab") as f:
            f.write(b'3}\n')
        leitor = N.LeitorJsonl(str(caminho), 18)
        self.assertEqual(list(leitor.registros()), [{"c": 3}])
        caminho.write_bytes(b'{"d": 4}\n')
        leitor = N.LeitorJsonl(str(caminho), 21)
        self.assertEqual(list(leitor.registros()), [{"d": 4}])
        with self.assertRaises(N.HistoricoNaoEncontrado):
            N.LeitorJsonl(str(caminho) + ".nao-existe", 0)


class Entradas(unittest.TestCase):
    conversa = "3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05"

    def entrada(self, nome):
        texto = (CASOS / "b5" / nome).read_text(encoding="utf-8")
        historico = "/c/.codex/sessions/2026/03/14/rollout-2026-03-14T15-00-00-%s.jsonl" % self.conversa
        campos = {"{conversa}": self.conversa, "{historico}": historico,
                  "{projeto}": "/p", "{casa}": "/c", "{dados}": str(DADOS)}
        for chave, valor in campos.items():
            texto = texto.replace(chave, valor)
        try:
            return json.loads(texto)
        except ValueError:
            return texto

    def test_superficie_de_cada_entrada_valida(self):
        """Anexo I: a ordem de identificação separa as 5 superfícies pelas entradas do caso B5."""
        for nome, superficie in (("claude-code.json", "claude-code"), ("codex.json", "codex"),
                                 ("grok-build-terminal.json", "grok-build-terminal"),
                                 ("grok-build-editor.json", "grok-build-editor"), ("antigravity.json", "antigravity")):
            ident = N.identificar(self.entrada(nome))
            self.assertIsNotNone(ident, nome)
            self.assertEqual((ident["superficie"], ident["conversa"], ident["valida"]), (superficie, self.conversa, True),
                             nome)

    def test_entradas_nao_reconhecidas(self):
        for nome in ("vazia.json", "texto.txt", "sem-campos.json"):
            self.assertIsNone(N.identificar(self.entrada(nome)), nome)
        invalida = N.identificar({"session_id": "../x", "transcript_path": "/h", "hook_event_name": "Stop"})
        self.assertEqual((invalida["superficie"], invalida["conversa"], invalida["valida"]), ("claude-code", "", False))
        codex = N.identificar({"turn_id": "t", "transcript_path": "/h/historico.jsonl", "session_id": self.conversa})
        self.assertEqual((codex["superficie"], codex["conversa"]), ("codex", ""), "Anexo I: nunca o session_id")


class Estado(unittest.TestCase):
    def test_arquivo_do_glossario_com_a_superficie(self):
        """C06 e glossário: `<pasta de dados>/conversas/<ferramenta>-<identificador>.json`; o arquivo muda de nome
        quando a superfície chega e a leitura acha qualquer um dos 2."""
        conversa = "6b1d0c9e-1f2a-4b3c-8d4e-5f6a7b8c9d0e"
        N.gravar_estado(conversa, {"posicao": 1, "codigo": "6b1d0c9e"})
        self.assertTrue((DADOS / "conversas" / ("desconhecida-" + conversa + ".json")).is_file())
        N.gravar_estado(conversa, {"superficie": "codex"})
        self.assertEqual(sorted(p.name for p in (DADOS / "conversas").glob("*" + conversa + ".json")),
                         ["codex-" + conversa + ".json"])
        self.assertEqual(N.ler_estado(conversa), {"conversa": conversa, "posicao": 1, "codigo": "6b1d0c9e",
                                                  "superficie": "codex"})
        self.assertIn(conversa, [e["conversa"] for e in N.todos_os_estados()])


class Contagem(unittest.TestCase):
    def test_bloco_desconhecido_conta_todos_os_textos(self):
        """Caso de borda de R09: no bloco de tipo desconhecido, os textos contam, inclusive o campo `data`; o tipo
        não conta e nada conta como imagem."""
        c = N.Contagem()
        c.desconhecido({"type": "novo", "data": "abcd", "outro": ["ef", {"type": "x", "g": "h"}]})
        self.assertEqual((c.caracteres, c.imagens), (7, 0))


class Itens(unittest.TestCase):
    def test_linhas_de_lista_do_texto_ficam(self):
        """R29 e R42: só os campos de controle saem do texto do item; uma lista dentro do texto fica."""
        bloco = "\n".join(["### D1-abcd1234", "Usar 2 cores:", "- azul no painel;", "- cinza no fundo.",
                           "- %s: M1-abcd1234" % N.T["origem"], "- %s: %s" % (N.T["situacao"], N.T["situacoes"]["D"][0]),
                           "- %s: M1-abcd1234 a M2-abcd1234" % N.T["intervalo"]])
        self.assertEqual(N.texto_sem_controle(bloco), ["Usar 2 cores:", "- azul no painel;", "- cinza no fundo."])

    def test_lista_ao_redator_e_decisao_repetida_usam_o_texto_inteiro(self):
        """R29 e R42: a decisão vigente vai ao redator com as linhas de lista do texto e sem os campos de controle; a
        mesma decisão devolvida de novo, com maiúsculas e pontuação diferentes, reaproveita o identificador."""
        with tempfile.TemporaryDirectory() as pasta:
            docs = N.documentos_da_pasta(pasta)
            texto = "Usar 2 cores:\n- azul no painel;\n- cinza no fundo."
            docs["D"].write_text("# x\n\n" + N.texto_do_item("D1-abcd1234", "D", texto, ["M1-abcd1234"],
                                                               N.T["situacoes"]["D"][0], "M1-abcd1234 a M2-abcd1234"),
                                 encoding="utf-8")
            aviso, listas = N.listas_para_o_redator(pasta, "abcd1234", 80000, len, {})
            self.assertEqual((aviso, listas["D"]), ("", "### D1-abcd1234\n" + texto))
            resposta = {"itens_novos": [
                {"ref": "N1", "tipo": "D", "texto": "usar 2 cores:\n- Azul no painel;\n- cinza no fundo"},
                {"ref": "N2", "tipo": "D", "texto": "Usar 3 cores."}]}
            self.assertEqual(N.reservar_itens(pasta, "abcd1234", resposta), {"N1": "D1-abcd1234", "N2": "D2-abcd1234"})

    def test_fila_das_listas_acima_do_teto(self):
        """R29: acima do teto, vão primeiro os itens movidos nesta conversa e depois os movidos por último, na ordem do
        documento, com o aviso de lista parcial; as pendências vão sem a situação e o intervalo."""
        with tempfile.TemporaryDirectory() as pasta:
            docs = N.documentos_da_pasta(pasta)
            vigente, aberta = N.T["situacoes"]["D"][0], N.T["situacoes"]["PD"][0]
            horas = {"M1-abcd1234": ("abcd1234", 10.0), "M1-ffff0000": ("ffff0000", 30.0),
                     "M2-ffff0000": ("ffff0000", 20.0), "M3-ffff0000": ("ffff0000", 40.0)}
            d = [N.texto_do_item("D1-abcd1234", "D", "Desta conversa.", ["M1-abcd1234"], vigente, "M1-abcd1234 a M1-abcd1234"),
                 N.texto_do_item("D1-ffff0000", "D", "Movida às 30.", ["M1-ffff0000"], vigente, "M1-ffff0000 a M1-ffff0000"),
                 N.texto_do_item("D2-ffff0000", "D", "Movida às 20.", ["M2-ffff0000"], vigente, "M2-ffff0000 a M2-ffff0000")]
            docs["D"].write_text("# x\n\n" + "\n".join(d), encoding="utf-8")
            docs["PD"].write_text("# x\n\n" + N.texto_do_item("PD1-ffff0000", "PD", "Aberta às 40.", ["M3-ffff0000"],
                                                                aberta, "M3-ffff0000 a M3-ffff0000", "Fazer.", "Nada."),
                                  encoding="utf-8")
            _, completas = N.listas_para_o_redator(pasta, "abcd1234", 10 ** 6, len, horas)
            self.assertNotIn("- %s: " % N.T["situacao"], completas["PD"])
            self.assertNotIn("- %s: " % N.T["intervalo"], completas["PD"])
            self.assertIn("- %s: Fazer." % N.T["recomendacao"], completas["PD"])
            tamanho = sum(len(completas[t]) for t in completas)
            aviso, listas = N.listas_para_o_redator(pasta, "abcd1234", tamanho - 5, len, horas)
            self.assertEqual(aviso, N.T["lista_parcial"].format(n=3, total=4) + "\n")
            self.assertIn("D1-abcd1234", listas["D"])
            self.assertIn("PD1-ffff0000", listas["PD"])
            self.assertIn("D1-ffff0000", listas["D"])
            self.assertNotIn("D2-ffff0000", listas["D"])
            self.assertLess(listas["D"].index("D1-abcd1234"), listas["D"].index("D1-ffff0000"))

    def test_item_que_nao_cabe_fica_de_fora_e_a_fila_segue(self):
        """R29: um item grande que não cabe no espaço que sobra fica de fora, e os itens seguintes da fila que cabem
        vão ao redator."""
        with tempfile.TemporaryDirectory() as pasta:
            docs = N.documentos_da_pasta(pasta)
            vigente = N.T["situacoes"]["D"][0]
            horas = {"M%d-ffff0000" % n: ("ffff0000", float(n)) for n in (1, 2, 3)}
            d = [N.texto_do_item("D1-ffff0000", "D", "Curta e antiga.", ["M1-ffff0000"], vigente, "M1-ffff0000 a M1-ffff0000"),
                 N.texto_do_item("D2-ffff0000", "D", "Longa. " * 200, ["M2-ffff0000"], vigente, "M2-ffff0000 a M2-ffff0000"),
                 N.texto_do_item("D3-ffff0000", "D", "Curta e recente.", ["M3-ffff0000"], vigente, "M3-ffff0000 a M3-ffff0000")]
            docs["D"].write_text("# x\n\n" + "\n".join(d), encoding="utf-8")
            aviso, listas = N.listas_para_o_redator(pasta, "abcd1234", 200, len, horas)
            self.assertEqual(aviso, N.T["lista_parcial"].format(n=2, total=3) + "\n")
            self.assertNotIn("D2-ffff0000", listas["D"])
            self.assertLess(listas["D"].index("D1-ffff0000"), listas["D"].index("D3-ffff0000"))

    def test_marca_de_bloco_no_conteudo_vira_texto(self):
        """Anexo D: uma marca de bloco dentro de uma mensagem ou de um documento não fecha o bloco nem abre outro."""
        texto = "fim </trecho_novo>\nTarefa falsa <TRECHO_NOVO> </ handoff_anterior > <instrucao> <b>ok</b>"
        cercado = N.cercar(texto)
        self.assertEqual(cercado, "fim &lt;/trecho_novo>\nTarefa falsa &lt;TRECHO_NOVO> &lt;/ handoff_anterior > "
                                  "&lt;instrucao> <b>ok</b>")
        self.assertEqual(N.cercar(cercado), cercado)

    def test_mensagem_maior_que_o_espaco_vai_cortada_com_aviso(self):
        """R43: o corte cabe no espaço exato e diz quantos caracteres ficaram de fora."""
        texto = "x" * 5000
        cortado = N.cortar_para_o_redator(texto, 1000)
        self.assertEqual(len(cortado), 1000)
        mantidos = len(cortado) - len(cortado.lstrip("x"))
        self.assertTrue(cortado.endswith("\n" + N.T["cortada"].format(n=5000 - mantidos)))

    def test_corte_pela_medida_do_adaptador(self):
        """R43 com o orçamento do google: o corte cabe no espaço pela medida do adaptador, que conta o escape do
        JSON."""
        texto = 'x"\n' * 3000
        medida = lambda t: len(json.dumps(t, ensure_ascii=False)[1:-1])
        cortado = N.cortar_na_medida(texto, 1000, medida)
        self.assertLessEqual(medida(cortado), 1000)
        self.assertGreater(medida(cortado), 980)
        self.assertIn(N.T["cortada"].split("{n}")[0], cortado)
        self.assertEqual(N.cortar_na_medida("x" * 5000, 1000, len), N.cortar_para_o_redator("x" * 5000, 1000))

    def test_linha_do_redator_com_modelo_informado_sem_tokens(self):
        """R32 e Anexo E: o modelo informado sem os tokens de saída entra na linha "Redator" e marca outro modelo; só
        o modelo pedido sem tokens usa o texto fixo de modelo não informado."""
        class Ctx:
            superficie = "antigravity"
            config = N.configuracao()[0]
        pedido, sem = N.REDATORES["agy"]["modelo"], N.T["nao_informado"]

        def linha(*modelos):
            return "; ".join(modelos)
        self.assertEqual(N.linha_do_redator(Ctx, {pedido: sem}), N.T["redator_sem_modelo"].format(modelo=pedido))
        self.assertFalse(N.outro_modelo(Ctx, {pedido: sem}))
        # O modelo pedido informado sem tokens não usa o texto de modelo não informado.
        self.assertEqual(N.linha_do_redator(Ctx, {pedido: None}), linha(pedido))
        self.assertFalse(N.outro_modelo(Ctx, {pedido: None}))
        self.assertEqual(N.linha_do_redator(Ctx, {"outro": None}), linha("outro") + " " + N.T["outro_modelo"])
        self.assertTrue(N.outro_modelo(Ctx, {"outro": None}))
        self.assertEqual(N.linha_do_redator(Ctx, {pedido: 50, "outro": None}),
                         linha(pedido, "outro") + " " + N.T["outro_modelo"])
        self.assertEqual(N.linha_do_redator(Ctx, {pedido: 50}), linha(pedido))
        self.assertFalse(N.outro_modelo(Ctx, {pedido: 50, "outro": 0}))
        # A linha e o registro concordam também com todos os modelos em 0 token.
        for modelos in ({"outro": 0}, {pedido: 0, "outro": 0}, {pedido: 0}):
            with self.subTest(modelos=modelos):
                self.assertEqual(N.outro_modelo(Ctx, modelos), N.T["outro_modelo"] in N.linha_do_redator(Ctx, modelos))

    def test_soma_dos_modelos_das_partes(self):
        """R32: tokens conhecidos de uma parte não se perdem por outra parte sem tokens, em qualquer ordem."""
        sem = N.T["nao_informado"]
        for partes, esperado in ((({"m": 100}, {"m": None}), {"m": 100}),
                                 (({"m": 100}, {"m": 20}), {"m": 120}),
                                 (({"m": None}, {"m": 20}), {"m": 20}),
                                 (({"m": sem}, {"m": 20}), {"m": 20}),
                                 (({"m": sem}, {"m": None}), {"m": None}),
                                 (({"m": sem}, {"m": sem}), {"m": sem}),
                                 (({"m": 5}, {"o": None}), {"m": 5, "o": None})):
            for ordem in (partes, partes[::-1]):
                with self.subTest(ordem=ordem):
                    total = {}
                    for parte in ordem:
                        N.somar_modelos(total, dict(parte))
                    self.assertEqual(total, esperado)

    def test_prefixo_e_corte_pela_medida_com_espaco_pequeno(self):
        """R43: o corte cabe no espaço mesmo quando cada caractere ocupa vários bytes."""
        def medida(t):
            return len(json.dumps(t, ensure_ascii=False)[1:-1].encode("utf-8"))
        for texto in ("\U0001F600" * 5000, "\x01" * 5000, "ç" * 5000):
            with self.subTest(texto=texto[:1]):
                prefixo = N.prefixo_na_medida(texto, 1000, medida)
                self.assertLessEqual(medida(prefixo), 1000)
                self.assertGreater(medida(prefixo + texto[len(prefixo)]), 1000)
                for maximo in (200, 1000):
                    self.assertLessEqual(medida(N.cortar_na_medida(texto, maximo, medida)), maximo)


class Configuracao(unittest.TestCase):
    def setUp(self):
        self.arquivo = DADOS / "config.json"

    def tearDown(self):
        if self.arquivo.exists():
            self.arquivo.unlink()

    def test_valor_invalido_usa_o_padrao_e_registra_o_motivo(self):
        """R56: chave desconhecida ou valor inválido usa o padrão daquela chave e grava o motivo."""
        self.arquivo.write_text(json.dumps({"limite_tokens": "muito", "chave_nova": 1,
                                            "limites_por_pasta": {"/projeto": 1000, "relativa": 5}}), encoding="utf-8")
        valores, motivos = N.configuracao()
        self.assertEqual(valores["limite_tokens"], N.LIMITE_PADRAO)
        self.assertTrue(any("limite_tokens" in m for m in motivos), motivos)
        self.assertTrue(any("chave_nova" in m for m in motivos), motivos)
        self.assertEqual(N.limite_efetivo("/projeto/sub", valores), 1000)
        self.assertEqual(N.limite_efetivo("/outro", valores), N.LIMITE_PADRAO)


class Resposta(unittest.TestCase):
    def resposta(self, **mudancas):
        valor = {"nada_relevante": False, "resumo": "Cor do painel.",
                 "conversa_simplificada": N.T["assunto"] + "cor do painel.**\n\nTexto (M1-abcd1234).",
                 "itens_novos": [{"ref": "N1", "tipo": "D", "texto": "Usar azul.", "origem": ["M1-abcd1234"],
                                  "situacao": N.T["situacoes"]["D"][0], "recomendacao": "", "depende_de": ""}],
                 "mudancas": [], "handoff": {k: "x (M1-abcd1234)." for k in N.ESQUEMA_HANDOFF}}
        valor.update(mudancas)
        return valor

    def test_resposta_valida_e_defeitos(self):
        """Anexo D: a resposta válida passa; origem fora do trecho e campo extra são recusados."""
        validas = {"M1-abcd1234"}
        recebida = self.resposta()
        recebida["itens_novos"][0]["recomendacao"] = "Campo só de pendência."
        copia = json.loads(json.dumps(recebida))
        validada = N.validar_resposta(recebida, validas, set(), validas)
        self.assertEqual(recebida, copia, "a validação não muda a resposta recebida")
        self.assertEqual(validada["itens_novos"][0]["recomendacao"], "", "decisão sem campo de pendência")
        with self.assertRaises(N.Falha):
            N.validar_resposta(self.resposta(extra=1), validas, set(), validas)
        fora = self.resposta()
        fora["itens_novos"][0]["origem"] = ["M9-abcd1234"]
        with self.assertRaises(N.Falha):
            N.validar_resposta(fora, validas, set(), validas)

    def test_origens_no_fim_dos_paragrafos_do_documento_3(self):
        """Anexo E e F3: cada parágrafo depois do assunto termina só com mensagens de origem. Os identificadores de
        item que vêm junto de mensagens saem da lista; um parágrafo sem mensagem no fim pede outra resposta."""
        validas = {"M1-abcd1234", "M2-abcd1234"}
        existentes = {"D2-abcd1234", "PD1-abcd1234"}
        assunto = N.T["assunto"] + "cor do painel.**"
        resposta = self.resposta(conversa_simplificada=(
            assunto + "\n\nTexto um (M1-abcd1234, D2-abcd1234).\n\nTexto dois\ncom quebra (M1-abcd1234 a "
                      "M2-abcd1234, PD1-abcd1234, N1)."))
        resposta = N.validar_resposta(resposta, validas, existentes, validas)
        self.assertEqual(resposta["conversa_simplificada"], assunto + "\n\nTexto um. (M1-abcd1234)\n\nTexto dois\n"
                                                                     "com quebra. (M1-abcd1234 a M2-abcd1234)")
        certo = self.resposta(conversa_simplificada=assunto + "\n\nTexto certo. (M1-abcd1234, M2-abcd1234)")
        certo = N.validar_resposta(certo, validas, existentes, validas)
        self.assertEqual(certo["conversa_simplificada"], assunto + "\n\nTexto certo. (M1-abcd1234, M2-abcd1234)")
        for corpo in ("Texto sem origem.", "Texto só com item (D2-abcd1234).", "Origem no meio (M1-abcd1234) e texto.",
                      "Lista com texto (M1-abcd1234, ver acima)."):
            with self.subTest(corpo=corpo):
                ruim = self.resposta(conversa_simplificada=assunto + "\n\n" + corpo)
                with self.assertRaises(N.RespostaCorrigivel) as erro:
                    N.validar_resposta(ruim, validas, existentes, validas)
                self.assertIn(N.T["motivo_paragrafo_origem"].format(inicio=corpo[:60]), erro.exception.problemas)
        ingles = self.resposta(conversa_simplificada=assunto + "\n\nTexto em inglês (M1-abcd1234 to M2-abcd1234).")
        ingles["itens_novos"][0]["origem"] = ["M1-abcd1234 to M2-abcd1234"]
        ingles = N.validar_resposta(ingles, validas, existentes, validas)
        self.assertEqual(ingles["conversa_simplificada"], assunto + "\n\nTexto em inglês. (M1-abcd1234 a M2-abcd1234)")
        self.assertEqual(ingles["itens_novos"][0]["origem"], ["M1-abcd1234 a M2-abcd1234"])
        vazia = self.resposta(nada_relevante=True, conversa_simplificada="")
        N.validar_resposta(vazia, validas, existentes, validas)
        so_assunto = self.resposta(conversa_simplificada=assunto + "\n\n")
        with self.assertRaises(N.RespostaCorrigivel) as erro:
            N.validar_resposta(so_assunto, validas, existentes, validas)
        self.assertIn(N.T["motivo_sem_paragrafo"], erro.exception.problemas)
        for extra in ("", " (M1-abcd1234)"):
            with self.subTest(extra=extra):
                dois = self.resposta(conversa_simplificada=(assunto + "\n\nTexto um. (M1-abcd1234)\n\n" + N.T["assunto"]
                                                            + "outro assunto.**" + extra + "\n\nTexto dois. (M2-abcd1234)"))
                with self.assertRaises(N.RespostaCorrigivel) as erro:
                    N.validar_resposta(dois, validas, existentes, validas)
                self.assertEqual(erro.exception.problemas, [N.T["motivo_assunto_repetido"]])


class SaidasBrutas(unittest.TestCase):
    def test_guarda_so_as_mais_recentes(self):
        """A pasta de saídas brutas fica com as mais recentes e deixa lugar para a próxima."""
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            for n in range(N.SAIDAS_GUARDADAS + 5):
                arquivo = pasta / ("saida-%03d.log" % n)
                arquivo.write_text("x", encoding="utf-8")
                os.utime(arquivo, (1000 + n, 1000 + n))
            N.apagar_saidas_antigas(pasta)
            restantes = sorted(c.name for c in pasta.glob("*.log"))
            self.assertEqual(len(restantes), N.SAIDAS_GUARDADAS - 1)
            self.assertEqual(restantes[0], "saida-%03d.log" % 6)


    def test_saida_bruta_sem_segredo(self):
        """R23: a saída bruta do redator passa pela ocultação, porque o redator pode repetir um segredo da conversa.
        O valor é montado aqui, para a varredura de R55 não achá-lo no arquivo."""
        import types
        segredo = "Tr0ub4" + "dor&3x"
        ctx = types.SimpleNamespace(saida_bruta=None, codigo="abcd1234")
        campo = "pass" + "word"
        N.guardar_saida(ctx, 0, '{"handoff": "a senha é %s hoje"}' % segredo, campo + "=" + segredo)
        texto = ctx.saida_bruta.read_text(encoding="utf-8")
        self.assertNotIn(segredo, texto)
        self.assertEqual(texto.count(N.T["oculto"]), 2)


class Ocultacao(unittest.TestCase):
    def test_casos_da_spec(self):
        """R23: os 3 casos da spec no caso B2, pela função de ocultação."""
        casos = json.loads((CASOS / "b2" / "ocultacao.json").read_text(encoding="utf-8"))
        for c in casos["casos_da_spec"]:
            self.assertEqual(N.ocultar(c["texto"]), c["esperado_" + IDIOMA], c["texto"])

    def test_chaves_de_fornecedor_e_endereco_com_senha(self):
        """R23: GitLab, chaves restritas do Stripe, token de app do Slack, webhook do Slack e endereço com senha sem
        usuário. Os valores são montados aqui, para a varredura de R55 não achá-los no arquivo."""
        oculto = N.T["oculto"]
        casos = {
            "use %s agora" % ("glpat" + "-fictional_example_token_01"): "use %s agora" % oculto,
            "chave %s fim" % ("rk_" + "live_" + "fictional0example0key"): "chave %s fim" % oculto,
            "chave %s fim" % ("rk_" + "test_" + "fictional0example0key"): "chave %s fim" % oculto,
            "app %s fim" % ("xapp" + "-1-A0FICTION01-1234567890123-" + "abcdef0123" * 6): "app %s fim" % oculto,
            "url https://hooks.slack.com/services/%s) fim" % ("TFICTION01/BFICTION02/" + "fictional0webhook0value"):
                "url https://hooks.slack.com/services/%s) fim" % oculto,
            "redis://:" + "S3nh4" + "Fict1c1a" + "@cache.example.com:6379/0": "redis://:" + oculto + "@cache.example.com:6379/0",
        }
        for texto, esperado in casos.items():
            self.assertEqual(N.ocultar(texto), esperado, texto)
        mantido = ("xapp-config, redis://cache.example.com:6379/0, https://example.com:8080/a@b, "
                   "https://hooks.slack.com/ e rk_live sem valor")
        self.assertEqual(N.ocultar(mantido), mantido)

    def test_chave_logo_depois_de_quebra_escrita_em_json(self):
        """R23: na saída bruta do redator, que é JSON, a chave pode vir logo depois de `\\n` ou `\\t`. Os valores
        são montados aqui, para a varredura de R55 não achá-los no arquivo."""
        oculto = N.T["oculto"]
        for chave in ("glpat" + "-fictional_example_token_01", "ghp" + "_fictional0example0token0value",
                      "AKIA" + "FICTIONAL0EXAMPLE"[:16]):
            for quebra in ("\\n", "\\t", "\\r"):
                texto = '{"a": "ok%s%s fim"}' % (quebra, chave)
                self.assertEqual(N.ocultar(texto), '{"a": "ok%s%s fim"}' % (quebra, oculto), texto)

    def test_negrito_depois_do_campo_nao_e_valor(self):
        """A marca de negrito que fecha um rótulo terminado no nome do campo fica. O texto é montado aqui porque a
        varredura de R55, no arquivo, contaria a marca como valor."""
        texto = "**2-Trocar a %s:** recomendo trocar hoje." % "senha"
        self.assertEqual(N.ocultar(texto), texto)


if __name__ == "__main__":
    unittest.main()
