"""Testes do executor do adaptador do Codex (U5). Conferem o pedido nas formas de chamada do Codex que U1 capturou,
a escolha do leitor, os erros do app-server e a saída do redator. Só biblioteca padrão, Python 3.9."""
import gzip
import json
import tempfile
import unittest
from pathlib import Path

from carregar import CASOS, N

CODEX = N.carregar_adaptador("codex")
PROGRAMA = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"


def pedidos(*itens):
    saida, recusados = [], set()
    for item in itens:
        CODEX.pedidos_do_item(item, saida, recusados)
    return [codigo for chamada, codigo in saida if chamada is None or chamada not in recusados]


def exec_js(codigo, chamada="c1"):
    return {"type": "custom_tool_call", "name": "exec", "call_id": chamada, "input": codigo}


class Pedido(unittest.TestCase):
    def test_exec_com_aspas_escapadas_template_literal_e_js(self):
        """R17 e C09: o pedido no código JavaScript do `exec` conta com aspas duplas escapadas, como o Codex de U1
        grava, e com template literal; a ferramenta `js` também conta pelo código."""
        escapado = exec_js('text(await tools.exec_command({cmd:"python3 \\"%s\\" pedido"}))\n' % PROGRAMA)
        template = exec_js('text(await tools.exec_command({cmd:`python3 "%s" pedido --conversa abc12345`}))\n'
                           % PROGRAMA, "c2")
        js = {"type": "function_call", "name": "js", "call_id": "c3",
              "arguments": json.dumps({"code": 'await tools.exec_command({cmd:"python3 \\"%s\\" pedido"})' % PROGRAMA})}
        comando = {"type": "function_call", "name": "exec_command", "call_id": "c4",
                   "arguments": json.dumps({"cmd": "python3 %s pedido" % PROGRAMA})}
        self.assertEqual(pedidos(escapado), [""])
        self.assertEqual(pedidos(template), ["abc12345"])
        self.assertEqual(pedidos(js), [""])
        self.assertEqual(pedidos(comando), [""])

    def test_chamada_que_nao_e_de_comando_nao_conta(self):
        """R17: só chamada de ferramenta de comando conta; um patch no SKILL.md com o comando não é pedido."""
        patch = {"type": "custom_tool_call", "name": "apply_patch", "call_id": "c1",
                 "input": '*** Update File: SKILL.md\n+python3 "%s" pedido\n' % PROGRAMA}
        plano = {"type": "function_call", "name": "update_plan", "call_id": "c2",
                 "arguments": json.dumps({"explanation": 'python3 "%s" pedido' % PROGRAMA})}
        self.assertEqual(pedidos(patch, plano), [])

    def test_pedido_recusado_no_exec_nao_conta(self):
        """C09: o resultado da mesma chamada com a recusa tira o pedido."""
        chamada = exec_js('text(await tools.exec_command({cmd:"python3 \\"%s\\" pedido"}))' % PROGRAMA)
        recusa = {"type": "custom_tool_call_output", "call_id": "c1", "output": "exec aborted by user"}
        self.assertEqual(pedidos(chamada, recusa), [])

    def test_codigo_fora_da_classe_vai_para_a_busca(self):
        """R17: o valor de --conversa vai inteiro para a busca, e só o fim do código JavaScript fica de fora. Desde a
        3.3.2, o comando é lido como o shell lê: `<código>` sem aspas é um redirecionamento sem alvo, que o shell
        recusa sem rodar nada, e entre aspas é o valor."""
        for codigo in ("ççç12345", "'<código>'", "$CONVERSA", "abc123%"):
            self.assertEqual(N.codigo_do_pedido('python3 "%s" pedido --conversa %s' % (PROGRAMA, codigo)),
                             codigo.strip("'"))
        self.assertIsNone(N.codigo_do_pedido('python3 "%s" pedido --conversa <código>' % PROGRAMA))
        self.assertEqual(N.codigo_do_pedido('{cmd:`python3 "%s" pedido --conversa abc12345`})' % PROGRAMA),
                         "abc12345")


class Leitura(unittest.TestCase):
    def test_arquivo_que_nao_e_jsonl_simples_vai_ao_app_server(self):
        """C13: gzip, zstd e texto que não é JSONL são lidos pelo app-server; o rollout real de U1 fica no JSONL."""
        usados = []
        original = CODEX.ler_pelo_app_server
        CODEX.ler_pelo_app_server = lambda ident, posicao, estado: usados.append(ident["historico"]) or {}
        self.addCleanup(setattr, CODEX, "ler_pelo_app_server", original)
        with tempfile.TemporaryDirectory() as pasta:
            casos = {"gzip": gzip.compress(b'{"type": "session_meta"}\n'), "zstd": CODEX.ZSTD + b"\x00" * 8,
                     "texto": b"linha que nao e json\noutra\n"}
            for nome, dados in casos.items():
                caminho = Path(pasta) / nome
                caminho.write_bytes(dados)
                CODEX.ler({"historico": str(caminho)}, 0, {})
            self.assertEqual([Path(c).name for c in usados], ["gzip", "zstd", "texto"])
            leitura = CODEX.ler({"historico": str(CASOS / "b1" / "s2-volume" / "rollout.jsonl")}, 0, {})
            self.assertEqual(len(usados), 3)
            self.assertGreater(leitura["caracteres"], 0)
            self.assertEqual(leitura["extra"]["leitura_codex"], "jsonl")

    def test_parte_nova_sem_nenhuma_linha_json_nao_e_reconhecida(self):
        """C13: depois de um 1º registro válido, uma parte nova só com linhas que não são JSON para com formato não
        reconhecido, no Codex e no Claude Code, em vez de somar volume 0."""
        claude = N.carregar_adaptador("claude-code")
        with tempfile.TemporaryDirectory() as pasta:
            for adaptador, valido in ((CODEX, '{"type": "session_meta", "payload": {}}\n'),
                                      (claude, '{"type": "user", "uuid": "u1"}\n')):
                caminho = Path(pasta) / "historico.jsonl"
                caminho.write_text(valido + "formato novo 1\nformato novo 2\n", encoding="utf-8")
                with self.assertRaises(N.FormatoNaoReconhecido):
                    adaptador.ler({"historico": str(caminho)}, len(valido.encode("utf-8")), {})
                self.assertEqual(adaptador.ler({"historico": str(caminho)}, 0, {})["linhas"], 3)


class AppServerFalso:
    """App-server que responde `thread/read` e recusa o método seguinte, como um Codex sem os métodos de 0.166."""

    def __init__(self, *_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def chamar(self, metodo, params):
        if metodo == "thread/read":
            return {"thread": {"id": params["threadId"], "historyMode": "paginated"}}
        raise CODEX.ErroRpc(-32601, "method not found", metodo)

    def paginas(self, metodo, params):
        self.chamar(metodo, params)
        yield []


class ErrosDoAppServer(unittest.TestCase):
    def setUp(self):
        originais = (CODEX.AppServer, CODEX.executavel_do_codex)
        CODEX.AppServer = AppServerFalso
        CODEX.executavel_do_codex = lambda config=None: "/bin/true"
        self.addCleanup(setattr, CODEX, "AppServer", originais[0])
        self.addCleanup(setattr, CODEX, "executavel_do_codex", originais[1])

    def test_erro_na_copia_e_no_catalogo_vira_falha_com_motivo(self):
        """R38 e R44: o erro do app-server fora de `thread/read` vira falha da rodada com o motivo da ferramenta, e
        não um erro sem tratamento; na verificação, vira formato não reconhecido."""
        class Ctx:
            config, conversa, codigo = {}, "019b1c2d-3e4f-7a5b-8c6d-7e8f9a0b1c2d", "9a0b1c2d"
            pasta_doc = "/caminho/que/nao/existe"
        with self.assertRaises(N.Falha) as falha:
            CODEX.registros_da_copia(Ctx())
        self.assertEqual(str(falha.exception),
                         N.T["motivo_app_server"].format(metodo="thread/turns/list", mensagem="method not found"))
        with self.assertRaises(N.Falha) as falha:
            CODEX.catalogo("/bin/true", "/tmp", "/tmp", [])
        self.assertTrue(str(falha.exception).startswith(N.T["motivo_catalogo"] + ": "), str(falha.exception))
        with self.assertRaises(N.FormatoNaoReconhecido):
            CODEX.ler_pelo_app_server({"conversa": Ctx.conversa}, 0, {})


class Redator(unittest.TestCase):
    def test_tentativas_de_ferramenta_dos_eventos(self):
        """Anexo E: as tentativas são os itens de ferramenta dos eventos de `--json`, 1 vez por identificador; sem
        o fim do turno nos eventos, o campo fica vazio."""
        eventos = [{"type": "thread.started"}, {"type": "turn.started"},
                   {"type": "item.started", "item": {"id": "item_0", "type": "command_execution"}},
                   {"type": "item.completed", "item": {"id": "item_0", "type": "command_execution"}},
                   {"type": "item.completed", "item": {"id": "item_1", "type": "web_search", "query": "a\u2028b"}},
                   {"type": "item.completed", "item": {"id": "item_2", "type": "agent_message", "text": "{}"}},
                   {"type": "turn.completed", "usage": {}}]
        with tempfile.TemporaryDirectory() as arquivos:
            (Path(arquivos) / "resposta.json").write_text(json.dumps({"nada_relevante": True}), encoding="utf-8")
            # U+2028 cru dentro de um texto do JSON não parte o evento.
            saida = "\n".join(json.dumps(e, ensure_ascii=False) for e in eventos)
            self.assertIn("\u2028", saida)
            resposta, modelos, tentativas = CODEX.interpretar_saida(0, saida, "", arquivos, "gpt-6-luna")
            self.assertEqual((resposta, modelos, tentativas),
                             ({"nada_relevante": True}, {"gpt-6-luna": N.T["nao_informado"]}, 2))
            sem_fim = "\n".join(json.dumps(e) for e in eventos[:-1])
            self.assertEqual(CODEX.interpretar_saida(0, sem_fim, "", arquivos, "gpt-6-luna")[2], "")


if __name__ == "__main__":
    unittest.main()
