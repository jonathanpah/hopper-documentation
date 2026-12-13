"""Testes de aceite T16, T17 e T60 (pedido do usuário). Critério congelado de U2 (SPEC.md, 5.3), com T60 da marca
criterios-v3.0.0-8."""
import time
import unittest

from apoio import (TEXTO, CasoDeAceite, casos_b1, comando_do_pedido, inventario, le, registros_de_pedido, usuario)


class Pedido(CasoDeAceite):
    def rodadas_de(self, conversa, amb=None, etapa="escrita"):
        return [l for l in (amb or self.amb).rodadas() if l.get("conversa") == conversa and l.get("etapa") == etapa]

    def test_R16_comando_pedido(self):
        """T16: o comando imprime 1 linha com o texto fixo do Anexo E, termina em até 1 segundo, não grava nenhum
        arquivo e não chama IA. Com `--conversa` e um código que não acha conversa, a linha é o motivo da busca (R60)."""
        antes = inventario(self.amb.raiz)
        busca = TEXTO["busca_nenhuma"].format(codigo="4e5f6a7b")
        for argumentos, linha in ((("pedido",), TEXTO["pedido"]),
                                  (("pedido", "--conversa", "4e5f6a7b"), busca[0].upper() + busca[1:] + ".")):
            inicio = time.monotonic()
            r = self.amb.roda(*argumentos)
            duracao = time.monotonic() - inicio
            self.sucesso(r, "R16")
            self.assertEqual(r.stdout, linha + "\n", "R16")
            self.assertLessEqual(duracao, 1.0, "R16: duração em segundos")
        self.assertEqual(inventario(self.amb.raiz), antes, "R16: o comando gravou arquivos")
        self.assertEqual(self.amb.chamadas(), [], "R16")

    def com_pedido(self, amb, c, aspas, recusado=False, ident="pedido"):
        """Acrescenta ao histórico da conversa 1 chamada de comando com o pedido (C09)."""
        registros = registros_de_pedido(c, ident, comando_do_pedido(amb, aspas), recusado)
        if c.superficie == "claude-code":
            amb.acrescenta_claude(c.conversa, registros)
        else:
            amb.acrescenta_rollout(c.rollout, registros)
            amb.acrescenta_turno_codex(c.conversa, {
                "id": "turno-" + ident, "status": "completed", "startedAt": 1773502200, "items": [
                    {"id": ident + "-c", "type": "commandExecution", "command": comando_do_pedido(amb, aspas),
                     "aggregatedOutput": TEXTO["pedido"], "exitCode": 1 if recusado else 0,
                     "status": "declined" if recusado else "completed"}]})

    def test_R17_pedido_faz_a_rodada_sem_esperar_o_limite(self):
        """T17: com os casos B1 de S1 e S2 acrescidos de 1 pedido com o caminho entre aspas ou sem aspas, a verificação
        do mesmo turno faz a rodada da conversa com o limite padrão. Nos casos capturados de S3 a S5, a mensagem 5
        traz o pedido entre aspas, e `sem_aspas` traz o mesmo histórico sem as aspas."""
        for nome in casos_b1():
            for aspas in (True, False):
                with self.subTest(caso=nome, aspas=aspas):
                    amb = self.novo_ambiente()
                    c = amb.instala(nome)
                    if c.superficie in ("claude-code", "codex"):
                        self.com_pedido(amb, c, aspas)
                    elif not aspas:
                        if not c.caso.get("sem_aspas"):
                            self.fail("R17: caso %s sem a variante sem aspas" % nome)
                        amb.grava_texto(c.historico, le(c.caso["pasta"] / c.caso["sem_aspas"])) \
                            if not str(c.historico).endswith(".sqlite") else \
                            amb.grava_binario(c.historico, (c.caso["pasta"] / c.caso["sem_aspas"]).read_bytes())
                    self.sucesso(amb.verificar(c.entrada(), respostas=[amb.neutra()]), "R17")
                    linhas = [l for l in amb.verificacoes() if l.get("tipo") == "verificacao"]
                    self.assertTrue(linhas and linhas[-1].get("pedido") is True, "R17: pedido não reconhecido")
                    self.assertEqual(linhas[-1].get("rodada"), "pedido", "R17")
                    escrita = self.rodadas_de(c.conversa, amb)
                    self.assertTrue(escrita and escrita[-1].get("acionamento") == "pedido", "R17: rodada do pedido")
                    self.assertEqual(escrita[-1].get("resultado"), TEXTO["res_concluida"], "R17")
                    self.assertEqual(escrita[-1].get("ferramenta"), c.ferramenta, "R17")

    def test_R17_pedido_recusado_nao_conta(self):
        """T17, caso de borda: a chamada recusada pelo usuário, com a recusa no histórico, não conta como pedido. O
        texto da recusa é o que o Claude Code grava; os demais históricos não têm recusa registrada nos casos."""
        for nome in ("s1",):
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                self.com_pedido(amb, c, True, recusado=True)
                self.sucesso(amb.verificar(c.entrada(), respostas=[amb.neutra()]), "R17")
                linhas = [l for l in amb.verificacoes() if l.get("tipo") == "verificacao"]
                self.assertTrue(linhas, "R17: nenhuma linha de verificação")
                self.assertFalse(linhas[-1].get("pedido"), "R17: o pedido recusado contou")
                self.assertEqual(self.rodadas_de(c.conversa, amb), [], "R17")
                self.assertEqual(amb.chamadas(), [], "R17")

    def test_R17_pedido_de_outra_conversa(self):
        """T17: `--conversa <código>` faz a rodada da conversa indicada, de outra ferramenta, com o redator do
        fabricante dela. Um código sem conversa e um código com 2 conversas geram 1 linha de etapa `busca` com
        resultado `falhou` e o motivo fixo, e nada mais."""
        codex = self.amb.instala("s2")
        self.sucesso(self.amb.verificar(codex.entrada()), "R17")
        r, pedinte = self.amb.pedido_de_outra_conversa(codex.codigo)
        self.sucesso(r, "R17")
        escrita = self.rodadas_de(codex.conversa)
        self.assertTrue(escrita and escrita[-1].get("acionamento") == "pedido", "R17: rodada da conversa indicada")
        self.assertEqual(escrita[-1].get("ferramenta"), "Codex", "R17")
        chamadas = self.amb.chamadas()
        self.assertTrue(chamadas and chamadas[-1]["ferramenta"] == "codex", "R17: redator do fabricante da conversa")
        self.assertEqual(self.rodadas_de(pedinte.conversa), [], "R17: rodada da conversa que pediu")
        self.assertTrue(codex.d(2).is_file(), "R17")
        antes = len(self.amb.rodadas())
        r, pedinte = self.amb.pedido_de_outra_conversa("00000000")
        self.assertNotEqual(r.returncode, 2, "R17")
        # A conversa que pede ganha a própria cópia de R58, que fica fora desta conferência.
        novas = [l for l in self.amb.rodadas()[antes:] if l.get("conversa") != pedinte.conversa]
        self.assertEqual([(l.get("etapa"), l.get("resultado"), l.get("motivo"), l.get("conversa")) for l in novas],
                         [("busca", TEXTO["res_falhou"], TEXTO["busca_nenhuma"].format(codigo="00000000"), "00000000")],
                         "R17: busca sem conversa")
        outro = "3f9c2a71-abcd-4000-8000-000000000002"
        c1 = self.amb.instala("s1")
        self.amb.verificar(c1.entrada())
        c2 = self.amb.conversa_claude(outro, [usuario("o1", "Outra pasta, mesmo código.", "2026-03-15T10:00:00.000Z")],
                                      pasta_do_projeto=self.amb.raiz / "terceiro-projeto")
        self.amb.verificar(c2.entrada())
        antes = len(self.amb.rodadas())
        r, pedinte = self.amb.pedido_de_outra_conversa("3f9c2a71")
        self.assertNotEqual(r.returncode, 2, "R17")
        novas = [l for l in self.amb.rodadas()[antes:] if l.get("conversa") != pedinte.conversa]
        self.assertEqual([(l.get("etapa"), l.get("resultado"), l.get("motivo")) for l in novas],
                         [("busca", TEXTO["res_falhou"], TEXTO["busca_mais_de_uma"].format(codigo="3f9c2a71"))],
                         "R17: busca com 2 conversas")

    def test_R17_pedido_de_conversa_sem_historico_e_sem_trecho_novo(self):
        """T17, casos de borda: o pedido de uma conversa já documentada e sem trecho novo grava `nada novo`, e o de
        uma conversa cujo histórico não existe mais falha com `histórico não encontrado`."""
        c = self.amb.instala("s1")
        self.sucesso(self.amb.rodada(c), "R17")
        self.amb.configura()
        documentos = {n: c.d(n).read_bytes() for n in (2, 3, 7) if c.d(n).is_file()}
        r, _ = self.amb.pedido_de_outra_conversa(c.codigo)
        self.assertNotEqual(r.returncode, 2, "R17")
        ultima = self.rodadas_de(c.conversa)
        self.assertTrue(ultima and ultima[-1].get("resultado") == TEXTO["res_nada_novo"], "R17: pedido sem trecho novo")
        self.assertEqual({n: c.d(n).read_bytes() for n in documentos}, documentos, "R17")
        c.historico.unlink()
        r, _ = self.amb.pedido_de_outra_conversa(c.codigo)
        self.assertNotEqual(r.returncode, 2, "R17")
        falhas = [l for l in self.amb.rodadas() if l.get("conversa") == c.conversa
                  and l.get("resultado") == TEXTO["res_falhou"]]
        self.assertTrue(falhas and "histórico não encontrado" in falhas[-1].get("motivo", "")
                        or falhas and "history not found" in falhas[-1].get("motivo", ""),
                        "R17: conversa sem histórico")
        self.assertEqual({n: c.d(n).read_bytes() for n in documentos}, documentos, "R17")

    def test_R60_pedido_de_outra_conversa_responde_depois_da_rodada(self):
        """T60: com o código de outra conversa, de outra ferramenta, o comando `pedido` faz a rodada com o redator do
        fabricante dela e só responde no fim, com o caminho do documento 7. A verificação do fim do turno repete o
        pedido e grava `nada novo`, sem chamar o redator de novo."""
        codex = self.amb.instala("s2")
        self.sucesso(self.amb.verificar(codex.entrada()), "R60")
        self.assertEqual(self.amb.chamadas(), [], "R60: a 1ª verificação chamou o redator")
        r = self.amb.pedido_sincrono(codex.codigo)
        self.sucesso(r, "R60")
        self.assertTrue(codex.d(7).is_file(), "R60: o comando respondeu antes do documento 7")
        self.assertEqual(r.stdout, TEXTO["pedido_documentada"].format(codigo=codex.codigo, caminho=codex.d(7)) + "\n",
                         "R60: linha do comando")
        escrita = self.rodadas_de(codex.conversa)
        self.assertEqual([(l.get("acionamento"), l.get("resultado")) for l in escrita],
                         [("pedido", TEXTO["res_concluida"])], "R60: rodada do comando")
        chamadas = self.amb.chamadas()
        self.assertEqual([c["ferramenta"] for c in chamadas], ["codex"], "R60: redator do fabricante da conversa")
        documentos = {n: codex.d(n).read_bytes() for n in (2, 3, 7)}
        r, _ = self.amb.pedido_de_outra_conversa(codex.codigo)
        self.sucesso(r, "R60")
        self.assertEqual(len(self.amb.chamadas()), 1, "R60: a verificação do fim do turno chamou o redator de novo")
        self.assertEqual(self.rodadas_de(codex.conversa)[-1].get("resultado"), TEXTO["res_nada_novo"], "R60")
        self.assertEqual({n: codex.d(n).read_bytes() for n in documentos}, documentos, "R60: documentos mudaram")

    def test_R60_rodada_que_falha_diz_o_motivo_e_volta_no_fim_do_turno(self):
        """T60: quando a rodada do comando falha, a linha traz o motivo e avisa que a documentação roda de novo no fim
        da resposta. A verificação do fim do turno faz a rodada (R17)."""
        c = self.amb.instala("s1")
        self.sucesso(self.amb.verificar(c.entrada()), "R60")
        falha = self.amb.resposta("falha")
        r = self.amb.pedido_sincrono(c.codigo, respostas=[falha, falha])
        self.sucesso(r, "R60")
        falhas = [l for l in self.amb.rodadas() if l.get("conversa") == c.conversa
                  and l.get("resultado") == TEXTO["res_falhou"]]
        self.assertTrue(falhas, "R60: a falha não ficou no registro de rodadas")
        self.assertEqual(r.stdout, TEXTO["pedido_falhou"].format(codigo=c.codigo, motivo=falhas[-1].get("motivo"))
                         + "\n", "R60: linha do comando com falha")
        r, _ = self.amb.pedido_de_outra_conversa(c.codigo)
        self.sucesso(r, "R60")
        escrita = self.rodadas_de(c.conversa)
        self.assertEqual(escrita[-1].get("resultado"), TEXTO["res_concluida"], "R60: a rodada não voltou")
        self.assertTrue(c.d(7).is_file(), "R60")


if __name__ == "__main__":
    unittest.main()
