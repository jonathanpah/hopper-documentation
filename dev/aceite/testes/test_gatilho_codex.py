"""Teste de aceite T63 (gatilho do Codex no hooks.json da conta). Critério da marca criterios-v3.0.0-18 (SPEC.md, R63
e C35).

O Codex aprova o gatilho de plugin pelo conteúdo da pasta do plugin, que muda a cada versão, e o gatilho da conta pelo
texto do comando. O comando `gatilho-codex` põe no hooks.json da conta o grupo de `hooks/codex.json`, com o caminho fixo
do link `atual`, para que a atualização do plugin não peça nova aprovação. Os textos esperados vêm do Anexo E.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

from apoio import IDIOMA, PACOTE, CasoDeAceite, entrada_b5, json_de, le

PROGRAMA_NO_LINK = Path(".local/share/hopper-documentation/atual/hopper-documentation/skills/hopper-documentation/"
                        "scripts/hopper_documentation.py")
COMANDO = ("python3 \"$HOME/.local/share/hopper-documentation/atual/hopper-documentation/skills/hopper-documentation/"
           "scripts/hopper_documentation.py\" gatilho")
GRUPO = {"hooks": [{"type": "command", "command": COMANDO, "timeout": 10}]}
COPIA = "hooks.json.antes-do-hopper-documentation"
OUTRO = {"hooks": [{"type": "command", "command": "python3 /opt/outro/gatilho.py", "timeout": 5}]}
TERCEIRO = {"matcher": "x", "hooks": [{"type": "command", "command": "echo fim"}]}
TEXTOS = {
    "pt-br": {
        "incluido": "Gatilho do Codex incluído em {arquivo}. Abra o Codex, entre em /hooks e aprove o gatilho 1 vez. "
                    "As próximas versões usam o mesmo gatilho e não pedem nova aprovação.",
        "ja_esta": "O gatilho do Codex já está em {arquivo}. Nada mudou.",
        "removido": "Gatilho do Codex removido de {arquivo}.",
        "ausente": "O gatilho do Codex não está em {arquivo}. Nada mudou.",
        "copia": "Cópia anterior: {copia}",
        "invalido": " não tem um JSON de gatilhos válido (",
        "nada_mudou": "Nada mudou.",
        "sem_programa": "O programa não está em {caminho}. Instale pela pasta fixa do README e rode de novo. "
                        "Nada mudou.",
    },
    "en": {
        "incluido": "Codex hook added to {arquivo}. Open Codex, go to /hooks and approve the hook once. "
                    "Later versions use the same hook and do not ask for approval again.",
        "ja_esta": "The Codex hook is already in {arquivo}. Nothing changed.",
        "removido": "Codex hook removed from {arquivo}.",
        "ausente": "The Codex hook is not in {arquivo}. Nothing changed.",
        "copia": "Previous copy: {copia}",
        "invalido": " does not hold valid hooks JSON (",
        "nada_mudou": "Nothing changed.",
        "sem_programa": "The program is not at {caminho}. Install from the fixed folder in the README and run again. "
                        "Nothing changed.",
    },
}
TX = TEXTOS[IDIOMA]


class GatilhoDoCodex(CasoDeAceite):
    def setUp(self):
        super().setUp()
        self.codex = self.amb.casa / ".codex"
        self.arquivo = self.codex / "hooks.json"

    def liga_atual(self, pasta=None):
        """O link `atual` da pasta fixa de instalação aponta para a pasta que contém o pacote em teste."""
        base = self.amb.casa / ".local" / "share" / "hopper-documentation"
        base.mkdir(parents=True, exist_ok=True)
        link = base / "atual"
        if link.is_symlink():
            link.unlink()
        link.symlink_to(pasta or self.amb.pacote.parent)
        return link

    def grava(self, valor, modo=0o644):
        self.codex.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(valor, ensure_ascii=False, indent=4) + "\n" if not isinstance(valor, str) else valor
        self.arquivo.write_text(texto, encoding="utf-8")
        self.arquivo.chmod(modo)
        return texto

    def roda(self, *args, extra=None):
        return self.amb.roda("gatilho-codex", *args, extra=extra)

    def test_R63_inclui_no_fim_preserva_e_nao_duplica(self):
        """T63: o grupo vai para o fim da lista Stop, as outras entradas e a posição delas ficam iguais, a cópia guarda
        o arquivo anterior e o modo do arquivo fica igual. Rodar de novo não muda nada."""
        self.liga_atual()
        original = {"outra_chave": 1, "hooks": {"PreToolUse": [TERCEIRO], "Stop": [OUTRO, TERCEIRO]}}
        texto = self.grava(original)
        r = self.roda()
        self.sucesso(r, "R63")
        self.assertEqual(r.stdout, "\n".join([TX["incluido"].format(arquivo=self.arquivo),
                                              TX["copia"].format(copia=self.codex / COPIA)]) + "\n", "R63")
        valor = json_de(self.arquivo)
        self.assertEqual(valor, {"outra_chave": 1, "hooks": {"PreToolUse": [TERCEIRO],
                                                             "Stop": [OUTRO, TERCEIRO, GRUPO]}}, "R63")
        self.assertEqual(GRUPO, json_de(self.amb.pacote / "hooks" / "codex.json")["hooks"]["Stop"][0],
                         "R63: o grupo vem de hooks/codex.json")
        self.assertEqual(le(self.codex / COPIA), texto, "R63: a cópia guarda o arquivo anterior")
        self.assertEqual(self.arquivo.stat().st_mode & 0o777, 0o644, "R63: o modo do arquivo fica igual")
        depois = le(self.arquivo)
        r = self.roda()
        self.sucesso(r, "R63")
        self.assertEqual(r.stdout, TX["ja_esta"].format(arquivo=self.arquivo) + "\n", "R63")
        self.assertEqual(le(self.arquivo), depois, "R63: a 2ª execução não muda o arquivo")

    def test_R63_remover_tira_so_o_comando_do_plugin(self):
        """T63: `--remover` tira só o comando deste plugin, mantém o resto e, sem o comando, não muda nada."""
        self.liga_atual()
        original = {"hooks": {"Stop": [OUTRO, GRUPO, TERCEIRO], "SessionStart": [TERCEIRO]}}
        self.grava(original)
        r = self.roda("--remover")
        self.sucesso(r, "R63")
        self.assertEqual(r.stdout, "\n".join([TX["removido"].format(arquivo=self.arquivo),
                                              TX["copia"].format(copia=self.codex / COPIA)]) + "\n", "R63")
        self.assertEqual(json_de(self.arquivo), {"hooks": {"Stop": [OUTRO, TERCEIRO], "SessionStart": [TERCEIRO]}},
                         "R63")
        depois = le(self.arquivo)
        r = self.roda("--remover")
        self.sucesso(r, "R63")
        self.assertEqual(r.stdout, TX["ausente"].format(arquivo=self.arquivo) + "\n", "R63")
        self.assertEqual(le(self.arquivo), depois, "R63")
        # Com o comando junto de outro no mesmo grupo, só ele sai.
        misto = {"hooks": [OUTRO["hooks"][0], GRUPO["hooks"][0]]}
        self.grava({"hooks": {"Stop": [misto]}})
        self.sucesso(self.roda("--remover"), "R63")
        self.assertEqual(json_de(self.arquivo), {"hooks": {"Stop": [OUTRO]}}, "R63")

    def test_R63_sem_arquivo_cria_e_respeita_codex_home(self):
        """T63: sem hooks.json, o comando cria o arquivo só com o grupo, sem cópia. `CODEX_HOME` muda a pasta."""
        self.liga_atual()
        pasta = self.amb.raiz / "outra-casa-do-codex"
        r = self.roda(extra={"CODEX_HOME": pasta})
        self.sucesso(r, "R63")
        arquivo = pasta / "hooks.json"
        self.assertEqual(r.stdout, TX["incluido"].format(arquivo=arquivo) + "\n", "R63")
        self.assertEqual(json_de(arquivo), {"hooks": {"Stop": [GRUPO]}}, "R63")
        self.assertFalse((pasta / COPIA).exists(), "R63: sem arquivo anterior, sem cópia")
        self.assertFalse(self.arquivo.exists(), "R63: com CODEX_HOME, nada vai para ~/.codex")

    def test_R63_troca_o_grupo_antigo_na_mesma_posicao(self):
        """T63: um grupo só com o comando deste plugin e outro tempo-limite é trocado na mesma posição, para não mudar
        a chave de aprovação dos gatilhos seguintes."""
        self.liga_atual()
        antigo = {"hooks": [{"type": "command", "command": COMANDO, "timeout": 3}]}
        self.grava({"hooks": {"Stop": [OUTRO, antigo, TERCEIRO]}})
        self.sucesso(self.roda(), "R63")
        self.assertEqual(json_de(self.arquivo), {"hooks": {"Stop": [OUTRO, GRUPO, TERCEIRO]}}, "R63")

    def test_R63_recusa_arquivo_invalido_e_programa_ausente(self):
        """T63: arquivo que não é JSON, `hooks` que não é objeto, `hooks.Stop` que não é lista e programa ausente no
        caminho fixo são recusados com código 1, sem gravar."""
        self.liga_atual()
        for texto in ("{nao e json", "[]", json.dumps({"hooks": []}), json.dumps({"hooks": {"Stop": {}}})):
            self.grava(texto)
            r = self.roda()
            self.assertEqual(r.returncode, 1, "R63: " + texto)
            self.assertIn(str(self.arquivo) + TX["invalido"], r.stdout, "R63: " + texto)
            self.assertTrue(r.stdout.rstrip().endswith(TX["nada_mudou"]), "R63: " + texto)
            self.assertEqual(le(self.arquivo), texto, "R63: " + texto)
            self.assertFalse((self.codex / COPIA).exists(), "R63: " + texto)
        self.arquivo.unlink()
        (self.amb.casa / ".local" / "share" / "hopper-documentation" / "atual").unlink()
        r = self.roda()
        self.assertEqual(r.returncode, 1, "R63")
        self.assertEqual(r.stdout, TX["sem_programa"].format(caminho=self.amb.casa / PROGRAMA_NO_LINK) + "\n", "R63")
        self.assertFalse(self.arquivo.exists(), "R63: sem o programa no caminho fixo, nada é gravado")

    def test_R63_comando_roda_o_programa_do_link_e_nao_muda_na_atualizacao(self):
        """T63: o comando do grupo, rodado pelo shell como o Codex roda, chega ao programa pelo link `atual` e responde
        como o gatilho do Codex. Depois de trocar o link para outra versão do pacote, o comando da nova versão acha o
        mesmo grupo e não muda o arquivo, então a aprovação do Codex continua valendo."""
        self.liga_atual()
        self.sucesso(self.roda(), "R63")
        depois = le(self.arquivo)
        entrada = json.dumps(entrada_b5("codex.json", self.amb, conversa="cccc0000-0000-4000-8000-0000000000c5",
                                        historico=self.amb.raiz / "rollout.jsonl"))
        ambiente = {"HOME": str(self.amb.casa), "PATH": str(self.amb.bin) + os.pathsep + "/usr/bin:/bin",
                    "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "HOPPER_DOCUMENTATION_RUN": "1",
                    "HOPPER_DOCUMENTATION_DADOS": str(self.amb.dados)}
        r = subprocess.run(["/bin/sh", "-c", COMANDO], input=entrada, capture_output=True, text=True, timeout=60,
                           env=ambiente)
        self.assertEqual(r.returncode, 0, "R63: " + r.stderr)
        self.assertEqual(r.stdout, "{}\n", "R63: a resposta do gatilho do Codex (C03)")
        nova = self.amb.raiz / "versao-nova"
        shutil.copytree(str(self.amb.pacote), str(nova / PACOTE.name))
        manifesto = nova / PACOTE.name / ".codex-plugin" / "plugin.json"
        valor = json_de(manifesto)
        valor["version"] = "99.0.0"
        manifesto.write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.liga_atual(nova)
        r = self.amb.roda("gatilho-codex", extra={"HOPPER_DOCUMENTATION_PACOTE": nova / PACOTE.name})
        self.sucesso(r, "R63")
        self.assertEqual(r.stdout, TX["ja_esta"].format(arquivo=self.arquivo) + "\n", "R63")
        self.assertEqual(le(self.arquivo), depois, "R63: a atualização não muda o gatilho aprovado")
