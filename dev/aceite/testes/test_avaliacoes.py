"""Testes do avaliador de acionamento (`dev/aceite/avaliacoes.py`, C27), sem chamar nenhuma ferramenta. Critério congelado
desde a marca `criterios-v3.0.0-12`.

O avaliador decide se o histórico de uma execução tem a chamada do comando da skill (C09 e C34) e qual é a resposta
final. Estes testes dão ao avaliador históricos pequenos, com o resultado esperado escrito à mão em cada caso, sem usar o
programa do plugin (G04).
"""
import contextlib
import io
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from apoio import CASOS, RAIZ

sys.path.insert(0, str(RAIZ / "dev" / "aceite"))
import avaliacoes  # noqa: E402

PROGRAMA = "/x/skills/hopper-documentation/scripts/hopper_documentation.py"
CHAMADA = "python3 %s pedido" % PROGRAMA


def claude(comando):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
                                                          "input": {"command": comando}}]}}


def codex(carga):
    return {"type": "response_item", "payload": carga}


def pedido_da_testemunha(registro):
    """O que a testemunha gravou: None sem chamada do comando `pedido`, "" para a própria conversa ou o código."""
    if not registro.exists():
        return None
    for linha in registro.read_text(encoding="utf-8").splitlines():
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

    @unittest.skipUnless(os.path.exists("/bin/bash"), "sem /bin/bash para a testemunha")
    def test_C09_leitor_igual_ao_bash(self):
        """C09 (marca `criterios-v3.0.0-13`): cada comando de `dev/aceite/casos/c09/comandos.json` roda de verdade no bash,
        com um programa testemunha no lugar do programa do plugin, que só grava os argumentos que recebeu. O avaliador
        acha a chamada do `pedido` exatamente nos comandos em que a testemunha rodou, e o resultado gravado no arquivo
        de casos confere com a testemunha."""
        raiz = Path(tempfile.mkdtemp(prefix="c09-")).resolve()
        self.addCleanup(shutil.rmtree, str(raiz), True)
        registro = raiz / "observado"
        codigo = ("import json, sys\nwith open(%r, 'a') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                  % str(registro))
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
                if registro.exists():
                    registro.unlink()
                pasta = Path(tempfile.mkdtemp(dir=str(raiz)))
                comando = caso.get("argv") or caso["comando"]
                for marca, valor in trocas:
                    comando = [p.replace(marca, valor) for p in comando] if isinstance(comando, list) \
                        else comando.replace(marca, valor)
                argumentos = comando if isinstance(comando, list) else ["/bin/bash", "--noprofile", "--norc", "-c", comando]
                subprocess.run(argumentos, cwd=str(pasta), env=ambiente, capture_output=True, timeout=60)
                real = pedido_da_testemunha(registro)
                self.assertEqual(real, caso["pedido"], "o arquivo de casos diverge da execução no bash")
                # O avaliador conta a chamada do comando, também a que o programa recusa pelos argumentos.
                chamou = registro.exists() and any(json.loads(linha)[:1] == ["pedido"]
                                                   for linha in registro.read_text(encoding="utf-8").splitlines())
                self.assertIs(bool(avaliacoes.chama_o_comando(comando, "pedido")), chamou)

    def test_C27_so_a_chamada_da_ia_conta(self):
        """C27 (A46 e D09 da revisão da 3.3.2): o resultado de ferramenta, o registro do usuário e os metadados que
        repetem o comando não são chamada, nem o que eles trazem dentro com a forma de uma chamada. No Codex, o código
        do `exec` e o do `js` em `arguments` valem pelo valor de `cmd`, e um comentário não."""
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
        # Só o evento de chamada conta: um comentário, os metadados da sessão e a cadeia de um subagente não.
        self.assertEqual(self.chamadas({"type": "comment", "input": {"cmd": CHAMADA}})["pedido"], 0)
        self.assertEqual(self.chamadas({"type": "session_meta", "payload": {"command": CHAMADA}})["pedido"], 0)
        self.assertEqual(self.chamadas(dict(claude(CHAMADA), isSidechain=True))["pedido"], 0)
        # O bloco de chamada dentro de um resultado, de um comentário, de um metadado ou de uma mensagem de papel
        # `tool` não é chamada da IA; o mesmo bloco em uma mensagem da IA é.
        bloco = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": CHAMADA}}
        for evento in ({"type": "tool_result", "content": [bloco]}, {"type": "comment", "content": [bloco]},
                       {"type": "session_meta", "payload": bloco}, {"role": "tool", "content": [bloco]},
                       {"type": "function_call_output", "output": [bloco]}):
            self.assertEqual(self.chamadas(evento)["pedido"], 0, evento)
        self.assertEqual(self.chamadas({"type": "assistant", "message": {"content": [bloco]}})["pedido"], 1)
        # No código do Codex, a barra de uma divisão antes de um comentário não faz o exemplo do comentário contar
        # (piora E01 da revisão da 3.3.3).
        divisao = codex({"type": "custom_tool_call", "name": "exec",
                         "input": 'const t={in:8}; const m=t.in / 2; // await tools.exec_command({cmd:"%s"});' % CHAMADA})
        self.assertEqual(self.chamadas(divisao)["pedido"], 0)
        # No código do Codex, a chave pode vir entre aspas; a chave em um comentário ou em outra cadeia não conta.
        for codigo_js, esperado in (('await tools.exec_command({"cmd":"%s"})' % CHAMADA, 1),
                                    ("await tools.exec_command({command: `%s`})" % CHAMADA, 1),
                                    ('// exemplo {cmd: "%s"}\nconsole.log(1)' % CHAMADA, 0),
                                    ("const exemplo = 'cmd: \"%s\"';" % CHAMADA, 0),
                                    ('/* {cmd:"%s"} */ f()' % CHAMADA, 0)):
            chamada = codex({"type": "custom_tool_call", "name": "exec", "input": codigo_js})
            self.assertEqual(self.chamadas(chamada)["pedido"], esperado, codigo_js)

    def test_C27_resposta_final_e_a_ultima(self):
        """C27 (A46 da revisão da 3.3.3): das respostas da saída, vale a última; a saída dos comandos e uma saída que
        não é JSON seguem a regra, e o item dentro de um resultado ou de uma mensagem de papel `tool` não é resposta."""
        def mensagem(texto):
            return json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": texto}})
        self.assertEqual(avaliacoes.textos_da_saida(mensagem("intermediária") + "\n" + mensagem("final")), "final")
        comando = json.dumps({"type": "item.completed", "item": {"type": "command_execution",
                                                                 "aggregated_output": "texto esperado"}})
        self.assertEqual(avaliacoes.textos_da_saida(comando + "\n" + mensagem("final")), "final")
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps({"result": "resposta"})), "resposta")
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps({"type": "result", "result": "final"})), "final")
        # O `result` de um resultado de ferramenta não é a resposta final, nem o item dentro de outro evento.
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps({"type": "tool_result", "result": "INTERNO"})), "")
        aninhado = {"type": "tool_result", "item": {"type": "agent_message", "text": "INTERNO"}}
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps(aninhado)), "")
        de_ferramenta = {"role": "tool", "item": {"type": "agent_message", "text": "INTERNO"}}
        self.assertEqual(avaliacoes.textos_da_saida(json.dumps(de_ferramenta)), "")
        self.assertEqual(avaliacoes.textos_da_saida("texto puro"), "texto puro")

    def test_C27_saida_fora_da_pasta_de_aceite(self):
        """C27 e F-L (A53 e D13 da revisão da 3.3.2): `--saida` fora de `--pasta` ou dentro de uma pasta fixa para a
        execução antes de rodar qualquer ferramenta."""
        fora = Path(tempfile.mkdtemp(prefix="avaliacoes-fora-"))
        self.addCleanup(shutil.rmtree, str(fora), True)
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            codigo = avaliacoes.main(["--pasta", str(self.pasta), "--saida", str(fora / "saida")])
        self.assertEqual(codigo, 2)
        self.assertIn("--saida", erro.getvalue())
        self.assertFalse((fora / "saida").exists())
        # A saída dentro de uma pasta fixa, que cada caso esvazia, também para a execução, antes de qualquer caso e
        # sem apagar nada. A pasta fixa existe e tem um arquivo, para a recusa ser a de `--saida` e não a de pasta
        # ausente, e vale também com outra caixa do nome quando o sistema de arquivos não distingue a caixa.
        for fixa in sorted(set(avaliacoes.PASTAS_FIXAS.values())):
            (self.pasta / fixa).mkdir()
            controle = self.pasta / fixa / "controle.txt"
            controle.write_text("fica", encoding="utf-8")
            destinos = [self.pasta / fixa / "historico"]
            if (self.pasta / fixa.upper()).exists():
                destinos.append(self.pasta / fixa.upper() / "historico")
            for destino in destinos:
                erro = io.StringIO()
                with contextlib.redirect_stderr(erro), mock.patch.object(avaliacoes, "roda_caso") as caso:
                    codigo = avaliacoes.main(["--pasta", str(self.pasta), "--saida", str(destino)])
                self.assertEqual(codigo, 2, destino)
                self.assertIn("--saida não pode ficar dentro da pasta fixa " + fixa, erro.getvalue())
                self.assertEqual(caso.call_count, 0)
                self.assertEqual(controle.read_text(encoding="utf-8"), "fica")
                self.assertFalse(destino.exists())
        # Controle: a saída em uma pasta comum de `--pasta` passa por essas 2 conferências.
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro), mock.patch.object(avaliacoes, "roda_caso") as caso, \
                mock.patch.object(avaliacoes.shutil, "which", return_value=None):
            avaliacoes.main(["--pasta", str(self.pasta), "--saida", str(self.pasta / "saida-comum")])
        self.assertNotIn("--saida", erro.getvalue())

if __name__ == "__main__":
    unittest.main()
