"""Testes de aceite T56 e T57 (executáveis e comando `config`). Critério congelado de U2 (SPEC.md, seção 5.6,
decisão C23, Anexo E e Anexo I).

T56 confere a ordem de busca dos executáveis do Anexo I pelo comando `config` e pelo registro de rodadas. Os itens 4
a 6 da ordem são caminhos do sistema que os testes não criam: quando a máquina tem um deles, o teste espera esse
caminho no lugar de `não encontrado`. T57 confere as linhas do comando `config`, 1 por linha, na ordem do Anexo E,
inclusive o redator de cada ferramenta e os motivos dos valores inválidos de `redatores` (C23, J22). No pacote em
inglês, que traduz o texto fixo, os testes conferem os valores na mesma ordem.
"""
import datetime
import json
import unittest

from apoio import (CASOS, ESFORCO, EXECUTAVEIS, MODELOS, TEXTO, CasoDeAceite, caminhos_do_sistema, caso, casos_b1,
                   entrada_b5, espera, json_de)

# Ordem dos valores do campo `superficie` na tabela do registro de verificações (Anexo E).
SUPERFICIES_DO_REGISTRO = ["claude-code", "codex", "grok-build-terminal", "grok-build-editor", "antigravity"]
LIMITE_PADRAO = 150000
VALORES_EN = {"não encontrado": "not found", "nunca": "never"}
FABRICANTE_DO_EXECUTAVEL = {"claude": "anthropic", "codex": "openai", "grok": "xai", "agy": "google"}
# Pasta de dados, idioma e limite vêm antes dos executáveis (Anexo E).
ANTES_DOS_EXECUTAVEIS = 3
LINHAS_FIXAS = ANTES_DOS_EXECUTAVEIS + 2 * len(EXECUTAVEIS) + len(SUPERFICIES_DO_REGISTRO)


def redator_padrao(nome, modelo=None, esforco=ESFORCO):
    """Linha do redator do Anexo E: `<modelo>, esforço <esforço>`, ou só o modelo no `agy`."""
    modelo = modelo or MODELOS[FABRICANTE_DO_EXECUTAVEL[nome]]
    return modelo if nome == "agy" else TEXTO["linha_redator"].format(modelo=modelo, esforco=esforco)


def linhas_de(r):
    return [l.rstrip() for l in (r.stdout or "").splitlines() if l.strip()]


def numero(texto):
    """Número da linha de limite, aceitando separador de milhar."""
    return int(texto.replace(".", "").replace(",", "").replace(" ", "").replace(" ", ""))


class Config(CasoDeAceite):
    def config(self, amb, pasta=None, cwd=None, path=None):
        args = ["config"] + (["--pasta", str(pasta)] if pasta is not None else [])
        r = amb.roda(*args, cwd=cwd, extra={"PATH": path} if path is not None else None)
        self.sucesso(r, "R57")
        return linhas_de(r)

    def valor(self, linhas, prefixo, requisito, indice=None):
        """Valor da linha que começa pelo prefixo do Anexo E. No pacote em inglês, o valor da linha `indice`."""
        if TEXTO["config"]:
            achadas = [l[len(prefixo):] for l in linhas if l.startswith(prefixo)]
            self.assertEqual(len(achadas), 1, "%s: linha '%s' em %r" % (requisito, prefixo, linhas))
            return achadas[0]
        self.assertGreater(len(linhas), indice, "%s: linhas %r" % (requisito, linhas))
        self.assertIn(": ", linhas[indice], requisito)
        return linhas[indice].split(": ", 1)[1]

    def fixo(self, valor):
        return valor if TEXTO["config"] else VALORES_EN.get(valor, valor)

    def limite(self, linhas, pasta, requisito):
        c = TEXTO["config"]
        if c:
            prefixo = c["limite"].format(pasta=pasta, n="").rsplit(" ", 2)[0]
            texto = self.valor(linhas, prefixo + " ", requisito)
            self.assertTrue(texto.endswith(" tokens"), requisito + ": " + texto)
            return numero(texto[:-len(" tokens")])
        texto = self.valor(linhas, None, requisito, 2)
        self.assertIn(str(pasta), linhas[2], requisito)
        return numero(texto.split(" ")[0])

    def executavel(self, linhas, nome, requisito):
        c = TEXTO["config"]
        return self.valor(linhas, c["executavel"].format(nome=nome) if c else None, requisito,
                          ANTES_DOS_EXECUTAVEIS + EXECUTAVEIS.index(nome))

    def redator(self, linhas, nome, requisito):
        c = TEXTO["config"]
        return self.valor(linhas, c["redator"].format(nome=nome) if c else None, requisito,
                          ANTES_DOS_EXECUTAVEIS + len(EXECUTAVEIS) + EXECUTAVEIS.index(nome))

    def ultimo_gatilho(self, linhas, superficie, requisito):
        c = TEXTO["config"]
        return self.valor(linhas, c["gatilho"].format(superficie=superficie) if c else None, requisito,
                          ANTES_DOS_EXECUTAVEIS + 2 * len(EXECUTAVEIS) + SUPERFICIES_DO_REGISTRO.index(superficie))

    # --- R57 -------------------------------------------------------------------------------------------------------
    def test_R57_linhas_do_comando_config(self):
        """T57: sem configuração de limite e sem registro, `config --pasta` imprime a pasta de dados, o limite padrão,
        os 4 executáveis, os 4 redatores padrão e `nunca` para as 5 superfícies, 1 por linha e nessa ordem."""
        amb = self.amb
        linhas = self.config(amb, pasta=amb.projeto)
        self.assertEqual(len(linhas), LINHAS_FIXAS, "R57: %r" % linhas)
        c = TEXTO["config"]
        if c:
            self.assertEqual(linhas[0], c["dados"] + str(amb.dados), "R57")
            self.assertEqual(linhas[1], c["idioma"] + "pt-br", "R57")
            self.assertTrue(linhas[2].startswith(c["limite"].format(pasta=amb.projeto, n="").rsplit(" ", 2)[0]), "R57")
            antes = ANTES_DOS_EXECUTAVEIS
            for i, nome in enumerate(EXECUTAVEIS):
                self.assertTrue(linhas[antes + i].startswith(c["executavel"].format(nome=nome)), "R57: ordem %r" % linhas)
                self.assertTrue(linhas[antes + len(EXECUTAVEIS) + i].startswith(c["redator"].format(nome=nome)),
                                "R57: ordem %r" % linhas)
            for i, s in enumerate(SUPERFICIES_DO_REGISTRO):
                self.assertTrue(linhas[antes + 2 * len(EXECUTAVEIS) + i].startswith(c["gatilho"].format(superficie=s)),
                                "R57: ordem %r" % linhas)
        else:
            self.assertTrue(linhas[0].endswith(": " + str(amb.dados)), "R57")
            self.assertEqual(linhas[1], "Language: en", "R57")
        self.assertEqual(self.limite(linhas, amb.projeto, "R57"), LIMITE_PADRAO, "R57")
        for nome in EXECUTAVEIS:
            self.assertEqual(self.executavel(linhas, nome, "R57"), str(amb.bin / nome), "R57")
            self.assertEqual(self.redator(linhas, nome, "R57"), redator_padrao(nome), "R57: redator padrão de " + nome)
        for s in SUPERFICIES_DO_REGISTRO:
            self.assertEqual(self.ultimo_gatilho(linhas, s, "R57"), self.fixo("nunca"), "R57")

    def test_R57_redator_trocado_em_config(self):
        """T57 e C23: `redatores` troca o modelo e o esforço de cada ferramenta; um campo ausente mantém o padrão; o
        `agy` aceita só `modelo`; cada valor inválido mantém o padrão e aparece no fim, em 1 linha que nomeia o campo."""
        amb = self.amb
        amb.configura(redatores={"claude": {"modelo": "claude-opus-5-5", "esforco": "medium"},
                                 "grok": {"esforco": "xhigh"},
                                 "codex": {"modelo": "nome com espaço"},
                                 "agy": {"modelo": "gemini-5-modelo-sintetico", "esforco": "high"},
                                 "outra": {"modelo": "x"}})
        linhas = self.config(amb, pasta=amb.projeto)
        self.assertEqual(self.redator(linhas, "claude", "C23"), redator_padrao("claude", "claude-opus-5-5", "medium"),
                         "C23: modelo e esforço trocados")
        self.assertEqual(self.redator(linhas, "grok", "C23"), redator_padrao("grok", esforco="xhigh"),
                         "C23: só o esforço trocado")
        self.assertEqual(self.redator(linhas, "codex", "C23"), redator_padrao("codex"), "C23: modelo inválido")
        self.assertEqual(self.redator(linhas, "agy", "C23"), "gemini-5-modelo-sintetico", "C23: agy sem esforço")
        motivos = linhas[LINHAS_FIXAS:]
        c = TEXTO["config"]
        for campo in ("redatores.codex.modelo", "redatores.agy.esforco", "redatores.outra"):
            achadas = [l for l in motivos if campo in l]
            self.assertEqual(len(achadas), 1, "R57: motivo de %s em %r" % (campo, linhas))
            if c:
                self.assertTrue(achadas[0].startswith(c["motivo"]), "R57: " + achadas[0])
        self.assertEqual(len(motivos), 3, "R57: %r" % linhas)

    def test_R57_limite_efetivo_da_pasta(self):
        """T57 e C23: vale o limite da pasta mais longa de `limites_por_pasta` que contém a pasta do projeto; fora
        delas, `limite_tokens`; sem `--pasta`, a pasta atual; valor inválido usa o padrão."""
        amb = self.amb
        interna = amb.projeto / "sub" / "interna"
        vizinha = amb.raiz / (amb.projeto.name + "-vizinha")
        outra = amb.raiz / "outra"
        for p in (interna, vizinha, outra):
            p.mkdir(parents=True)
        amb.configura(limite_tokens=200000, limites_por_pasta={str(amb.projeto): 1000, str(amb.projeto / "sub"): 500})
        casos = [(amb.projeto, 1000), (amb.projeto / "sub", 500), (interna, 500), (vizinha, 200000), (outra, 200000)]
        for pasta, esperado in casos:
            with self.subTest(pasta=pasta.name):
                self.assertEqual(self.limite(self.config(amb, pasta=pasta), pasta, "R57"), esperado, "R57")
        with self.subTest(pasta="atual"):
            self.assertEqual(self.limite(self.config(amb, cwd=interna), interna, "R57"), 500, "R57: sem --pasta")
        with self.subTest(pasta="valor inválido"):
            amb.configura(limite_tokens="muito", limites_por_pasta={})
            self.assertEqual(self.limite(self.config(amb, pasta=outra), outra, "R57"), LIMITE_PADRAO, "C23")

    def test_R57_ultimo_gatilho_de_cada_superficie(self):
        """T57: a data do último gatilho de cada superfície vem das linhas `gatilho` do registro de verificações; uma
        superfície sem linha mostra `nunca`."""
        amb = self.amb
        modelo = {"tipo": "gatilho", "conversa": "", "duracao_ms": 10, "caracteres": 0, "imagens": 0,
                  "tokens_estimados": 0, "volume_pendente": 0, "limite": LIMITE_PADRAO, "pedido": False, "rodada": ""}
        linhas = [("2026-03-14T10:00:00+00:00", "gatilho", "claude-code"),
                  ("2026-03-15T08:30:00+00:00", "gatilho", "claude-code"),
                  ("2026-03-14T11:45:00+00:00", "gatilho", "codex"),
                  ("2026-03-16T09:15:00+00:00", "gatilho", "")]
        with (amb.dados / "verificacoes.jsonl").open("w", encoding="utf-8") as f:
            for data, tipo, superficie in linhas:
                f.write(json.dumps(dict(modelo, data=data, tipo=tipo, superficie=superficie)) + "\n")
        saida = self.config(amb, pasta=amb.projeto)
        claude = self.ultimo_gatilho(saida, "claude-code", "R57")
        self.assertIn("2026-03-15", claude, "R57: último gatilho do Claude Code")
        self.assertIn("08:30", claude, "R57")
        codex = self.ultimo_gatilho(saida, "codex", "R57")
        self.assertIn("2026-03-14", codex, "R57")
        self.assertIn("11:45", codex, "R57")
        for s in SUPERFICIES_DO_REGISTRO[2:]:
            self.assertEqual(self.ultimo_gatilho(saida, s, "R57"), self.fixo("nunca"), "R57: " + s)

    def test_R57_gatilho_real_aparece_no_config(self):
        """T57: depois de 1 gatilho com a entrada do caso B5 de cada superfície, `config` mostra a data dele."""
        amb = self.amb
        b5 = json_de(CASOS / "b5" / "caso.json")
        hoje = {datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)).date().isoformat()}
        historico = amb.raiz / "nao-existe" / "historico.jsonl"
        for nome in b5["validas"]:
            r = amb.gatilho(entrada_b5(nome, amb, conversa="019c0000-0000-7000-8000-0000000000e1",
                                       historico=historico))
            self.assertEqual(r.returncode, 0, "R57: gatilho " + nome)
        espera(lambda: len([l for l in amb.verificacoes() if l.get("tipo") == "verificacao"]) >= len(b5["validas"]),
               20)
        saida = self.config(amb, pasta=amb.projeto)
        for nome in b5["validas"]:
            superficie = nome[:-len(".json")]
            valor = self.ultimo_gatilho(saida, superficie, "R57")
            self.assertTrue(any(d in valor for d in hoje), "R57: %s mostra %r" % (superficie, valor))


class Executaveis(CasoDeAceite):
    def config(self, amb, path):
        r = amb.roda("config", "--pasta", str(amb.projeto), extra={"PATH": path})
        self.sucesso(r, "R56")
        return linhas_de(r)

    def escolhido(self, amb, nome, path):
        linhas = self.config(amb, path)
        c = TEXTO["config"]
        if c:
            prefixo = c["executavel"].format(nome=nome)
            achadas = [l[len(prefixo):] for l in linhas if l.startswith(prefixo)]
            self.assertEqual(len(achadas), 1, "R56: %r" % linhas)
            return achadas[0]
        indice = ANTES_DOS_EXECUTAVEIS + EXECUTAVEIS.index(nome)
        self.assertGreater(len(linhas), indice, "R56: %r" % linhas)
        self.assertIn(": ", linhas[indice], "R56")
        return linhas[indice].split(": ", 1)[1]

    def nao_encontrado(self):
        return TEXTO["config"]["nao_encontrado"] if TEXTO["config"] else "not found"

    def test_R56_ordem_de_busca_dos_executaveis(self):
        """T56: configuração, `PATH` recebido, `~/.local/bin`, caminhos do sistema e caminhos de U1, nessa ordem; um
        caminho da configuração que não existe passa para o seguinte; sem o `PATH` do terminal, a busca continua."""
        amb = self.amb
        do_path = amb.raiz / "do-path"
        sem_ferramentas = amb.raiz / "path-sem-ferramentas"
        sem_ferramentas.mkdir()
        for nome in EXECUTAVEIS:
            with self.subTest(executavel=nome):
                do_config = amb.instala_simulado(amb.raiz / "do-config" / nome)
                no_path = amb.instala_simulado(do_path / nome)
                local = amb.instala_simulado(amb.casa / ".local" / "bin" / nome)
                amb.configura(executaveis={nome: str(do_config)})
                self.assertEqual(self.escolhido(amb, nome, str(do_path)), str(do_config), "R56: item 1")
                amb.configura(executaveis={nome: str(amb.raiz / "nao-existe" / nome)})
                self.assertEqual(self.escolhido(amb, nome, str(do_path)), str(no_path), "R56: caminho que não existe")
                amb.configura(executaveis={})
                self.assertEqual(self.escolhido(amb, nome, str(do_path)), str(no_path), "R56: item 2")
                self.assertEqual(self.escolhido(amb, nome, str(sem_ferramentas)), str(local), "R56: item 3")
                local.unlink()
                sistema = [p for p in caminhos_do_sistema(nome, amb.casa) if p.exists()]
                if sistema:
                    esperado = str(sistema[0])
                else:
                    da_casa = [p for p in caminhos_do_sistema(nome, amb.casa) if amb.casa in p.parents]
                    if da_casa:
                        amb.instala_simulado(da_casa[0], nome)
                        esperado = str(da_casa[0])
                    else:
                        esperado = self.nao_encontrado()
                self.assertEqual(self.escolhido(amb, nome, str(sem_ferramentas)), esperado, "R56: itens 4 a 6")

    def test_R56_registro_de_rodadas_traz_o_executavel_usado(self):
        """T56: a rodada pelo limite acha o redator em `~/.local/bin` quando o `PATH` e a configuração não o trazem, e
        o caminho usado vai para o registro de rodadas."""
        feitos = set()
        for nome in casos_b1():
            c_caso = caso(nome)
            if not c_caso.get("resposta"):
                continue
            with self.subTest(caso=nome):
                amb = self.novo_ambiente()
                c = amb.instala(nome)
                exe = c.dados_superficie["executavel"]
                if exe in feitos:
                    continue
                feitos.add(exe)
                (amb.bin / exe).unlink()
                local = amb.instala_simulado(amb.casa / ".local" / "bin" / exe)
                amb.configura(limites_por_pasta={str(amb.projeto): 1}, executaveis={})
                r = amb.verificar(c.entrada(), respostas=[amb.resposta(c_caso["resposta"], conversa=c)])
                self.sucesso(r, "R56")
                self.assertTrue(amb.chamadas(), "R56: o redator não foi chamado")
                escritas = [l for l in amb.rodadas() if l.get("conversa") == c.conversa and l.get("etapa") == "escrita"]
                self.assertTrue(escritas, "R56: sem linha de escrita no registro de rodadas")
                self.assertEqual(escritas[-1].get("executavel"), str(local), "R56")


if __name__ == "__main__":
    unittest.main()
