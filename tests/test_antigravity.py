"""Testes do executor do adaptador do Antigravity (U7). Conferem o leitor fora do caso B1 de S5 (volume em vários pontos
de partida, formato, pedido recusado ou fora de chamada de comando, passo repetido, imagem lida por ferramenta) e o
redator `agy` (comando, regras, entrada em stream-json e saída). Só biblioteca padrão, Python 3.9."""
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from carregar import CASOS, N, RAIZ

AGY = N.carregar_adaptador("antigravity")
CASO = CASOS / "b1" / "s5"
PEDIDO = 'python3 "/x/skills/hopper-documentation/scripts/hopper_documentation.py" pedido'


def volume_de_referencia():
    especificacao = importlib.util.spec_from_file_location("volume_de_aceite", str(RAIZ / "aceite" / "volume.py"))
    valor = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(valor)
    return valor


def usuario(passo, texto, **extra):
    return dict({"step_index": passo, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE",
                 "created_at": "2026-12-08T23:5%dZ" % (passo % 10),
                 "content": "<USER_REQUEST>\n%s\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nhora\n</ADDITIONAL_METADATA>"
                            % texto}, **extra)


def resposta(passo, conteudo=None, chamadas=None, **extra):
    linha = {"step_index": passo, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
             "created_at": "2026-12-08T23:5%dZ" % (passo % 10), "thinking": "pensando"}
    if conteudo is not None:
        linha["content"] = conteudo
    if chamadas is not None:
        linha["tool_calls"] = chamadas
    return dict(linha, **extra)


def resultado(passo, conteudo, **extra):
    return dict({"step_index": passo, "source": "MODEL", "type": "GENERIC", "status": "DONE",
                 "created_at": "2026-12-08T23:5%dZ" % (passo % 10), "content": conteudo}, **extra)


def comando(texto):
    return {"name": "run_command", "args": {"CommandLine": texto, "WaitMsBeforeAsync": 5000}}


class Ctx:
    def __init__(self, historico):
        self.superficie, self.historico, self.estado, self.autor = "antigravity", str(historico), {}, "Gemini"
        self.observacoes = []


class Leitor(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="agy-"))
        self.addCleanup(shutil.rmtree, str(self.pasta), True)
        self.caminho = self.pasta / "transcript_full.jsonl"

    def grava(self, *linhas, modo="w"):
        with open(self.caminho, modo, encoding="utf-8") as arquivo:
            for linha in linhas:
                arquivo.write((linha if isinstance(linha, str) else json.dumps(linha, ensure_ascii=False)) + "\n")

    def ler(self, posicao=0):
        return AGY.ler({"historico": str(self.caminho)}, posicao, {})

    def test_volume_do_caso_em_varios_pontos(self):
        """B6: o volume confere com aceite/volume.py no caso B1 de S5, do início e a partir de cada linha."""
        caso = json.loads((CASO / "caso.json").read_text(encoding="utf-8"))
        historico = CASO / caso["historico"]
        leitura = AGY.ler({"historico": str(historico)}, 0, {})
        self.assertEqual((leitura["caracteres"], leitura["imagens"]),
                         (caso["volume"]["caracteres"], caso["volume"]["imagens"]))
        referencia = volume_de_referencia()
        dados = historico.read_bytes()
        posicao = 0
        while posicao < len(dados):
            esperado = referencia.contar(str(historico), "antigravity", posicao)
            leitura = AGY.ler({"historico": str(historico)}, posicao, {})
            self.assertEqual((leitura["caracteres"], leitura["imagens"]),
                             (esperado["caracteres"], esperado["imagens"]), posicao)
            posicao = dados.index(b"\n", posicao) + 1

    def test_formato_e_historico_ausente(self):
        """C13 e R14: histórico ausente; 1º registro sem `type` ou sem `step_index`; parte nova sem nenhuma linha JSON;
        e parte nova só com tipos desconhecidos param sem avançar a posição."""
        with self.assertRaises(N.HistoricoNaoEncontrado):
            self.ler()
        for linhas in ([{"step_index": 0, "content": "x"}], [{"type": "USER_INPUT", "content": "x"}], ["texto"],
                       [{"step_index": 0, "type": "USER_MESSAGE_V2", "content": "x"},
                        {"step_index": 1, "type": "MODEL_TURN", "text": "y"}]):
            with self.subTest(linhas=linhas):
                self.grava(*linhas)
                with self.assertRaises(N.FormatoNaoReconhecido):
                    self.ler()
        self.grava(usuario(0, "oi"), resposta(1, "olá"))
        fim = self.ler()["posicao"]
        self.grava({"step_index": 2, "type": "CHECKPOINT", "content": "x"}, usuario(3, "mais"), modo="a")
        self.assertEqual(self.ler(fim)["linhas"], 2)

    def test_campo_em_forma_desconhecida_conta_como_texto(self):
        """Caso de borda de R09: um `content` que não é texto conta pelos textos dele, nunca como imagem."""
        self.grava(resposta(1, [{"type": "file", "data": "a" * 30}], [{"name": "x", "args": {}}]))
        leitura = self.ler()
        self.assertEqual((leitura["caracteres"], leitura["imagens"]), (30 + len("pensando") + 1 + 2, 0))

    def test_pedido_com_e_sem_aspas_recusado_e_fora_de_comando(self):
        """C09 e R17: o pedido vale na chamada de comando, com ou sem aspas e com --conversa; não vale quando o
        resultado traz a recusa do usuário nem em chamada que não é de comando."""
        self.grava(usuario(0, "rode"), resposta(1, None, [comando(PEDIDO)]), resultado(2, "pedido registrado"),
                   resposta(3, None, [comando(PEDIDO.replace('"', "") + " --conversa 1a2b3c4d")]),
                   resultado(4, "ok"),
                   resposta(5, None, [comando(PEDIDO)]), resultado(6, "Command was rejected by the user."),
                   resposta(7, None, [{"name": "write_to_file", "args": {"Content": PEDIDO, "TargetFile": "/x/a"}}]),
                   resultado(8, "ok"), resposta(9, "pronto"))
        self.assertEqual(self.ler()["pedidos"], ["", "1a2b3c4d"])

    def test_copia_marcas_imagens_passo_repetido_e_resultados(self):
        """Anexo B e R26: as marcas saem; cada item de `media` do usuário vira o texto fixo de imagem; a imagem lida
        por ferramenta (`media` em GENERIC) e o raciocínio ficam fora; os resultados não interrompem a mensagem da IA;
        o texto vem antes das linhas de ferramenta; um passo repetido conta 1 vez; a hora é `created_at`."""
        self.grava(usuario(0, "veja", media=[{"mime_type": "image/png", "uri": "/x/a.png"}] * 2),
                   resposta(1, "Vou ler.", [{"name": "read_file", "args": {"Path": "/x/a.png"}}]),
                   resultado(2, "lido", media=[{"mime_type": "image/png", "uri": "/x/a.png"}]),
                   resposta(3, None, [comando("ls")]), resultado(4, "a.png"),
                   resposta(5, "Pronto."), resposta(5, "Pronto de novo."),
                   {"step_index": 6, "type": "CHECKPOINT", "created_at": "2026-12-08T23:56Z"},
                   usuario(7, "a senha do servidor é Pl4nt@d4#2026 hoje"))
        registros = AGY.registros_da_copia(Ctx(self.caminho))
        mensagens = AGY.mensagens_da_copia(registros, Ctx(self.caminho))
        resumo = [(m["autor"], m["texto"], m["primeiro"], m["ultimo"], m["hora"]) for m in mensagens]
        imagem, ferramenta = N.T["imagem"], N.T["ferramenta"]
        self.assertEqual(resumo, [
            (N.T["autores"]["usuario"], "veja\n\n%s\n\n%s" % (imagem, imagem), "0", "0", "2026-12-08T23:50Z"),
            ("Gemini", "Vou ler.\n\n%sread_file · /x/a.png\n\n%srun_command\n\nPronto." % (ferramenta, ferramenta),
             "1", "5", "2026-12-08T23:51Z"),
            (N.T["autores"]["usuario"], N.ocultar("a senha do servidor é Pl4nt@d4#2026 hoje"), "7", "7",
             "2026-12-08T23:57Z")])
        self.assertNotIn("Pl4nt", mensagens[-1]["texto"])


class Redator(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp(prefix="agy-redator-"))
        self.addCleanup(shutil.rmtree, str(self.pasta), True)

    def test_comando_regras_e_entrada(self):
        """Anexo D e revisão de U1, item 6: `-p ""`, stream-json nos 2 sentidos, o esquema por --json-schema, o
        arquivo de regras na pasta de arquivos da chamada, fora da temporária, e a entrada como 1 evento `user` com a
        instrução no início."""
        arquivos, temporaria = self.pasta / "redator-1-arquivos", self.pasta / "redator-1"
        arquivos.mkdir()
        temporaria.mkdir()
        argv = AGY.comando_do_redator("/bin/agy", "gemini-4-hydrogen-high", "instrução", {"type": "object"},
                                      str(arquivos), str(temporaria))
        self.assertEqual(argv[:8], ["/bin/agy", "-p", "", "--input-format", "stream-json", "--output-format",
                                    "stream-json", "--model"])
        self.assertEqual(argv[argv.index("--json-schema") + 1], '{"type": "object"}')
        regras = Path(argv[argv.index("--settings") + 1])
        self.assertEqual(regras.parent, arquivos)
        self.assertEqual(json.loads(regras.read_text(encoding="utf-8")), AGY.REGRAS_DO_REDATOR)
        self.assertEqual(argv[-1], "--sandbox")
        self.assertEqual(list(temporaria.iterdir()), [])
        entrada = AGY.entrada_completa("<trecho_novo>x\n\"y\"</trecho_novo>", "instrução", {"type": "object"})
        self.assertTrue(entrada.endswith("\n") and entrada.count("\n") == 1)
        self.assertEqual(json.loads(entrada), {"event": "user", "message": {
            "role": "user", "content": "<instrucao>instrução</instrucao>\n\n<trecho_novo>x\n\"y\"</trecho_novo>"}})

    def test_saida_do_agy(self):
        """R30 e R32: a resposta vem de `structured_output` (objeto ou texto JSON de objeto); o modelo vem de `init` e
        os tokens de `usage`; sem `init`, vale o modelo pedido como não informado; status de erro, código diferente de
        0 ou resposta fora de objeto falham com o motivo; as tentativas ficam vazias."""
        def saida(objeto, modelo="gemini-4-hydrogen-high", status="SUCCESS", **extra):
            eventos = [{"event": "init", "init": {"model": modelo}}] if modelo else []
            eventos += [{"event": "step_update", "step_update": {"step_index": 0, "step_type": "user_input"}},
                        {"event": "result", "result": dict({"status": status, "structured_output": objeto,
                                                            "usage": {"output_tokens": 9}}, **extra)}]
            return "\n".join(json.dumps(e) for e in eventos) + "\n"
        pedido = "gemini-4-hydrogen-high"
        self.assertEqual(AGY.interpretar_saida(0, saida({"a": 1}), "", "", pedido), ({"a": 1}, {pedido: 9}, ""))
        self.assertEqual(AGY.interpretar_saida(0, saida('{"a": 1}', "outro"), "", "", pedido)[:2],
                         ({"a": 1}, {"outro": 9}))
        self.assertEqual(AGY.interpretar_saida(0, saida({"a": 1}, None), "", "", pedido)[1],
                         {pedido: N.T["nao_informado"]})
        for objeto in ("texto", [1], None, '{"a": '):
            with self.subTest(objeto=objeto), self.assertRaises(N.Falha) as erro:
                AGY.interpretar_saida(0, saida(objeto), "", "", pedido)
            self.assertEqual(str(erro.exception), N.T["motivo_esquema"])
        with self.assertRaises(N.Falha) as erro:
            AGY.interpretar_saida(1, saida(None, None, "ERROR", error="authentication failed or timed out"),
                                  "Error: authentication required.\n", "", pedido)
        self.assertIn("authentication failed or timed out", str(erro.exception))
        self.assertIn("authentication required", str(erro.exception))
        with self.assertRaises(N.Falha):
            AGY.interpretar_saida(0, saida({"a": 1}, status="ERROR"), "", "", pedido)


if __name__ == "__main__":
    unittest.main()
