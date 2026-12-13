"""Testes de aceite T01 a T04, T19, T48 e T50 (estrutura, skill, idioma e pacote). Critério congelado de U2 (SPEC.md, 5.1,
5.3 e 5.6)."""
import os
import re
import unittest

from apoio import (CASOS, IDIOMA, PACOTE, RAIZ, SKILL, TEXTO, AMBIENTE_U1, CasoDeAceite, caso, casos_b1,
                   copiar_pasta, grava_json, inventario, itens, json_de, le, registros_de, sha256, usuario)

SECOES_DA_SKILL = ["What the skill produces", "How the skill runs"]
DESCRICAO_DA_SKILL = (
    "Documents the current conversation in 7 documents (index, full conversation, simplified conversation, "
    "decisions, implemented functions, pending items and handoff) in the project's docs-by-hopper-documentation "
    "folder, in Claude Code, Codex, Grok Build and Antigravity, and shows where earlier work stopped. The plugin "
    "already copies every conversation and writes the other documents by itself when the conversation grows or "
    "stops, so use this skill only when the user explicitly asks, in any "
    "language, to document or record this conversation or session, save progress, write a handoff or save what is "
    "needed to continue in a new session, as in \"documente a conversa\" or \"faça o handoff\", or asks to continue "
    "or resume work from an earlier conversation or session, as in \"vamos continuar\" or \"onde paramos?\". Do not "
    "use when the message only mentions, discusses or tests documentation, states a decision, asks to document code, "
    "asks to go on with a task already in progress in this conversation, or asks to explain, review or edit this "
    "skill. When in doubt, do not use it.")
NOMES = {"pt-br": ("1-indice.md", "4-decisoes.md", "conversas"), "en": ("1-index.md", "4-decisions.md", "conversations")}
SEM_ROOT = os.name == "posix" and os.geteuid() == 0


class Estrutura(CasoDeAceite):
    def arvore(self, amb=None):
        amb = amb or self.amb
        return sorted(str(p.relative_to(amb.doc)) for p in amb.doc.rglob("*") if p.is_file())

    def test_R01_primeira_rodada_cria_a_pasta_de_documentacao(self):
        """T01: em pasta vazia, 1 rodada cria os documentos 1, 4, 5 e 6, a subpasta de conversas e a pasta da conversa
        com os documentos 2, 3 e 7, na árvore do Anexo E."""
        c = self.amb.instala("s1")
        self.sucesso(self.amb.rodada(c, respostas=[self.amb.resposta("respostas/s1-rodada-b1")]), "R01")
        conversa = TEXTO["conversas"] + "/" + c.data + "-" + c.codigo + "/"
        self.assertEqual(self.arvore(), sorted([TEXTO["d1"], TEXTO["d4"], TEXTO["d5"], TEXTO["d6"], conversa + TEXTO["d2"],
                                                conversa + TEXTO["d3"], conversa + TEXTO["d7"]]), "R01")
        for n in (1, 4, 5, 6):
            self.assertTrue(le(self.amb.d(n)).startswith("# " + TEXTO["titulo_d" + str(n)] + "\n"), "R01: título " + str(n))

    @unittest.skipIf(SEM_ROOT, "o usuário root grava em pasta sem permissão de gravação")
    def test_R01_pasta_do_projeto_sem_gravacao(self):
        """T01, caso de borda: a rodada falha com o motivo, nada é gravado na pasta do projeto, e a falha fica só no
        registro de rodadas."""
        c = self.amb.instala("s1")
        self.amb.projeto.chmod(0o555)
        try:
            r = self.amb.rodada(c)
        finally:
            self.amb.projeto.chmod(0o755)
        self.assertNotEqual(r.returncode, 2, "R01")
        self.assertEqual(sorted(os.listdir(str(self.amb.projeto))), [], "R01: a rodada gravou na pasta do projeto")
        falhas = [x for x in self.amb.rodadas() if x.get("resultado") == TEXTO["res_falhou"]]
        self.assertTrue(falhas and all(x.get("motivo") for x in falhas), "R01: falha sem motivo no registro de rodadas")

    def test_R02_pasta_da_conversa_e_documentos_3_e_7(self):
        """T02: a pasta da conversa tem a data da 1ª mensagem e o documento 2. Os documentos 3 e 7 só entram com uma
        rodada com trecho novo escrita pelo redator."""
        c = self.amb.instala("s1")
        r = self.amb.rodada(c, respostas=[self.amb.resposta("falha")])
        self.assertNotEqual(r.returncode, 2, "R02")
        self.assertTrue(c.pasta().is_dir(), "R02: " + repr(self.arvore()))
        self.assertTrue(c.d(2).is_file(), "R02: documento 2 ausente depois da cópia")
        self.assertFalse(c.d(3).exists(), "R02: documento 3 sem rodada escrita")
        self.assertFalse(c.d(7).exists(), "R02: documento 7 sem rodada escrita")
        amb = self.novo_ambiente()
        c = amb.instala("s1")
        self.sucesso(amb.rodada(c, respostas=[amb.resposta("respostas/s1-rodada-b1")]), "R02")
        for n in (2, 3, 7):
            self.assertTrue(c.d(n).is_file(), "R02: documento %d ausente" % n)

    def test_R02_data_da_primeira_mensagem_perto_da_meia_noite_e_no_fuso_da_maquina(self):
        """T02, casos de borda: a data da pasta é a da 1ª mensagem, no fuso da máquina, e não a da rodada."""
        sessao = "aaaa1111-0000-4000-8000-000000000001"
        c = self.amb.conversa_claude(sessao, [usuario("n1", "Mensagem perto da meia-noite.", "2026-03-14T23:59:30.000Z"),
                                              usuario("n2", "Mensagem do dia seguinte.", "2026-03-15T00:00:30.000Z")])
        self.amb.rodada(c)
        self.assertTrue((self.amb.doc / TEXTO["conversas"] / "2026-03-14-aaaa1111" / TEXTO["d2"]).is_file(),
                        "R02: " + repr(self.arvore()))
        self.assertFalse((self.amb.doc / TEXTO["conversas"] / "2026-03-15-aaaa1111").exists(), "R02")
        amb = self.novo_ambiente()
        sessao = "aaaa2222-0000-4000-8000-000000000002"
        c = amb.conversa_claude(sessao, [usuario("tz1", "Conversa no fuso local.", "2026-03-15T01:00:00.000Z")])
        amb.rodada(c, extra={"TZ": "America/Sao_Paulo"})
        pasta = amb.doc / TEXTO["conversas"] / "2026-03-14-aaaa2222"
        self.assertTrue((pasta / TEXTO["d2"]).is_file(), "R02: " + repr(self.arvore(amb)))
        self.assertIn("2026-03-14 22:00 -03:00", le(pasta / TEXTO["d2"]), "R02: hora no fuso da máquina")

    def test_R02_colisao_de_codigo_usa_12_caracteres(self):
        """T02, caso de borda: 2 conversas da mesma pasta com o mesmo código de 8 caracteres. A mais nova usa 12
        caracteres hexadecimais (C05), e o fato entra em `observacoes` no registro de rodadas."""
        c = self.amb.instala("s1")
        self.amb.rodada(c)
        self.assertTrue(c.d(2).is_file(), "R02")
        outra = "3f9c2a71-abcd-4000-8000-000000000001"
        nova = self.amb.conversa_claude(outra, [usuario("col1", "Outra conversa com o mesmo início.",
                                                        "2026-03-15T10:00:00.000Z")], data="2026-03-15")
        self.amb.rodada(nova)
        pasta = self.amb.doc / TEXTO["conversas"] / "2026-03-15-3f9c2a71abcd"
        self.assertTrue((pasta / TEXTO["d2"]).is_file(), "R02: " + repr(self.arvore()))
        self.assertIn("M1-3f9c2a71abcd", le(pasta / TEXTO["d2"]), "R02: identificador da mensagem com 12 caracteres")
        self.assertTrue(any(x.get("conversa") == outra and x.get("observacoes") for x in self.amb.rodadas()),
                        "R02: colisão sem registro em observacoes")

    def test_R03_grava_so_na_pasta_de_documentacao_e_na_pasta_de_dados(self):
        """T03: 1 rodada inteira de cada adaptador, com redator simulado. Nenhum arquivo é criado ou alterado fora da
        pasta de documentação e da pasta de dados. O registro do redator simulado faz o papel da pasta de configuração
        da ferramenta."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                (amb.projeto / "fonte.txt").write_text("conteúdo do projeto\n", encoding="utf-8")
                fora = [amb.doc, amb.dados, amb.registro_simulado, amb.respostas]
                amb.limite_baixo(1)
                neutra = amb.neutra()
                antes = inventario(amb.raiz, fora)
                r = amb.verificar(c.entrada(), respostas=[neutra])
                self.sucesso(r, "R03")
                self.rodada_concluida("R03", amb, c)
                depois = inventario(amb.raiz, fora)
                mudou = sorted(k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k))
                self.assertEqual(mudou, [], "R03: arquivos criados ou alterados fora das 2 pastas")

    def test_R04_pasta_da_versao_2(self):
        """T04, caso B3: a rodada continua o documento 2 pela âncora, numera a decisão nova como D2, mantém os arquivos
        do formato antigo e a pasta do openai, e o documento 1 lista as 2 conversas."""
        b3 = json_de(CASOS / "b3" / "caso.json")
        copiar_pasta(CASOS / "b3" / IDIOMA / "projeto", self.amb.projeto)
        protegidos = [self.amb.projeto / a for a in b3["antigos"]]
        openai = self.amb.projeto / b3["pasta_openai"]
        antes_protegidos = {str(p): sha256(p) for p in protegidos}
        antes_openai = inventario(openai)
        c = self.amb.instala("s1")
        self.amb.acrescenta_claude(c.conversa, registros_de(CASOS / "b1" / "s1" / caso("s1")["segunda_rodada"]))
        d2_antes = c.d(2).read_bytes()
        self.sucesso(self.amb.rodada(c, respostas=[self.amb.resposta(b3["resposta"])]), "R04")
        d2 = c.d(2).read_bytes()
        self.assertTrue(d2.startswith(d2_antes), "R04: o documento 2 da versão 2.x mudou")
        novo = d2[len(d2_antes):].decode("utf-8")
        self.assertEqual(novo.strip() + "\n", le(CASOS / "b1" / "s1" / ("esperado-m7-" + IDIOMA + ".md")).lstrip("\n"),
                         "R04: o documento 2 deve receber só as mensagens depois da âncora")
        decisoes = [i["id"] for i in itens(le(self.amb.d(4)))]
        self.assertIn("D2-" + c.codigo, decisoes, "R04: a decisão nova continua a numeração")
        self.assertEqual(decisoes.count("D1-" + c.codigo), 1, "R04")
        self.assertIn("D1-" + b3["codigo_codex"], decisoes, "R04: itens da outra conversa")
        self.assertEqual({str(p): sha256(p) for p in protegidos}, antes_protegidos, "R04: formato antigo alterado")
        self.assertEqual(inventario(openai), antes_openai, "R04: docs-by-hopper-documentation-openai alterada")
        indice = le(self.amb.d(1))
        for arquivo in b3["antigos"]:
            self.assertNotIn(os.path.basename(arquivo), indice, "R04: o documento 1 cita o formato antigo")
        self.assertNotIn(b3["pasta_openai"], indice, "R04")
        linhas = {codigo: linha for linha in indice.splitlines() for codigo in (c.codigo, b3["codigo_codex"])
                  if linha.startswith("| [" + codigo + "]")}
        self.assertEqual(sorted(linhas), sorted([c.codigo, b3["codigo_codex"]]), "R04: conversas do documento 1")
        colunas = [x.strip() for x in linhas[b3["codigo_codex"]].strip("|").split("|")]
        self.assertEqual(colunas[1], TEXTO["nao_informada"], "R04: coluna Ferramenta da conversa sem a linha")
        self.assertEqual(colunas[6].rstrip(".").lower(), b3["assunto_codex"][IDIOMA].lower(),
                         "R04: assunto pelo último bloco do documento 3")
        self.assertEqual([x.strip() for x in linhas[c.codigo].strip("|").split("|")][1], c.ferramenta, "R04")

    def test_R04_conversa_do_codex_documentada_pela_versao_2(self):
        """T04, caso de borda: a conversa do Codex já documentada em docs-by-hopper-documentation-openai/ ganha pasta
        nova em docs-by-hopper-documentation/, copiada desde a 1ª mensagem, e a pasta antiga fica como está."""
        b3 = json_de(CASOS / "b3" / "caso.json")
        copiar_pasta(CASOS / "b3" / IDIOMA / "projeto" / b3["pasta_openai"], self.amb.projeto / b3["pasta_openai"])
        antes = inventario(self.amb.projeto / b3["pasta_openai"])
        c = self.amb.instala("s2")
        self.amb.rodada(c)
        self.assertTrue(c.d(2).is_file(), "R04")
        self.assertIn("## M1-" + c.codigo + " · ", le(c.d(2)), "R04: cópia desde a 1ª mensagem")
        self.assertEqual(inventario(self.amb.projeto / b3["pasta_openai"]), antes, "R04")


def descricao_yaml(cabecalho):
    """Valor de `description` no cabeçalho YAML, em linha simples, entre aspas ou em bloco (`>`, `>-`, `|`)."""
    linhas = cabecalho.splitlines()
    for i, linha in enumerate(linhas):
        m = re.match(r"description:\s*(.*)$", linha)
        if not m:
            continue
        valor = m.group(1).strip()
        if valor in ("", ">", ">-", "|", "|-"):
            partes = []
            for seguinte in linhas[i + 1:]:
                if seguinte[:1] not in (" ", "\t"):
                    break
                partes.append(seguinte.strip())
            return " ".join(partes)
        if len(valor) > 1 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        return valor
    return None


class Skill(unittest.TestCase):
    def test_R19_skill_md_com_as_secoes_e_menos_de_500_linhas(self):
        """T19: as 2 seções de R19, menos de 500 linhas, nome e descrição do Anexo E (C15)."""
        texto = le(SKILL / "SKILL.md")
        self.assertLess(len(texto.splitlines()), 500, "R19")
        for secao in SECOES_DA_SKILL:
            self.assertRegex(texto, r"(?m)^#+ " + re.escape(secao) + r"\s*$", "R19: seção " + secao)
        cabecalho = re.match(r"---\n(.*?)\n---\n", texto, re.S)
        self.assertIsNotNone(cabecalho, "R19: SKILL.md sem cabeçalho")
        self.assertRegex(cabecalho.group(1), r"(?m)^name: hopper-documentation\s*$", "R19")
        self.assertEqual(descricao_yaml(cabecalho.group(1)), DESCRICAO_DA_SKILL, "R19: descrição")


class Idioma(CasoDeAceite):
    def test_R48_idioma_de_config_e_da_pasta_que_ja_existe(self):
        """T48: sem a chave `idioma`, a pasta nova sai em inglês; com `idioma`, no idioma escolhido. Uma pasta que já
        tem documentos mantém o idioma deles quando `idioma` muda, sem criar documentos no outro idioma."""
        for configurado, esperado in ((None, "en"), ("pt-br", "pt-br"), ("en", "en")):
            with self.subTest(idioma=configurado):
                amb = self.novo_ambiente()
                # A rodada regrava config.json a partir de config_padrao, com o limite baixo.
                amb.config_padrao.pop("idioma")
                if configurado:
                    amb.config_padrao["idioma"] = configurado
                neutra = amb.respostas / ("neutra-" + esperado + ".json")
                grava_json(neutra, {"neutra": esperado})
                c = amb.instala("s1")
                self.sucesso(amb.rodada(c, respostas=[neutra]), "R48")
                outro = "pt-br" if esperado == "en" else "en"
                self.assertLessEqual(set(NOMES[esperado]), set(os.listdir(str(amb.doc))), "R48: " + esperado)
                self.assertFalse(set(NOMES[outro]) & set(os.listdir(str(amb.doc))), "R48: documentos nos 2 idiomas")
                amb.config_padrao["idioma"] = outro
                amb.acrescenta_segunda_rodada(c)
                self.sucesso(amb.rodada(c, respostas=[neutra]), "R48")
                self.assertLessEqual(set(NOMES[esperado]), set(os.listdir(str(amb.doc))), "R48")
                self.assertFalse(set(NOMES[outro]) & set(os.listdir(str(amb.doc))), "R48: a pasta trocou de idioma")


class Pacote(unittest.TestCase):
    def test_R50_manifestos_e_catalogos(self):
        """T50: os 4 manifestos do pacote com nome e versão, os arquivos de gatilho que cada um aponta e os 3
        catálogos (Anexo C)."""
        campo_editor = AMBIENTE_U1.get("cursor_plugin_campo_de_gatilho", "hooks")
        for pacote in (PACOTE.name,):
            base = RAIZ / pacote
            manifestos = {}
            for nome in (".claude-plugin", ".codex-plugin", ".cursor-plugin", ".antigravity-plugin"):
                self.assertTrue((base / nome / "plugin.json").is_file(), "R50: " + pacote + "/" + nome + "/plugin.json")
                manifestos[nome] = json_de(base / nome / "plugin.json")
            for nome, m in manifestos.items():
                self.assertEqual(m.get("name"), "hopper-documentation", "R50: " + pacote + "/" + nome)
                self.assertEqual(m.get("version"), "3.3.7", "R50: " + pacote + "/" + nome)
            self.assertEqual(manifestos[".claude-plugin"].get("hooks"), "./hooks/claude-code.json", "R50")
            self.assertNotIn("hooks", manifestos[".codex-plugin"],
                             "R50: o gatilho do Codex fica no hooks.json da conta, e não no plugin (R63)")
            self.assertEqual(manifestos[".codex-plugin"].get("skills"), "./skills/", "R50")
            self.assertEqual(manifestos[".cursor-plugin"].get(campo_editor), "./hooks/grok-build-editor.json", "R50")
            self.assertNotIn("hooks", manifestos[".antigravity-plugin"], "R50: o Antigravity usa o hooks.json da raiz")
            for arquivo in ("hooks.json", "hooks/claude-code.json", "hooks/codex.json", "hooks/grok-build-editor.json"):
                self.assertTrue((base / arquivo).is_file(), "R50: " + pacote + "/" + arquivo)
            for catalogo, destino in ((".agents/plugins/marketplace.json", "./"),
                                      (".claude-plugin/marketplace.json", "./")):
                self.verifica_catalogo(base / catalogo, destino)
        self.verifica_catalogo(RAIZ / ".agents" / "plugins" / "marketplace.json", "./hopper-documentation")

    def verifica_catalogo(self, caminho, destino):
        self.assertTrue(caminho.is_file(), "R50: " + str(caminho.relative_to(RAIZ)))
        valor = json_de(caminho)
        self.assertEqual(valor.get("name"), "hopper-documentation", "R50: " + str(caminho.relative_to(RAIZ)))
        plugins = valor.get("plugins") or []
        self.assertTrue(any(p.get("name") == "hopper-documentation" for p in plugins), "R50")
        fontes = [p.get("source") for p in plugins]
        caminhos = [f if isinstance(f, str) else (f or {}).get("path") for f in fontes]
        normal = destino.rstrip("/") or "."
        self.assertIn(normal, [(x or "").rstrip("/") or "." for x in caminhos],
                      "R50: " + str(caminho.relative_to(RAIZ)) + " deve apontar " + destino)


if __name__ == "__main__":
    unittest.main()
