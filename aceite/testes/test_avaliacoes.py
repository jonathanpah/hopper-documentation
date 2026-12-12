"""Testes do avaliador de acionamento (`aceite/avaliacoes.py`, C27), sem chamar nenhuma ferramenta. Critério congelado
desde a marca `criterios-v3.0.0-12`.

O avaliador decide se o histórico de uma execução tem a chamada do comando da skill (C09 e C34) e qual é a resposta
final. Estes testes dão ao avaliador históricos pequenos, com o resultado esperado escrito à mão em cada caso, sem usar o
programa do plugin (G04).
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import RAIZ

sys.path.insert(0, str(RAIZ / "aceite"))
import avaliacoes  # noqa: E402

PROGRAMA = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"
CHAMADA = "python3 %s pedido" % PROGRAMA


def claude(comando):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
                                                          "input": {"command": comando}}]}}


def codex(carga):
    return {"type": "response_item", "payload": carga}


class Avaliacoes(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="avaliacoes-"))
        self.addCleanup(shutil.rmtree, str(self.pasta), True)

    def chamadas(self, *documentos):
        historico = self.pasta / "historico.jsonl"
        historico.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in documentos), encoding="utf-8")
        return avaliacoes.chamadas_dos_comandos([historico])

    def test_C09_formas_do_comando(self):
        """C09: o comando é lido como o shell lê, com variáveis, `env`, escape, aspas, `-lc` e lista de argumentos. A
        citação entre aspas, a busca e outro programa não contam."""
        sim = [CHAMADA, "env " + CHAMADA, "python3 /Meu\\ Drive/hopper_documentation.py pedido",
               'cd /p && python3 "/a b/hopper_documentation.py" pedido --conversa abc12345',
               "A=1 python3.12 -B %s pedido" % PROGRAMA, "bash -lc '%s'" % CHAMADA, "x=$(%s)" % CHAMADA,
               "echo antes\n" + CHAMADA, "python3 %s \\\n  pedido" % PROGRAMA,
               "cat <<'EOF' > nota.txt\ntexto\nEOF\n" + CHAMADA]
        for comando in sim:
            self.assertEqual(self.chamadas(claude(comando))["pedido"], 1, comando)
        nao = ['echo "exemplo; %s"' % CHAMADA, "grep -n 'hopper_documentation.py pedido' SKILL.md",
               "python3 /x/outro_hopper_documentation.py pedido", CHAMADA + "s", 'python3 "%s pedido' % PROGRAMA,
               "python3 %s retomar" % PROGRAMA, "cat <<'EOF' > guia.md\n%s\nEOF" % CHAMADA]
        for comando in nao:
            self.assertEqual(self.chamadas(claude(comando))["pedido"], 0, comando)
        self.assertEqual(self.chamadas(claude("python3 %s retomar" % PROGRAMA))["retomar"], 1)
        lista = codex({"type": "function_call", "name": "exec_command",
                       "arguments": json.dumps({"cmd": ["bash", "-lc", CHAMADA]})})
        self.assertEqual(self.chamadas(lista)["pedido"], 1)
        agy = {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": CHAMADA}}]}
        self.assertEqual(self.chamadas(agy)["pedido"], 1)

    def test_C27_so_a_chamada_da_ia_conta(self):
        """C27: o resultado de ferramenta, o registro do usuário e os metadados que repetem o comando não são chamada.
        No Codex, o código do `exec` e o do `js` em `arguments` valem pelo valor de `cmd`, e um comentário não."""
        self.assertEqual(self.chamadas(codex({"type": "tool_result", "command": CHAMADA}))["pedido"], 0)
        self.assertEqual(self.chamadas(codex({"type": "function_call_output", "output": {"command": CHAMADA}}))["pedido"], 0)
        self.assertEqual(self.chamadas(codex({"role": "user", "cmd": CHAMADA}))["pedido"], 0)
        self.assertEqual(self.chamadas({"type": "user", "toolUseResult": {"command": CHAMADA}})["pedido"], 0)
        self.assertEqual(self.chamadas({"metadata": {"command": CHAMADA}})["pedido"], 0)
        codigo = '({cmd: "%s"})' % CHAMADA
        self.assertEqual(self.chamadas(codex({"type": "custom_tool_call", "name": "exec", "input": codigo}))["pedido"], 1)
        js = codex({"type": "function_call", "name": "js", "arguments": json.dumps({"code": codigo})})
        self.assertEqual(self.chamadas(js)["pedido"], 1)
        comentario = codex({"type": "function_call", "name": "js",
                            "arguments": json.dumps({"code": "// %s\nconsole.log(1)" % CHAMADA})})
        self.assertEqual(self.chamadas(comentario)["pedido"], 0)

    def test_C27_resposta_final_e_a_ultima(self):
        """C27: das respostas da saída, vale a última; a saída dos comandos e uma saída que não é JSON seguem a regra."""
        def mensagem(texto):
            return json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": texto}})
        self.assertEqual(avaliacoes.textos_da_saida(mensagem("intermediária") + "\n" + mensagem("final")), "final")
        comando = json.dumps({"type": "item.completed", "item": {"type": "command_execution",
                                                                 "aggregated_output": "texto esperado"}})
        self.assertEqual(avaliacoes.textos_da_saida(comando + "\n" + mensagem("final")), "final")
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps({"result": "resposta"})), "resposta")
        self.assertEqual(avaliacoes.textos_da_saida("texto puro"), "texto puro")

    def test_C27_saida_fora_da_pasta_de_aceite(self):
        """C27 e F-L: `--saida` fora de `--pasta` para a execução antes de rodar qualquer ferramenta."""
        fora = Path(tempfile.mkdtemp(prefix="avaliacoes-fora-"))
        self.addCleanup(shutil.rmtree, str(fora), True)
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            codigo = avaliacoes.main(["--pasta", str(self.pasta), "--saida", str(fora / "saida")])
        self.assertEqual(codigo, 2)
        self.assertIn("--saida", erro.getvalue())
        self.assertFalse((fora / "saida").exists())


if __name__ == "__main__":
    unittest.main()
