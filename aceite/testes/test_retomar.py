"""Teste de aceite T61 (comando de retomada). Critério da marca criterios-v3.0.0-10 (SPEC.md, R61 e C34).

A pasta sintética `aceite/casos/retomar/projeto/` está em português, então a saída sobre ela segue os textos de
português nos 2 idiomas dos testes (R48). Só a pasta sem conversas usa o idioma configurado.
"""
import json
import time

from apoio import CASOS, TEXTO, TEXTOS, CasoDeAceite, copiar_pasta, grava_json, inventario, le

PT = TEXTOS["pt-br"]
PASTA = CASOS / "retomar" / "projeto"
CONVERSAS = PT["pasta_doc"] + "/" + PT["conversas"] + "/"
VACANCIA = "c41e7a92"
INADIMPLENCIA = "5b80d3f1"
WORKSHOP = "e2f9a6b4"
ASSUNTOS = {
    VACANCIA: "Relatório de vacância de novembro do Shopping Exemplo, com 2 bases de ABL",
    INADIMPLENCIA: "Migração da planilha de inadimplência dos lojistas para um banco DuckDB",
    WORKSHOP: "Roteiro do workshop de lojistas de janeiro",
}
ESTADO_DA_VACANCIA = (
    "O script calcular_vacancia.py e as seções 1 a 3 do relatório estão prontos. Com a ABL bruta, a vacância de "
    "novembro fica em 6,8%. Com a ABL própria, fica em 7,4%. A seção 4, de comentários, está em rascunho.")
PROXIMO_DA_VACANCIA = (
    "O próximo passo é o usuário escolher a base da taxa de vacância, ABL bruta (6,8%) ou ABL própria (7,4%). Isso "
    "responde a PD1-c41e7a92 (escolher a base da taxa de vacância). Depois, Claude refaz a tabela 2 e fecha a seção 4.")
SAIDA_PADRAO = "\n".join([
    PT["retomar_mais_recente"].format(codigo=VACANCIA, ferramenta="Claude Code", hora="2026-12-10 11:12 -03:00"),
    PT["retomar_assunto"] + ASSUNTOS[VACANCIA],
    PT["retomar_estado"] + ESTADO_DA_VACANCIA,
    PT["retomar_proximo"] + PROXIMO_DA_VACANCIA,
    PT["retomar_em_dia"].format(ultima="M8-c41e7a92"),
    PT["retomar_handoff"].format(caminho=CONVERSAS + "2026-12-10-c41e7a92/7-handoff.md"),
    PT["retomar_outras"],
    "- 5b80d3f1 (Codex), 2026-12-08: " + ASSUNTOS[INADIMPLENCIA],
    "- e2f9a6b4 (Antigravity), 2026-12-04: " + ASSUNTOS[WORKSHOP],
    PT["retomar_como"],
]) + "\n"


class Retomada(CasoDeAceite):
    def copia(self, amb=None):
        amb = amb or self.amb
        copiar_pasta(PASTA, amb.projeto)
        return amb.projeto / PT["pasta_doc"]

    def retomar(self, *argumentos, amb=None, extra=None):
        """Roda o comando na pasta do projeto e confere código de saída, duração, arquivos e chamadas de IA (R61)."""
        amb = amb or self.amb
        antes = inventario(amb.raiz)
        inicio = time.monotonic()
        r = amb.roda("retomar", *argumentos, cwd=amb.projeto, extra=extra)
        duracao = time.monotonic() - inicio
        self.sucesso(r, "R61")
        self.assertLessEqual(duracao, 1.0, "R61: duração em segundos")
        self.assertEqual(inventario(amb.raiz), antes, "R61: o comando gravou arquivos")
        self.assertEqual(amb.chamadas(), [], "R61: o comando chamou IA")
        return r.stdout

    def test_R61_conversa_mais_recente(self):
        """T61: sem `--conversa`, a saída é a do Anexo E para a conversa com a última mensagem mais nova, com as
        seções do documento 7 sem as origens, a documentação em dia e as outras conversas em ordem."""
        self.copia()
        self.assertEqual(self.retomar(), SAIDA_PADRAO, "R61")

    def test_R61_conversa_indicada(self):
        """T61: com `--conversa`, a 1ª linha é a da conversa indicada, e as outras conversas listam as demais."""
        self.copia()
        saida = self.retomar("--conversa", INADIMPLENCIA).splitlines()
        self.assertEqual(saida[0], PT["retomar_indicada"].format(codigo=INADIMPLENCIA, ferramenta="Codex",
                                                                hora="2026-12-08 16:35 -03:00"), "R61")
        self.assertEqual(saida[1], PT["retomar_assunto"] + ASSUNTOS[INADIMPLENCIA], "R61")
        proximo = [l for l in saida if l.startswith(PT["retomar_proximo"])]
        self.assertTrue(proximo and "R$ 12.408,77" in proximo[0], "R61: próximo passo da conversa indicada")
        self.assertIn(PT["retomar_em_dia"].format(ultima="M8-5b80d3f1"), saida, "R61")
        self.assertEqual(saida[-4:], [PT["retomar_outras"],
                                      "- c41e7a92 (Claude Code), 2026-12-10: " + ASSUNTOS[VACANCIA],
                                      "- e2f9a6b4 (Antigravity), 2026-12-04: " + ASSUNTOS[WORKSHOP],
                                      PT["retomar_como"]], "R61")

    def test_R61_codigo_que_nao_esta_na_pasta(self):
        """T61, caso de borda: o código de `--conversa` não está na pasta. A 1ª linha é o motivo da busca do Anexo E,
        e as demais listam todas as conversas da pasta."""
        self.copia()
        motivo = PT["busca_nenhuma"].format(codigo="00000000")
        saida = self.retomar("--conversa", "00000000").splitlines()
        self.assertEqual(saida, [motivo[0].upper() + motivo[1:] + ".", PT["retomar_outras"],
                                 "- c41e7a92 (Claude Code), 2026-12-10: " + ASSUNTOS[VACANCIA],
                                 "- 5b80d3f1 (Codex), 2026-12-08: " + ASSUNTOS[INADIMPLENCIA],
                                 "- e2f9a6b4 (Antigravity), 2026-12-04: " + ASSUNTOS[WORKSHOP],
                                 PT["retomar_como"]], "R61")

    def test_R61_pasta_sem_conversas(self):
        """T61, caso de borda: sem pasta de documentação, ou com ela sem conversas, o comando imprime só a linha fixa
        de pasta sem conversas, no idioma configurado."""
        self.assertEqual(self.retomar(), TEXTO["retomar_nenhuma"] + "\n", "R61: sem pasta de documentação")
        (self.amb.projeto / TEXTO["pasta_doc"] / TEXTO["conversas"]).mkdir(parents=True)
        self.assertEqual(self.retomar(), TEXTO["retomar_nenhuma"] + "\n", "R61: pasta sem conversas")

    def test_R61_conversa_sem_handoff(self):
        """T61, caso de borda: a conversa só tem a cópia, sem documento 7. Faltam as linhas de estado atual, de próximo
        passo e do handoff, e a situação diz que a conversa ainda não tem handoff."""
        doc = self.copia()
        (doc / PT["conversas"] / "2026-12-04-e2f9a6b4" / PT["d7"]).unlink()
        saida = self.retomar("--conversa", WORKSHOP).splitlines()
        self.assertTrue(saida[0].startswith(PT["retomar_indicada"].split("{")[0] + WORKSHOP + " ("), "R61")
        self.assertIn(PT["retomar_sem_handoff"].format(codigo=WORKSHOP), saida, "R61")
        for rotulo in (PT["retomar_estado"], PT["retomar_proximo"], PT["retomar_handoff"].split("{")[0]):
            self.assertFalse([l for l in saida if l.startswith(rotulo)], "R61: linha que a conversa não tem: " + rotulo)

    def test_R61_documento_2_passa_do_handoff(self):
        """T61, caso de borda: o documento 2 tem mensagem depois da "Última mensagem coberta". A situação diz que a
        documentação está atrasada e manda rodar o pedido com o código da conversa."""
        doc = self.copia()
        d2 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d2"]
        d2.write_text(le(d2) + "\n## M9-c41e7a92 · 2026-12-10 15:30 -03:00 · Usuário\n"
                      "<!-- registros: c41e7a92-r09 c41e7a92-r09 -->\n\nVamos usar a ABL bruta.\n", encoding="utf-8")
        saida = self.retomar().splitlines()
        self.assertEqual(saida[0], PT["retomar_mais_recente"].format(codigo=VACANCIA, ferramenta="Claude Code",
                                                                    hora="2026-12-10 15:30 -03:00"), "R61")
        self.assertIn(PT["retomar_atrasada"].format(coberta="M8-c41e7a92", codigo=VACANCIA), saida, "R61")

    def test_R61_estado_com_volume_pendente(self):
        """T61, caso de borda: o estado da conversa na pasta de dados tem volume pendente. A documentação está
        atrasada, mesmo com o documento 7 cobrindo a última mensagem do documento 2."""
        self.copia()
        grava_json(self.amb.dados / "conversas" / ("claude-code-" + VACANCIA + ".json"),
                   {"conversa": "c41e7a92-3f6d-4b1e-9a52-7d0e8c1b2f40", "codigo": VACANCIA,
                    "superficie": "claude-code", "projeto": str(self.amb.projeto), "pendente": 1200})
        saida = self.retomar().splitlines()
        self.assertIn(PT["retomar_atrasada"].format(coberta="M8-c41e7a92", codigo=VACANCIA), saida, "R61")

    def test_R61_sem_pasta_de_dados(self):
        """T61, caso de borda: a pasta de dados não existe. A situação usa só os documentos 2 e 7, e o comando não cria
        a pasta de dados."""
        self.copia()
        ausente = self.amb.raiz / "dados-ausentes"
        saida = self.retomar(extra={"HOPPER_DOCUMENTATION_DADOS": ausente})
        self.assertEqual(saida, SAIDA_PADRAO, "R61")
        self.assertFalse(ausente.exists(), "R61: o comando criou a pasta de dados")

    def test_R61_textos_cortados_e_mais_conversas(self):
        """T61: o estado atual passa de 700 caracteres e o próximo passo passa de 500. Cada um termina em palavra
        inteira seguida de "…", dentro do limite. Com mais de 5 outras conversas, a lista mostra 5 e a linha de quantas
        faltam."""
        doc = self.copia()
        d7 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d7"]
        longo = " ".join(["A loja %d da ala norte segue vaga desde agosto." % n for n in range(1, 31)])
        proximo = " ".join(["Conferir o contrato da loja %d antes de fechar a tabela 2." % n for n in range(1, 21)])
        texto = le(d7).replace(ESTADO_DA_VACANCIA, longo).replace(PROXIMO_DA_VACANCIA, proximo)
        self.assertNotIn(ESTADO_DA_VACANCIA, texto)
        self.assertNotIn(PROXIMO_DA_VACANCIA, texto)
        d7.write_text(texto, encoding="utf-8")
        origem = doc / PT["conversas"] / "2026-12-04-e2f9a6b4"
        for n in range(1, 6):
            codigo = "%08x" % (0xa0000000 + n)
            destino = doc / PT["conversas"] / ("2026-11-%02d-%s" % (n, codigo))
            destino.mkdir()
            for arquivo in origem.iterdir():
                conteudo = le(arquivo).replace(WORKSHOP, codigo).replace("2026-12-04", "2026-11-%02d" % n)
                (destino / arquivo.name).write_text(conteudo, encoding="utf-8")
        saida = self.retomar().splitlines()
        for rotulo, original, limite in ((PT["retomar_estado"], longo, 700), (PT["retomar_proximo"], proximo, 500)):
            linha = [l for l in saida if l.startswith(rotulo)]
            self.assertTrue(linha, "R61: sem a linha " + rotulo)
            corpo = linha[0][len(rotulo):]
            self.assertTrue(corpo.endswith("…") and len(corpo) <= limite,
                            "R61: %s cortado em até %d: %s" % (rotulo, limite, json.dumps(corpo)))
            self.assertTrue(original.startswith(corpo[:-1]) and original[len(corpo) - 1] == " ",
                            "R61: corte fora de palavra em " + rotulo)
        outras = saida[saida.index(PT["retomar_outras"]) + 1:]
        self.assertEqual(len([l for l in outras if l.startswith("- ")]), 5, "R61: outras conversas")
        self.assertIn(PT["retomar_mais"].format(n=2), outras, "R61")
        self.assertEqual(outras[-1], PT["retomar_como"], "R61")

    def test_R61_documento_2_grande(self):
        """T61, caso de borda: o documento 2 tem dezenas de megabytes, com um trecho que não é UTF-8 no meio. O comando
        termina em até 1 segundo e acha a última mensagem."""
        doc = self.copia()
        d2 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d2"]
        texto = le(d2).encode("utf-8")
        meio = texto.index("## M7-c41e7a92".encode("utf-8"))
        bloco = "Linha de planilha colada na conversa, com a ABL de cada loja da ala norte.\n".encode("utf-8") * 140000
        d2.write_bytes(texto[:meio] + bloco + b"\xff\xfe\n" + bloco + b"\n" + texto[meio:])
        self.assertGreater(d2.stat().st_size, 20 * 1024 * 1024)
        self.assertEqual(self.retomar(), SAIDA_PADRAO, "R61")

    def mensagem_nova(self, doc, pasta, n, hora, texto, codigo=VACANCIA):
        """Acrescenta ao documento 2 da conversa 1 mensagem no formato do Anexo E."""
        d2 = doc / PT["conversas"] / pasta / PT["d2"]
        d2.write_text(le(d2) + "\n## M%d-%s · %s · Usuário\n<!-- registros: %s-r%02d %s-r%02d -->\n\n%s\n"
                      % (n, codigo, hora, codigo, n, codigo, n, texto), encoding="utf-8")

    def test_R61_ordem_pela_ultima_mensagem(self):
        """T61: a conversa mais recente é a da última mensagem mais nova, e não a da pasta com a data mais nova. Uma
        conversa de 2026-12-08 que recebe mensagem em 2026-12-11 passa para o topo, com a documentação atrasada."""
        doc = self.copia()
        self.mensagem_nova(doc, "2026-12-08-5b80d3f1", 9, "2026-12-11 09:05 -03:00", "Rodei o conferir_novembro.sql.",
                           codigo=INADIMPLENCIA)
        saida = self.retomar().splitlines()
        self.assertEqual(saida[0], PT["retomar_mais_recente"].format(codigo=INADIMPLENCIA, ferramenta="Codex",
                                                                    hora="2026-12-11 09:05 -03:00"), "R61")
        self.assertIn(PT["retomar_atrasada"].format(coberta="M8-5b80d3f1", codigo=INADIMPLENCIA), saida, "R61")
        self.assertEqual(saida[-4:-1], [PT["retomar_outras"],
                                        "- c41e7a92 (Claude Code), 2026-12-10: " + ASSUNTOS[VACANCIA],
                                        "- e2f9a6b4 (Antigravity), 2026-12-04: " + ASSUNTOS[WORKSHOP]], "R61")

    def test_R61_cabecalho_citado_e_ultima_mensagem_longa(self):
        """T61, caso de borda: uma mensagem que cita os cabeçalhos de outras, em sequência ou não, não muda a última
        mensagem, nem quando ela é longa."""
        doc = self.copia()
        d2 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d2"]
        blocos = le(d2).split("\n## M")
        citado = "Copiei os blocos antigos:\n\n## M" + "\n## M".join(blocos[1:5] + [blocos[8]])
        self.mensagem_nova(doc, "2026-12-10-c41e7a92", 9, "2026-12-10 15:30 -03:00", citado)
        saida = self.retomar().splitlines()
        self.assertEqual(saida[0], PT["retomar_mais_recente"].format(codigo=VACANCIA, ferramenta="Claude Code",
                                                                    hora="2026-12-10 15:30 -03:00"), "R61: citação")
        self.assertIn(PT["retomar_atrasada"].format(coberta="M8-c41e7a92", codigo=VACANCIA), saida, "R61: citação")
        longa = "Tabela colada pelo usuário, com a ABL de cada loja. " * 3000 + citado
        self.mensagem_nova(doc, "2026-12-10-c41e7a92", 10, "2026-12-10 16:00 -03:00", longa)
        saida = self.retomar().splitlines()
        self.assertEqual(saida[0], PT["retomar_mais_recente"].format(codigo=VACANCIA, ferramenta="Claude Code",
                                                                    hora="2026-12-10 16:00 -03:00"), "R61: longa")

    def test_R61_origens_do_fim_dos_paragrafos(self):
        """T61: as origens saem do fim de cada parágrafo, também com ponto depois, com faixa escrita em inglês ou com
        itens na lista."""
        doc = self.copia()
        d7 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d7"]
        texto = le(d7).replace("fecha a seção 4. (M6-c41e7a92 a M8-c41e7a92)",
                               "fecha a seção 4 (M6-c41e7a92 to M8-c41e7a92).\n\nA loja 12 segue em obra. "
                               "(M3-c41e7a92, PD1-c41e7a92)")
        self.assertNotEqual(texto, le(d7))
        d7.write_text(texto, encoding="utf-8")
        saida = self.retomar().splitlines()
        self.assertIn(PT["retomar_proximo"] + PROXIMO_DA_VACANCIA + " A loja 12 segue em obra.", saida, "R61")

    def test_R61_documento_ilegivel(self):
        """T61, caso de borda: um documento da pasta não é texto UTF-8, ou o documento 2 não existe. O comando mostra o
        que consegue ler e não sai com erro. Sem as mensagens do documento 2, a documentação não conta como em dia."""
        doc = self.copia()
        (doc / PT["conversas"] / "2026-12-08-5b80d3f1" / PT["d2"]).unlink()
        saida = self.retomar("--conversa", INADIMPLENCIA).splitlines()
        self.assertEqual(saida[0], PT["retomar_indicada"].format(codigo=INADIMPLENCIA, ferramenta="Codex",
                                                                hora="2026-12-08"), "R61")
        self.assertIn(PT["retomar_atrasada"].format(coberta="M8-5b80d3f1", codigo=INADIMPLENCIA), saida, "R61")
        for nome in (PT["d7"], PT["d3"]):
            caminho = doc / PT["conversas"] / "2026-12-04-e2f9a6b4" / nome
            caminho.write_bytes(caminho.read_bytes() + b"\xff\xfe")
        saida = self.retomar().splitlines()
        self.assertEqual(saida[:6], SAIDA_PADRAO.splitlines()[:6], "R61")
        self.assertTrue([l for l in saida if l.startswith("- e2f9a6b4 (Antigravity), 2026-12-04")], "R61")

    def test_R61_documento_2_com_fim_de_linha_do_windows(self):
        """T61, caso de borda: o documento 2 foi convertido para fim de linha `\\r\\n`. A última mensagem é a mesma que a
        leitura do documento 2 acha."""
        doc = self.copia()
        d2 = doc / PT["conversas"] / "2026-12-10-c41e7a92" / PT["d2"]
        d2.write_bytes(d2.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.retomar(), SAIDA_PADRAO, "R61")
