"""Testes de aceite T05 a T15 e T59 (gatilho e verificação). Critério congelado de U2 (SPEC.md, 5.2), com T59 da
marca criterios-v3.0.0-8."""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import unittest
from pathlib import Path

from apoio import (AMBIENTE_U1, CASOS, EXECUTAR, IDIOMA, PACOTE, TEXTO, CasoDeAceite, assistente, casos_b1,
                   casos_de_volume, entrada_b5, espera, grava_json, mensagens,
                   inventario, json_de, le, linhas_json, registros_de, sem_hora_do_historico, usuario,
                   volume_esperado)

SEM_ROOT = os.name == "posix" and os.geteuid() == 0
CONVERSA_B5 = "cccc0000-0000-4000-8000-0000000000c5"
# Chaves com que uma ferramenta lê na saída do gatilho um pedido para bloquear ou continuar o turno.
PEDIDOS_A_FERRAMENTA = ("decision", "continue", "stopReason", "followup_message", "hookSpecificOutput", "reason")

GATILHOS = {
    "hooks/claude-code.json": {"hooks": {"Stop": [{"hooks": [{
        "type": "command", "timeout": 10,
        "command": "python3 \"${CLAUDE_PLUGIN_ROOT}/skills/hopper-documentation/scripts/hopper_documentation.py\" gatilho"}]}]}},
    "hooks/codex.json": {"hooks": {"Stop": [{"hooks": [{
        "type": "command", "timeout": 10,
        "command": "python3 \"$HOME/.local/share/hopper-documentation/atual/hopper-documentation/skills/"
                   "hopper-documentation/scripts/hopper_documentation.py\" gatilho"}]}]}},
    "hooks/grok-build-editor.json": {"version": 1, "hooks": {"stop": [{
        "timeout": 10,
        "command": "python3 \"${CURSOR_PLUGIN_ROOT}/skills/hopper-documentation/scripts/hopper_documentation.py\" gatilho"}]}},
    "hooks.json": {"hopper-documentation": {"Stop": [{
        "type": "command", "timeout": 10,
        "command": "python3 skills/hopper-documentation/scripts/hopper_documentation.py gatilho"}]}},
}
GATILHOS.update(AMBIENTE_U1.get("gatilhos", {}))


def tem_chave(valor, chave):
    if isinstance(valor, dict):
        return chave in valor or any(tem_chave(v, chave) for v in valor.values())
    if isinstance(valor, list):
        return any(tem_chave(v, chave) for v in valor)
    return False


def pedidos_na_saida(texto):
    """Linhas da saída padrão que uma ferramenta leria como pedido para bloquear ou continuar o turno."""
    achados = []
    for linha in (texto or "").splitlines():
        try:
            valor = json.loads(linha)
        except ValueError:
            continue
        if isinstance(valor, dict) and any(k in valor for k in PEDIDOS_A_FERRAMENTA):
            achados.append(linha)
    return achados


def altera_formato(amb, conversa):
    """Troca o histórico instalado por um de formato que nenhum leitor reconhece, mantendo o caminho (R14, R27)."""
    caminho = conversa.rollout if conversa.superficie == "codex" else conversa.historico
    if str(caminho).endswith(".sqlite"):
        os.remove(str(caminho))
        banco = sqlite3.connect(str(caminho))
        banco.execute("create table outra (valor text)")
        banco.execute("insert into outra values ('formato alterado')")
        banco.commit()
        banco.close()
        return caminho
    linhas = []
    for linha in le(caminho).splitlines():
        if linha.strip():
            linhas.append(json.dumps({"x_" + k: v for k, v in json.loads(linha).items()}, ensure_ascii=False))
    Path(caminho).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    if conversa.superficie == "codex":
        grava_json(amb.historico_codex, {"threads": []})
    return caminho


class Gatilho(CasoDeAceite):
    def linhas(self, tipo, amb=None, conversa=None):
        return [l for l in (amb or self.amb).verificacoes() if l.get("tipo") == tipo
                and (conversa is None or l.get("conversa") == conversa)]

    def ultima(self, requisito, amb=None, conversa=None):
        """Última linha de verificação; reprova pelo requisito quando o registro não tem nenhuma."""
        linhas = self.linhas("verificacao", amb, conversa)
        self.assertTrue(linhas, requisito + ": nenhuma linha de verificação no registro")
        return linhas[-1]

    def test_R05_arquivos_de_gatilho_do_pacote(self):
        """T05: os 4 arquivos de gatilho do pacote têm o texto do Anexo H, com as mudanças de ambiente-u1.json,
        síncronos, com tempo-limite de 10 segundos e sem `async`. Desde a marca criterios-v3.0.0-18, o do Codex usa o
        caminho fixo do link `atual`, porque fica no hooks.json da conta (R63)."""
        for arquivo, esperado in GATILHOS.items():
            caminho = PACOTE / arquivo
            self.assertTrue(caminho.is_file(), "R05: " + arquivo)
            valor = json_de(caminho)
            self.assertEqual(valor, esperado, "R05: " + arquivo)
            self.assertFalse(tem_chave(valor, "async"), "R05: " + arquivo)

    def test_R06_gatilho_grava_a_entrada_inicia_a_verificacao_e_sai_rapido(self):
        """T06: 20 execuções do gatilho, cada uma em até 300 ms com a partida do Python, saída vazia e código 0, com
        um histórico de 50 MB sem permissão de leitura. O gatilho grava a própria linha, e a verificação roda depois
        em processo separado."""
        caminho = self.amb.historico_claude(CONVERSA_B5)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open("wb") as f:
            f.truncate(50 * 1024 * 1024)
        caminho.chmod(0)
        self.addCleanup(caminho.chmod, 0o600)
        entrada = json.dumps(entrada_b5("claude-code.json", self.amb, conversa=CONVERSA_B5, historico=caminho))
        duracoes = []
        for _ in range(20):
            inicio = time.monotonic()
            r = self.amb.gatilho(entrada)
            duracoes.append(time.monotonic() - inicio)
            self.assertEqual(r.returncode, 0, "R06: " + r.stderr)
            self.assertEqual(r.stdout, "", "R06: o gatilho escreveu na saída padrão")
        self.assertLessEqual(max(duracoes), 0.3, "R06: duração do gatilho em segundos: %r" % duracoes)
        gatilhos = self.linhas("gatilho", conversa=CONVERSA_B5)
        self.assertEqual(len(gatilhos), 20, "R06: 1 linha por execução do gatilho")
        for l in gatilhos:
            self.assertEqual(l.get("superficie"), "claude-code", "R06")
            self.assertLessEqual(l.get("duracao_ms", 10 ** 9), 300, "R06")
            self.assertTrue({"data", "tipo", "superficie", "conversa", "duracao_ms", "resultado", "motivo"} <= set(l),
                            "R06: campos da linha de gatilho")
        self.assertTrue(espera(lambda: self.linhas("verificacao", conversa=CONVERSA_B5), 20),
                        "R06: a verificação em processo separado não gravou nenhuma linha")
        self.assertTrue(espera(lambda: len(self.linhas("verificacao", conversa=CONVERSA_B5)) >= 20, 30),
                        "R06: nem todas as 20 verificações em processo separado terminaram")
        self.assertEqual(len(self.linhas("verificacao", conversa=CONVERSA_B5)), 20, "R06: 1 verificação por gatilho")

    def test_R06_gatilho_dentro_do_redator(self):
        """T06, casos de borda: com HOPPER_DOCUMENTATION_RUN=1, o gatilho sai com 0 sem gravar nada (N15). Sem a
        variável, a verificação ignora a conversa cuja pasta do projeto fica dentro da pasta de dados (K12)."""
        c = self.amb.instala("s1")
        self.amb.limite_baixo(1)
        antes = inventario(self.amb.dados)
        r = self.amb.gatilho(c.entrada(), extra={"HOPPER_DOCUMENTATION_RUN": "1"})
        self.assertEqual((r.returncode, r.stdout), (0, ""), "R06")
        time.sleep(0.5)
        self.assertEqual(inventario(self.amb.dados), antes, "R06: o gatilho do redator gravou na pasta de dados")
        amb = self.novo_ambiente()
        pasta = amb.dados / "temporarios" / "redator-0001"
        pasta.mkdir(parents=True)
        caminho = amb.grava_claude(CONVERSA_B5, [usuario("r1", "Entrada do redator.", "2026-03-14T15:00:00.000Z")],
                                   pasta_do_projeto=pasta)
        amb.limite_baixo(1, pasta)
        r = amb.verificar(entrada_b5("redator.json", amb, conversa=CONVERSA_B5, historico=caminho),
                          respostas=[amb.neutra()])
        self.assertNotEqual(r.returncode, 2, "R06")
        linhas = self.linhas("verificacao", amb)
        self.assertEqual([l.get("resultado") for l in linhas], ["ignorada"], "R06")
        self.assertEqual(amb.chamadas(), [], "R06: a conversa do redator chamou o redator")
        self.assertFalse(any(Path(amb.dados).rglob(TEXTO["d2"])), "R06: a conversa do redator foi documentada")

    @unittest.skipIf(SEM_ROOT, "o usuário root grava em pasta sem permissão de gravação")
    def test_R06_pasta_de_dados_sem_gravacao(self):
        """T06, caso de borda: o gatilho sai com 0 e saída vazia, sem iniciar a verificação."""
        # Controle (G04): em outro ambiente, com a pasta de dados gravável, o mesmo gatilho grava a linha no
        # registro de verificações. Sem o controle, o teste passaria no programa nulo.
        controle = self.novo_ambiente()
        controle.gatilho(controle.instala("s1").entrada())
        self.assertTrue(self.linhas("gatilho", controle), "R06: controle sem a linha do gatilho no registro")
        c = self.amb.instala("s1")
        self.amb.dados.chmod(0o500)
        self.addCleanup(self.amb.dados.chmod, 0o700)
        r = self.amb.gatilho(c.entrada())
        self.assertEqual((r.returncode, r.stdout), (0, ""), "R06")
        time.sleep(1)
        self.assertEqual(self.amb.chamadas(), [], "R06")

    def test_R07_verificacao_continua_depois_do_fim_da_sessao(self):
        """T07: o processo que chama o gatilho termina com o grupo de processos dele, e a rodada grava depois."""
        c = self.amb.instala("s1")
        self.amb.limite_baixo(1)
        lenta = self.amb.resposta_objeto({"neutra": IDIOMA, "espera_segundos": 150},
                                         "lenta")
        marca = self.amb.raiz / "sessao-terminou"
        script = ("import subprocess, sys, time\n"
                  "subprocess.run([sys.executable, %r, 'gatilho'], input=%r, text=True)\n"
                  "open(%r, 'w').write(str(time.time()))\n"
                  "time.sleep(60)\n") % (str(EXECUTAR), json.dumps(c.entrada()), str(marca))
        sessao = subprocess.Popen([sys.executable, "-c", script], start_new_session=True,
                                  env=self.amb.ambiente(respostas=[lenta]), cwd=str(self.amb.raiz),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.amb.processos.append(sessao)
        self.assertTrue(espera(marca.exists, 20), "R07: o gatilho não terminou")
        os.killpg(sessao.pid, signal.SIGKILL)
        fim_da_sessao = time.time()
        self.assertTrue(espera(lambda: any(l.get("etapa") == "escrita" for l in self.amb.rodadas()), 30),
                        "R07: a rodada não terminou depois do fim da sessão")
        self.rodada_concluida("R07", conversa=c)
        fins = linhas_json(self.amb.registro_simulado / "fins.jsonl")
        self.assertTrue(fins and fins[-1]["fim"] > fim_da_sessao, "R07: o redator terminou antes do fim da sessão")

    def test_R08_identifica_a_superficie_pela_entrada(self):
        """T08: as entradas válidas do caso B5 identificam a superfície pela tabela do Anexo I, na verificação e no
        gatilho. No Codex, a conversa vem do nome do arquivo de transcript_path, e não de session_id."""
        b5 = json_de(CASOS / "b5" / "caso.json")
        outra = "019c0000-0000-7000-8000-0000000000d8"
        for nome in b5["validas"]:
            with self.subTest(entrada=nome):
                amb = self.novo_ambiente()
                superficie = nome[:-len(".json")]
                historico = amb.raiz / "nao-existe" / (CONVERSA_B5 + ".jsonl")
                conversa = CONVERSA_B5
                if superficie == "codex":
                    historico = amb.rollout_codex(outra)
                    conversa = outra
                entrada = entrada_b5(nome, amb, conversa=CONVERSA_B5, historico=historico)
                r = amb.verificar(entrada)
                self.assertNotEqual(r.returncode, 2, "R08")
                linhas = self.linhas("verificacao", amb)
                self.assertEqual(len(linhas), 1, "R08: 1 linha por verificação")
                self.assertEqual(linhas[0].get("superficie"), superficie, "R08")
                self.assertEqual(linhas[0].get("conversa"), conversa, "R08")
                self.assertEqual(amb.gatilho(entrada).returncode, 0, "R08")
                gatilhos = self.linhas("gatilho", amb)
                self.assertEqual([(l.get("superficie"), l.get("conversa")) for l in gatilhos], [(superficie, conversa)],
                                 "R08: superfície e conversa na linha do gatilho")
                self.assertTrue(espera(lambda: len(self.linhas("verificacao", amb)) >= 2, 10),
                                "R08: a verificação iniciada pelo gatilho não terminou")

    def test_R08_entrada_nao_reconhecida(self):
        """T08: uma entrada que não casa com nenhuma linha do Anexo I gera 1 linha `entrada não reconhecida` e nenhuma
        outra gravação."""
        b5 = json_de(CASOS / "b5" / "caso.json")
        for nome, resultado in b5["invalidas"].items():
            if resultado != "entrada não reconhecida":
                continue
            with self.subTest(entrada=nome):
                amb = self.novo_ambiente()
                c = amb.instala("s1")
                amb.limite_baixo(1)
                fora = [amb.entradas, amb.dados / "verificacoes.jsonl"]
                neutra = amb.neutra()
                antes = inventario(amb.raiz, fora)
                r = amb.verificar(entrada_b5(nome, amb, conversa=c.conversa, historico=c.historico),
                                  respostas=[neutra])
                self.assertNotEqual(r.returncode, 2, "R08")
                self.assertEqual([l.get("resultado") for l in amb.verificacoes()], [resultado], "R08")
                self.assertEqual(inventario(amb.raiz, fora), antes, "R08: gravação além da linha do registro")

    def test_R09_volume_de_cada_superficie(self):
        """T09: a verificação lê só a parte nova, soma o volume pela regra de B6 e grava a posição e o volume
        pendente, sem chamar IA e sem os documentos do redator (R58). Os casos capturados em U1 (S3 a S5 e os casos
        de volume de S1 e S2) trazem o comando `pedido` da mensagem 5 (Anexo B), e a mesma verificação faz a rodada
        (R17)."""
        nomes = casos_b1() + [n for n in casos_de_volume() if n not in casos_b1()]
        for nome in nomes:
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                origem = c.rollout if c.superficie == "codex" else c.historico
                esperado = c.caso.get("volume") or self.volume_do_caso(c, origem)
                pedido = bool(c.caso.get("pedido_no_historico"))
                self.sucesso(amb.verificar(c.entrada(), respostas=[amb.neutra()] if pedido else ()), "R09")
                linha = self.ultima("R09", amb)
                self.assertEqual(linha.get("resultado"), "ok", "R09")
                for campo in ("caracteres", "imagens", "tokens_estimados"):
                    self.assertEqual(linha.get(campo), esperado[campo], "R09: " + campo)
                if pedido:
                    self.assertIs(linha.get("pedido"), True, "R17: pedido no histórico")
                    self.assertEqual(linha.get("rodada"), "pedido", "R17")
                else:
                    self.assertEqual(linha.get("volume_pendente"), esperado["tokens_estimados"], "R09")
                    self.assertEqual(amb.chamadas(), [], "R09: a verificação chamou o redator")
                    # Na 1ª verificação, a conversa só ganha a cópia de R58, sem os documentos do redator.
                    self.assertFalse(c.d(3).exists() or c.d(7).exists(), "R09: a verificação gravou documentos")
                pendente = linha.get("volume_pendente")
                self.sucesso(amb.verificar(c.entrada()), "R09")
                linha = self.ultima("R09", amb)
                self.assertEqual(linha.get("resultado"), "sem linhas novas", "R09: a posição não foi gravada")
                self.assertFalse(linha.get("tokens_estimados"), "R09")
                self.assertEqual(linha.get("volume_pendente"), pendente, "R09")

    def volume_do_caso(self, c, origem):
        if c.superficie == "grok-build-editor" and AMBIENTE_U1.get("fonte_do_volume_do_editor") == "banco":
            banco = c.amb.casa / ".grok" / "agent-host-daemon" / "sessions" / c.conversa / "session.sqlite"
            return volume_esperado(banco, "grok-build-editor")
        return volume_esperado(origem, c.superficie)

    def test_R09_parte_nova_e_arquivo_reescrito(self):
        """T09: a 2ª verificação soma só as linhas acrescentadas. Com o arquivo reescrito menor que a posição, a
        verificação recomeça do início (caso de borda)."""
        c = self.amb.instala("s1")
        self.sucesso(self.amb.verificar(c.entrada()), "R09")
        primeiro = self.ultima("R09").get("tokens_estimados")
        tamanho = c.historico.stat().st_size
        self.amb.acrescenta_claude(c.conversa, registros_de(CASOS / "b1" / "s1" / "segunda-rodada.jsonl"))
        esperado = volume_esperado(c.historico, "claude-code", desde=tamanho)
        self.sucesso(self.amb.verificar(c.entrada()), "R09")
        linha = self.ultima("R09")
        self.assertEqual(linha.get("tokens_estimados"), esperado["tokens_estimados"], "R09: só a parte nova")
        self.assertEqual(linha.get("volume_pendente"), (primeiro or 0) + esperado["tokens_estimados"], "R09")
        registros = registros_de(CASOS / "b1" / "s1" / "historico.jsonl")[:2]
        self.amb.grava_claude(c.conversa, registros)
        reescrito = volume_esperado(c.historico, "claude-code")
        self.sucesso(self.amb.verificar(c.entrada()), "R09")
        linha = self.ultima("R09")
        self.assertEqual(linha.get("tokens_estimados"), reescrito["tokens_estimados"], "R09: arquivo reescrito")

    def test_R09_bloco_de_imagem_desconhecido_conta_como_texto(self):
        """T09, caso de borda: um bloco de imagem que o adaptador não reconhece conta os caracteres como texto, e
        não como imagem, e a verificação não para por formato."""
        texto = [{"type": "text", "text": "Veja a figura."}]
        bloco = {"type": "image_ref", "source": {"kind": "file", "path": "/tmp/projeto-teste/figura.png"}}
        medidas = []
        for n, conteudo in enumerate((texto, texto + [bloco])):
            amb = self.novo_ambiente()
            sessao = "aaaa0909-0000-4000-8000-00000000000%d" % n
            c = amb.conversa_claude(sessao, [usuario("u%d" % n, conteudo, "2026-03-14T15:00:00.000Z")])
            self.sucesso(amb.verificar(c.entrada()), "R09")
            linha = self.ultima("R09", amb)
            self.assertEqual(linha.get("resultado"), "ok", "R09: bloco desconhecido parou a verificação")
            medidas.append(linha)
        self.assertGreater(medidas[1].get("caracteres") or 0, medidas[0].get("caracteres") or 0,
                           "R09: os caracteres do bloco desconhecido não contaram como texto")
        self.assertEqual(medidas[1].get("imagens"), medidas[0].get("imagens"), "R09: o bloco desconhecido contou como imagem")

    def test_R09_lista_na_fila_e_tipo_desconhecido_calculados_a_mao(self):
        """T09, casos de borda calculados à mão, sem o programa de referência (G04). No Claude Code, o `prompt` de um
        comando na fila em lista de blocos conta o texto dos blocos ("Novo", 4 caracteres) e cada imagem, e um bloco de
        tipo desconhecido conta os textos dele ("xxxxxxxxx", 9). No Codex, um item de mensagem de tipo desconhecido
        conta os textos dele ("yyyyyyy", 7) e não como imagem."""
        amb = self.novo_ambiente()
        sessao = "aaaa0909-0000-4000-8000-0000000000f1"
        fila = {"type": "attachment", "uuid": "f1", "timestamp": "2026-03-14T15:00:00.000Z",
                "attachment": {"type": "queued_command", "prompt": [{"type": "text", "text": "Novo"},
                                                                    {"type": "image", "source": {"data": "AAAA"}}]}}
        desconhecido = usuario("f2", [{"type": "image_ref", "source": "xxxxxxxxx"}], "2026-03-14T15:00:01.000Z")
        c = amb.conversa_claude(sessao, [fila, desconhecido])
        self.sucesso(amb.verificar(c.entrada()), "R09")
        linha = self.ultima("R09", amb)
        self.assertEqual((linha.get("caracteres"), linha.get("imagens"), linha.get("tokens_estimados")),
                         (13, 1, 5006), "R09: Claude Code, 13 caracteres e 1 imagem, 13 ÷ 2,2 = 6 mais 5.000")
        referencia = volume_esperado(c.historico, "claude-code")
        self.assertEqual((referencia["caracteres"], referencia["imagens"], referencia["tokens_estimados"]),
                         (13, 1, 5006), "R09: dev/aceite/volume.py diverge da conta à mão no Claude Code")
        amb = self.novo_ambiente()
        conversa = "019c0000-0000-7000-8000-0000000000f2"
        rollout = amb.grava_rollout(amb.rollout_codex(conversa), conversa, [
            {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Oi"},
                                                            {"type": "input_audio_ref", "ref": "yyyyyyy"}]}])
        self.sucesso(amb.verificar(entrada_b5("codex.json", amb, conversa=conversa, historico=rollout)), "R09")
        linha = self.ultima("R09", amb)
        self.assertEqual((linha.get("caracteres"), linha.get("imagens"), linha.get("tokens_estimados")),
                         (9, 0, 3), "R09: Codex, 2 + 7 caracteres, 9 ÷ 3,5 = 3")
        referencia = volume_esperado(rollout, "codex")
        self.assertEqual((referencia["caracteres"], referencia["imagens"], referencia["tokens_estimados"]),
                         (9, 0, 3), "R09: dev/aceite/volume.py diverge da conta à mão no Codex")
        # No editor do Grok Build e no Antigravity, o bloco e o campo de tipo desconhecido contam os textos deles
        # ("ABCD", 4 caracteres, 4 ÷ 3,5 = 2), no programa de referência como no programa (marca `criterios-v3.0.0-13`).
        pasta = Path(amb.raiz) / "desconhecidos"
        pasta.mkdir()
        editor = pasta / "editor.jsonl"
        editor.write_text(json.dumps({"role": "assistant", "message": {"content": [{"type": "novo", "dado": "ABCD"}]}}) + "\n",
                          encoding="utf-8")
        antigravity = pasta / "antigravity.jsonl"
        antigravity.write_text(json.dumps({"type": "GENERIC", "step_index": 1, "content": {"partes": ["ABCD"]}}) + "\n",
                               encoding="utf-8")
        for caminho, superficie in ((editor, "grok-build-editor"), (antigravity, "antigravity")):
            referencia = volume_esperado(caminho, superficie)
            self.assertEqual((referencia["caracteres"], referencia["imagens"], referencia["tokens_estimados"]),
                             (4, 0, 2), "R09: dev/aceite/volume.py não conta o tipo desconhecido em " + superficie)

    def test_R09_referencia_le_banco_com_sinais_no_caminho(self):
        """T09, caso de borda do programa de referência: o banco SQLite em uma pasta com `#`, `?` e `%` no nome é
        lido pelo caminho inteiro, com a conta à mão ("Oi", 2 caracteres, 2 ÷ 3,5 = 1)."""
        pasta = Path(self.amb.raiz) / "a#b?c%d"
        pasta.mkdir()
        banco = pasta / "session.sqlite"
        con = sqlite3.connect(str(banco))
        con.execute("CREATE TABLE cursorDiskKV (key TEXT, value BLOB)")
        con.execute("INSERT INTO cursorDiskKV VALUES (?, ?)", ("m1", json.dumps({"role": "user", "content": "Oi"})))
        con.commit()
        con.close()
        referencia = volume_esperado(banco, "grok-build-terminal")
        self.assertEqual((referencia["caracteres"], referencia["tokens_estimados"]), (2, 1), "R09: banco com sinais")

    def test_R09_historico_do_codex_comprimido(self):
        """T09, caso de borda: com o `transcript_path` do Codex comprimido, a verificação conta o volume pelos
        registros que o app-server devolve (C13), sem parar por formato."""
        if "s2" not in casos_b1():
            self.fail("R09: caso B1 de S2 ausente")
        c = self.amb.instala("s2")
        c.rollout.write_bytes(b"\x28\xb5\x2f\xfd" + bytes(range(256)) * 4)
        self.sucesso(self.amb.verificar(c.entrada()), "R09")
        linha = self.ultima("R09")
        self.assertEqual(linha.get("resultado"), "ok", "R09: o arquivo comprimido parou a verificação")
        leituras = [l for l in self.amb.rpc() if l.get("method") in ("thread/read", "thread/turns/list",
                                                                     "thread/items/list")]
        self.assertTrue(leituras, "R09: a verificação não leu os registros pelo app-server")
        self.assertTrue(all((l.get("params") or {}).get("threadId") == c.conversa for l in leituras),
                        "R09: leitura de outra conversa no app-server")
        # Piso pelos registros do app-server (C13): o texto das mensagens do usuário e da IA e as imagens anexadas,
        # que R09 sempre conta. Os 1.028 bytes comprimidos lidos como texto dariam bem menos que isso.
        caracteres, imagens = 0, 0
        for turno in json_de(c.caso["pasta"] / c.caso["app_server"])["turns"]:
            for item in turno["items"]:
                if item["type"] == "agentMessage":
                    caracteres += len(item.get("text", ""))
                elif item["type"] == "userMessage":
                    for bloco in item.get("content", []):
                        if bloco.get("type") == "text":
                            caracteres += len(bloco["text"])
                        else:
                            imagens += 1
        piso = -(-caracteres * 10 // 35) + 5000 * imagens
        self.assertGreaterEqual(linha.get("tokens_estimados") or 0, piso,
                                "R09: volume abaixo do texto e das imagens que o app-server devolve")

    def test_R10_historico_de_50_mb_com_1_mb_novo(self):
        """T10: com um histórico de 50 MB e 1 MB novo, a verificação termina em até 1 segundo, com a espera de C12
        zerada, e usa até 100 MB de memória."""
        texto = "registro sintético de volume " * 30
        linha = lambda n: json.dumps(usuario("v%07d" % n, texto, "2026-03-14T15:00:00.000Z"), ensure_ascii=False)
        caminho = self.amb.grava_claude(CONVERSA_B5, [usuario("v0", "início", "2026-03-14T15:00:00.000Z")])
        with caminho.open("a", encoding="utf-8") as f:
            n = 0
            while f.tell() < 50 * 1024 * 1024:
                n += 1
                f.write(linha(n) + "\n")
        self.amb.configura(limite_tokens=10 ** 12)
        entrada = entrada_b5("claude-code.json", self.amb, conversa=CONVERSA_B5, historico=caminho)
        self.sucesso(self.amb.verificar(entrada, escala="0"), "R10")
        inicio_novo = caminho.stat().st_size
        with caminho.open("a", encoding="utf-8") as f:
            while f.tell() < inicio_novo + 1024 * 1024:
                n += 1
                f.write(linha(n) + "\n")
        medidor = ("import resource, subprocess, sys, time\n"
                   "inicio = time.monotonic()\n"
                   "r = subprocess.run(sys.argv[1:])\n"
                   "duracao = time.monotonic() - inicio\n"
                   "uso = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss\n"
                   "print(duracao, uso * (1 if sys.platform == 'darwin' else 1024), r.returncode)\n")
        r = subprocess.run([sys.executable, "-c", medidor, sys.executable, str(EXECUTAR), "verificar",
                            "--entrada", str(self.amb.arquivo_de_entrada(entrada))], capture_output=True, text=True,
                           env=self.amb.ambiente(escala="0"), cwd=str(self.amb.raiz))
        duracao, memoria, codigo = r.stdout.split()
        self.assertEqual(int(codigo), 0, "R10: " + r.stderr)
        self.assertLessEqual(float(duracao), 1.0, "R10: duração em segundos")
        self.assertLessEqual(int(memoria), 100 * 1024 * 1024, "R10: memória em bytes")
        esperado = volume_esperado(caminho, "claude-code", desde=inicio_novo)
        self.assertEqual(self.ultima("R10").get("tokens_estimados"), esperado["tokens_estimados"], "R10")

    def test_R11_rodada_pelo_limite_zera_o_volume(self):
        """T11: acima do limite, a verificação faz a rodada no mesmo processo, e o volume pendente volta a 0."""
        c = self.amb.instala("s1")
        self.sucesso(self.amb.rodada(c), "R11")
        linha = self.ultima("R11")
        self.assertEqual(linha.get("rodada"), "limite", "R11")
        self.assertEqual(linha.get("limite"), 1, "R11: limite efetivo da pasta")
        self.rodada_concluida("R11", conversa=c)
        tamanho = c.historico.stat().st_size
        self.amb.acrescenta_claude(c.conversa, registros_de(CASOS / "b1" / "s1" / "segunda-rodada.jsonl"))
        self.amb.configura(limite_tokens=10 ** 9)
        self.sucesso(self.amb.verificar(c.entrada()), "R11")
        novo = volume_esperado(c.historico, "claude-code", desde=tamanho)["tokens_estimados"]
        linha = self.ultima("R11")
        self.assertEqual(linha.get("volume_pendente"), novo, "R11: o volume pendente não voltou a 0 depois da rodada")
        self.assertFalse(linha.get("rodada"), "R11: rodada abaixo do limite")

    def test_R11_depois_de_uma_falha_espera_30_minutos(self):
        """T11: depois de uma rodada que falhou, a próxima rodada pelo limite só começa 30 minutos depois da falha,
        na escala de tempo de C31."""
        c = self.amb.instala("s1")
        falha, neutra = self.amb.resposta("falha"), self.amb.neutra()
        r = self.amb.rodada(c, respostas=[falha, neutra], escala="0.001")
        self.assertNotEqual(r.returncode, 2, "R11")
        self.assertEqual(len(self.amb.chamadas()), 1, "R11")
        self.assertTrue(any(l.get("resultado") == TEXTO["res_falhou"] for l in self.amb.rodadas()), "R11")
        self.amb.acrescenta_claude(c.conversa, [usuario("depois-da-falha", "Mensagem logo depois da falha.",
                                                        "2026-03-14T15:30:00.000Z")])
        self.amb.verificar(c.entrada(), respostas=[falha, neutra], escala="0.001")
        self.assertEqual(len(self.amb.chamadas()), 1, "R11: rodada pelo limite antes de 30 minutos da falha")
        time.sleep(2.0)
        self.amb.acrescenta_claude(c.conversa, [usuario("bem-depois", "Mensagem 30 minutos depois.",
                                                        "2026-03-14T16:10:00.000Z")])
        self.sucesso(self.amb.verificar(c.entrada(), respostas=[falha, neutra], escala="0.001"), "R11")
        self.assertEqual(len(self.amb.chamadas()), 2, "R11: a rodada não voltou depois de 30 minutos")
        self.rodada_concluida("R11", conversa=c)

    def test_R12_uma_verificacao_por_conversa(self):
        """T12: com uma rodada em andamento, a verificação nova sai com `em andamento` sem mudar a posição, e as linhas
        dela entram depois, contadas 1 vez."""
        c = self.amb.instala("s1")
        self.amb.limite_baixo(1)
        lenta = self.amb.resposta_objeto({"neutra": IDIOMA, "espera_segundos": 200}, "lenta")
        respostas = [lenta, self.amb.neutra()]
        primeira = self.amb.inicia_verificar(c.entrada(), respostas=respostas)
        self.assertTrue(espera(lambda: self.amb.chamadas(), 20), "R12: a 1ª rodada não chamou o redator")
        self.amb.acrescenta_claude(c.conversa, registros_de(CASOS / "b1" / "s1" / "segunda-rodada.jsonl"))
        r = self.amb.verificar(c.entrada(), respostas=respostas)
        self.assertNotEqual(r.returncode, 2, "R12")
        self.assertEqual(self.ultima("R12").get("resultado"), "em andamento", "R12")
        primeira.wait(60)
        self.amb.verificar(c.entrada(), respostas=respostas)
        total = sum(l.get("tokens_estimados") or 0 for l in self.linhas("verificacao", conversa=c.conversa))
        self.assertEqual(total, volume_esperado(c.historico, "claude-code")["tokens_estimados"],
                         "R12: linhas perdidas ou contadas 2 vezes")

    def test_R13_disparos_duplicados(self):
        """T13: 2 disparos para o mesmo turno, seguidos ou ao mesmo tempo, não somam o volume 2 vezes nem copiam a
        mesma mensagem 2 vezes."""
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                origem = c.rollout if c.superficie == "codex" else c.historico
                processos = [amb.inicia_verificar(c.entrada()) for _ in range(2)]
                for p in processos:
                    p.wait(60)
                    self.assertNotEqual(p.returncode, 2, "R13")
                amb.verificar(c.entrada())
                linhas = self.linhas("verificacao", amb, c.conversa)
                self.assertEqual(sum(l.get("tokens_estimados") or 0 for l in linhas),
                                 self.volume_do_caso(c, origem)["tokens_estimados"], "R13: volume somado 2 vezes")
                self.assertIn(linhas[-1].get("resultado"), ("sem linhas novas", "em andamento"), "R13")
                amb.limite_baixo(1)
                for _ in range(2):
                    amb.verificar(c.entrada(), respostas=[amb.neutra()])
                texto = le(c.d(2)) if c.d(2).is_file() else ""
                ids = [l for l in texto.splitlines() if l.startswith("## M")]
                self.assertTrue(ids, "R13: documento 2 ausente")
                self.assertEqual(len(ids), len(set(ids)), "R13: mensagem copiada 2 vezes")
                esperado = c.caso.get("esperado")
                if esperado:
                    corpo = sem_hora_do_historico(texto[texto.index("## M1-"):], c.caso)
                    self.assertEqual(corpo, le(c.caso["pasta"] / esperado.format(idioma=IDIOMA)),
                                     "R13")

    def test_R14_historico_ausente_desligado_ou_de_formato_alterado(self):
        """T14: histórico que não existe, `transcript_path` nulo e formato que o leitor não reconhece. A verificação
        não soma volume, não grava nos documentos e grava o motivo."""
        b5 = json_de(CASOS / "b5" / "caso.json")
        for nome in ("claude-sem-historico.json", "claude-session-title.json", "editor-historico-nulo.json"):
            with self.subTest(entrada=nome):
                amb = self.novo_ambiente()
                amb.limite_baixo(1)
                r = amb.verificar(entrada_b5(nome, amb, conversa=CONVERSA_B5), respostas=[amb.neutra()])
                self.assertNotEqual(r.returncode, 2, "R14")
                linhas = self.linhas("verificacao", amb)
                self.assertEqual([l.get("resultado") for l in linhas], [b5["invalidas"][nome]], "R14")
                self.assertFalse(linhas[0].get("tokens_estimados"), "R14")
                self.assertFalse(amb.doc.exists(), "R14")
                self.assertEqual(amb.chamadas(), [], "R14")
        for nome in casos_b1():
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                altera_formato(amb, c)
                amb.limite_baixo(1)
                r = amb.verificar(c.entrada(), respostas=[amb.neutra()])
                self.assertNotEqual(r.returncode, 2, "R14")
                linha = self.ultima("R14", amb)
                self.assertEqual(linha.get("resultado"), "formato do histórico não reconhecido", "R14")
                self.assertFalse(linha.get("tokens_estimados"), "R14")
                self.assertFalse(amb.doc.exists(), "R14: documentos gravados com formato não reconhecido")

    def test_R15_nunca_sai_com_2_nem_pede_para_continuar(self):
        """T15: o gatilho e a verificação, com as entradas do caso B5, entrada vazia, JSON inválido, interrupção em
        cada etapa e erro interno, nunca saem com código 2 nem escrevem pedido à ferramenta. O gatilho só escreve
        na saída padrão no Antigravity, com o `decision` do Stop que deixa o turno terminar, e no Codex, com o objeto
        JSON vazio que o Stop pede (C03)."""
        b5 = json_de(CASOS / "b5" / "caso.json")
        nomes = b5["validas"] + list(b5["invalidas"])
        entradas = [entrada_b5(n, self.amb, conversa=CONVERSA_B5, historico=self.amb.raiz / "h.jsonl") for n in nomes]
        saidas = [{"decision": "stop"} if n == "antigravity.json" else {} if n == "codex.json" else "" for n in nomes]
        self.assertIn({"decision": "stop"}, saidas, "R15: caso B5 do Antigravity")
        self.assertIn({}, saidas, "R15: caso B5 do Codex")
        entradas += ["", "{", "[]", "null"]
        saidas += ["", "", "", ""]
        for entrada, saida in zip(entradas, saidas):
            r = self.amb.gatilho(entrada)
            self.assertNotEqual(r.returncode, 2, "R15")
            if saida != "":
                self.assertEqual(json.loads(r.stdout), saida, "R15: saída do gatilho do Antigravity e do Codex")
            else:
                self.assertEqual(r.stdout, "", "R15: saída do gatilho com a entrada %r" % (entrada,))
            r = self.amb.verificar(entrada)
            self.assertNotEqual(r.returncode, 2, "R15")
            self.assertEqual(pedidos_na_saida(r.stdout), [], "R15")
        # Asserção positiva (G04): o gatilho gravou a linha de cada entrada válida no registro de verificações.
        self.assertGreaterEqual(len(self.linhas("gatilho")), len(b5["validas"]),
                                "R15: o gatilho não gravou as linhas no registro de verificações")
        arquivo = self.amb.raiz / "dados-em-arquivo"
        arquivo.write_text("não é pasta\n", encoding="utf-8")
        c = self.amb.instala("s1")
        for extra in ({"HOPPER_DOCUMENTATION_DADOS": str(arquivo)},):
            for comando in ("gatilho", "verificar"):
                r = (self.amb.gatilho(c.entrada(), extra=extra) if comando == "gatilho"
                     else self.amb.verificar(c.entrada(), extra=extra))
                self.assertNotEqual(r.returncode, 2, "R15: erro interno em " + comando)
                self.assertEqual(pedidos_na_saida(r.stdout), [], "R15")
                if comando == "gatilho":
                    self.assertEqual(r.stdout, "", "R15")
        for etapa in ("meio-da-copia", "depois-da-copia", "depois-do-diario", "meio-da-gravacao"):
            amb = self.novo_ambiente()
            c = amb.instala("s1")
            r = amb.rodada(c, extra={"HOPPER_DOCUMENTATION_INTERROMPER_EM": etapa})
            self.assertNotEqual(r.returncode, 2, "R15: interrupção " + etapa)
            self.assertEqual(pedidos_na_saida(r.stdout), [], "R15")
        time.sleep(1)  # as verificações iniciadas pelos gatilhos terminam antes da limpeza do ambiente


def parar(amb, c, minutos=31):
    """Recua a hora da última linha nova no estado da conversa (C06), como se ela estivesse parada há `minutos`."""
    caminho = amb.dados / "conversas" / ("%s-%s.json" % (c.superficie, c.conversa))
    estado = json.loads(caminho.read_text(encoding="utf-8"))
    estado["atividade"] = time.time() - minutos * 60
    caminho.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")


class ConversaParada(CasoDeAceite):
    def rodadas_de(self, c):
        return [(l.get("acionamento"), l.get("etapa"), l.get("resultado")) for l in self.amb.rodadas()
                if l.get("conversa") == c.conversa]

    def pendente(self, c):
        return json_de(self.amb.dados / "conversas" / ("%s-%s.json" % (c.superficie, c.conversa))).get("pendente")

    def test_R59_conversa_parada_ganha_1_rodada(self):
        """T59: a conversa parada há 30 minutos com volume pendente ganha 1 rodada de acionamento `parada` na
        verificação de outra conversa da conta, de outra pasta. Com 5.000 tokens pendentes ou mais, a rodada chama o
        redator e zera o volume. Abaixo disso, só copia o documento 2, e o volume continua. A conversa ainda ativa fica
        como está, e a conversa parada não ganha outra rodada sem linha nova."""
        amb = self.amb
        grande = amb.instala("s1")
        self.sucesso(amb.verificar(grande.entrada()), "R59")
        self.assertGreaterEqual(self.pendente(grande), 5000, "R59: o caso S1 não passa do piso")
        curta = amb.conversa_claude("cccc5959-0000-4000-8000-000000000059",
                                    [usuario("c1", "Oi.", "2026-03-14T15:00:00.000Z")])
        self.sucesso(amb.verificar(curta.entrada()), "R59")
        amb.acrescenta_claude(curta.conversa, [assistente("c2", "Olá.", "2026-03-14T15:00:05.000Z")])
        self.sucesso(amb.verificar(curta.entrada()), "R59")
        self.assertEqual([m[0] for m in mensagens(le(curta.d(2)))], [curta.M(1)], "R59: cópia fora de R58")
        terceira = amb.raiz / "terceiro-projeto"
        terceira.mkdir()
        outra = amb.conversa_claude("dddd5959-0000-4000-8000-000000000059",
                                    [usuario("d1", "Outra conversa.", "2026-03-14T15:00:00.000Z")], pasta_do_projeto=terceira)
        self.sucesso(amb.verificar(outra.entrada()), "R59")
        self.assertFalse([r for c in (grande, curta) for r in self.rodadas_de(c) if r[0] == "parada"],
                         "R59: rodada de conversa ainda ativa")
        parar(amb, grande)
        parar(amb, curta)
        pendente_da_curta = self.pendente(curta)
        resposta = amb.resposta(grande.caso["resposta"], conversa=grande)
        amb.acrescenta_claude(outra.conversa, [usuario("d2", "Mais uma.", "2026-03-14T15:40:00.000Z")], terceira)
        self.sucesso(amb.verificar(outra.entrada(), respostas=[resposta]), "R59")
        self.assertEqual(self.rodadas_de(grande)[-2:], [("parada", "copia", TEXTO["res_nada_novo"]),
                                                       ("parada", "escrita", TEXTO["res_concluida"])],
                         "R59: rodada com o redator acima do piso")
        self.assertTrue(grande.d(7).is_file(), "R59: documento 7")
        self.assertEqual(self.pendente(grande), 0, "R59: volume da conversa documentada")
        self.assertEqual(len(amb.chamadas()), 1, "R59: chamadas ao redator")
        self.assertEqual(self.rodadas_de(curta)[-1], ("parada", "copia", TEXTO["res_concluida"]),
                         "R59: cópia abaixo do piso")
        self.assertEqual([m[0] for m in mensagens(le(curta.d(2)))], [curta.M(1), curta.M(2)], "R59: documento 2")
        self.assertFalse(curta.d(7).exists(), "R59: redator abaixo do piso")
        self.assertEqual(self.pendente(curta), pendente_da_curta, "R59: volume abaixo do piso")
        antes = len(amb.rodadas())
        amb.acrescenta_claude(outra.conversa, [usuario("d3", "Ainda outra.", "2026-03-14T15:50:00.000Z")], terceira)
        self.sucesso(amb.verificar(outra.entrada(), respostas=[resposta]), "R59")
        self.assertFalse([l for l in amb.rodadas()[antes:] if l.get("acionamento") == "parada"],
                         "R59: 2ª rodada na mesma parada")
        self.assertEqual(len(amb.chamadas()), 1, "R59")
        amb.acrescenta_claude(curta.conversa, [usuario("c3", "Voltei.", "2026-03-14T16:30:00.000Z")])
        self.sucesso(amb.verificar(curta.entrada()), "R59")
        parar(amb, curta)
        amb.acrescenta_claude(outra.conversa, [usuario("d4", "De novo.", "2026-03-14T17:10:00.000Z")], terceira)
        self.sucesso(amb.verificar(outra.entrada()), "R59")
        self.assertEqual(self.rodadas_de(curta)[-1], ("parada", "copia", TEXTO["res_concluida"]),
                         "R59: a parada depois da linha nova não ganhou rodada")
        self.assertEqual([m[0] for m in mensagens(le(curta.d(2)))], [curta.M(n) for n in (1, 2, 3)], "R59")


if __name__ == "__main__":
    unittest.main()
