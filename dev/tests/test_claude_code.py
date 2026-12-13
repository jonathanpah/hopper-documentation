"""Testes do executor do adaptador do Claude Code (U3). Usam o caso B1 de S1 e os moldes de saída do redator de
`dev/aceite/casos/`. Só biblioteca padrão, Python 3.9."""
import json
import re
import unittest

from carregar import CASOS, CLAUDE, IDIOMA, N

S1 = CASOS / "b1" / "s1"
CONVERSA = "3f9c2a71-5b8e-4d0a-9c61-2e7f4b1a8d05"


class Contexto:
    autor = "Claude"
    historico = str(S1 / "historico.jsonl")


def registros(caminho):
    return [json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines() if l.strip()]


class Volume(unittest.TestCase):
    def test_exemplo_calculado_a_mao_do_caso_b6(self):
        """B6: o caso B1 de S1 tem 600 caracteres e 1 imagem, 5.273 tokens com o divisor 2,2."""
        leitura = CLAUDE.ler({"historico": str(S1 / "historico.jsonl")}, 0, {})
        self.assertEqual((leitura["caracteres"], leitura["imagens"]), (600, 1))
        c = N.Contagem()
        c.caracteres, c.imagens = leitura["caracteres"], leitura["imagens"]
        self.assertEqual(c.tokens(2.2), 5273)
        self.assertEqual(leitura["pedidos"], [])

    def test_caso_de_volume_capturado(self):
        """B6 e R17: o caso de volume de S1 tem o volume do `caso.json` e o pedido da mensagem 5."""
        caso = json.loads((CASOS / "b1" / "s1-volume" / "caso.json").read_text(encoding="utf-8"))
        leitura = CLAUDE.ler({"historico": str(CASOS / "b1" / "s1-volume" / "historico.jsonl")}, 0, {})
        self.assertEqual((leitura["caracteres"], leitura["imagens"]),
                         (caso["volume"]["caracteres"], caso["volume"]["imagens"]))
        self.assertEqual(leitura["pedidos"], [""])

    def test_formato_alterado(self):
        """R27: um registro sem `type` no começo da leitura é formato não reconhecido."""
        caminho = N.dados() / "alterado.jsonl"
        caminho.write_text(json.dumps({"x_type": "user"}) + "\n", encoding="utf-8")
        with self.assertRaises(N.FormatoNaoReconhecido):
            CLAUDE.ler({"historico": str(caminho)}, 0, {})
        with self.assertRaises(N.HistoricoNaoEncontrado):
            CLAUDE.ler({"historico": str(caminho) + ".nao-existe"}, 0, {})


class Copia(unittest.TestCase):
    def test_corpo_do_documento_2_do_caso_b1(self):
        """R21 a R25: as mensagens do caso B1 de S1 formam o corpo esperado do documento 2, com a hora em UTC."""
        mensagens = CLAUDE.mensagens_da_copia(CLAUDE.registros_da_copia(Contexto()), Contexto())
        texto = ""
        for n, m in enumerate(mensagens, 1):
            texto = N.acrescentar_bloco(texto, N.bloco_de_mensagem(n, "3f9c2a71", m))
        esperado = (S1 / ("esperado-%s.md" % IDIOMA)).read_text(encoding="utf-8")
        if N.hora_local("2026-03-14T15:00:00Z").utcoffset().total_seconds() == 0:
            self.assertEqual(texto.strip(), esperado.strip())
        else:
            normal = re.compile(r"^(## M\d+-\w+) · [^·]+ · ", re.M)
            self.assertEqual(normal.sub(r"\1 · ", texto.strip()), normal.sub(r"\1 · ", esperado.strip()))

    def test_registro_repetido_entra_1_vez(self):
        """R26: o mesmo uuid gravado 2 vezes entra 1 vez."""
        caminho = N.dados() / "repetido.jsonl"
        linha = {"type": "user", "uuid": "u1", "timestamp": "2026-03-14T15:00:00Z",
                 "message": {"role": "user", "content": "Decisão anterior."}}
        caminho.write_text("\n".join(json.dumps(r) for r in (linha, linha)) + "\n", encoding="utf-8")

        class Ctx(Contexto):
            historico = str(caminho)
        mensagens = CLAUDE.mensagens_da_copia(CLAUDE.registros_da_copia(Ctx()), Ctx())
        self.assertEqual(len(mensagens), 1)

    def test_alvo_das_ferramentas_de_busca(self):
        """R22: Glob e Grep trazem o alvo em `path`, e algumas ferramentas em `Path`."""
        self.assertEqual(N.alvo_da_ferramenta({"path": "/p/src"}), "/p/src")
        self.assertEqual(N.alvo_da_ferramenta({"Path": "/p/doc"}), "/p/doc")
        self.assertEqual(N.alvo_da_ferramenta({"file_path": "/p/a.py", "path": "/p"}), "/p/a.py")

    def test_pedido_recusado_nao_conta(self):
        """R17: a chamada recusada pelo usuário não conta como pedido."""
        caminho = N.dados() / "recusado.jsonl"
        comando = 'python3 "/x/scripts/hopper_documentation.py" pedido'
        linhas = [{"type": "assistant", "uuid": "a", "message": {"content": [
                      {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": comando}}]}},
                  {"type": "user", "uuid": "r", "message": {"content": [
                      {"type": "tool_result", "tool_use_id": "t1", "is_error": True,
                       "content": "The user doesn't want to proceed with this tool use."}]}}]
        caminho.write_text("\n".join(json.dumps(r) for r in linhas) + "\n", encoding="utf-8")
        self.assertEqual(CLAUDE.ler({"historico": str(caminho)}, 0, {})["pedidos"], [])


class Redator(unittest.TestCase):
    def envelope(self, nome, **campos):
        texto = (CASOS / "redator" / "envelopes" / nome).read_text(encoding="utf-8")
        valor = json.loads(texto)
        saida = json.dumps(valor["saida_padrao"], ensure_ascii=False)
        for chave, novo in campos.items():
            saida = saida.replace(json.dumps(chave), json.dumps(novo))
        return valor.get("codigo_de_saida", 0), saida

    def test_saida_valida(self):
        """R32: o objeto vem de `structured_output` e os tokens por modelo de `modelUsage`."""
        objeto = {"nada_relevante": True}
        codigo, saida = self.envelope("anthropic.json", **{"{{OBJETO}}": objeto, "{{TOKENS}}": 100})
        saida = saida.replace("{{MODELO}}", N.REDATORES["claude"]["modelo"])
        resposta, modelos, tentativas = CLAUDE.interpretar_saida(codigo, saida, "", "", N.REDATORES["claude"]["modelo"])
        self.assertEqual(resposta, objeto)
        self.assertEqual(modelos, {N.REDATORES["claude"]["modelo"]: 100})
        # Modelo informado em `modelUsage` sem `outputTokens`: tokens `None`, não o texto de modelo não informado.
        envelope = json.loads(saida)
        envelope["modelUsage"] = {N.REDATORES["claude"]["modelo"]: {"inputTokens": 3}}
        self.assertEqual(CLAUDE.interpretar_saida(codigo, json.dumps(envelope), "", "", N.REDATORES["claude"]["modelo"])[1],
                         {N.REDATORES["claude"]["modelo"]: None})

    def test_u2028_no_texto_nao_parte_a_saida(self):
        """R30: U+2028 cru dentro de um texto do JSON não parte a saída, mesmo com outra linha antes dela, e a resposta
        válida vale."""
        objeto = {"nada_relevante": True, "t": "x\u2028y"}
        codigo, saida = self.envelope("anthropic.json", **{"{{OBJETO}}": objeto, "{{TOKENS}}": 100})
        saida = "aviso\n" + saida.replace("{{MODELO}}", N.REDATORES["claude"]["modelo"]).replace("\\u2028", "\u2028")
        self.assertIn("\u2028", saida)
        self.assertEqual(CLAUDE.interpretar_saida(codigo, saida, "", "", N.REDATORES["claude"]["modelo"])[0], objeto)

    def test_erro_de_login(self):
        """R44: sem login, a falha traz o texto do erro da ferramenta."""
        codigo, saida = self.envelope("anthropic-erro-login.json")
        with self.assertRaises(N.Falha) as erro:
            CLAUDE.interpretar_saida(codigo, saida, "", "", N.REDATORES["claude"]["modelo"])
        self.assertIn("Not logged in · Please run /login", str(erro.exception))

    def test_ambiente_e_comando(self):
        """Anexo D: só as variáveis de login e de pasta de configuração começadas por CLAUDE chegam ao redator."""
        herdado = {nome: "x" for nome in CLAUDE.VARIAVEIS_QUE_FICAM}
        herdado.update({"CLAUDECODE": "1", "CLAUDE_PROJECT_DIR": "c", "ANTHROPIC_MODEL": "m", "HOME": "/c"})
        ambiente = CLAUDE.ambiente_do_redator(herdado)
        self.assertEqual(sorted(CLAUDE.VARIAVEIS_QUE_FICAM), ["CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR"])
        self.assertEqual(sorted(ambiente), sorted(list(CLAUDE.VARIAVEIS_QUE_FICAM) + ["HOME"]
                                                  + list(CLAUDE.VARIAVEIS_LIGADAS)))
        argv = CLAUDE.comando_do_redator("/bin/claude", "m", "high", "instrução", {"type": "object"}, "/tmp/x", "/tmp/y")
        self.assertEqual(argv[1], "-p")
        self.assertEqual(argv[argv.index("--tools") + 1], "")


if __name__ == "__main__":
    unittest.main()
