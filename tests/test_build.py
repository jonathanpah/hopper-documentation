"""Testes de `scripts/build.py` (SPEC.md, Anexo C, R48 e R50), numa cópia temporária dos 2 pacotes."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PACOTES = ("hopper-documentation-pt-br", "hopper-documentation-en")
SCRIPTS = "skills/hopper-documentation/scripts"


class Build(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="hopper-build-"))
        self.addCleanup(shutil.rmtree, str(self.raiz), True)
        (self.raiz / "scripts").mkdir()
        shutil.copy2(str(RAIZ / "scripts" / "build.py"), str(self.raiz / "scripts" / "build.py"))
        for pacote in PACOTES:
            shutil.copytree(str(RAIZ / pacote), str(self.raiz / pacote),
                            ignore=shutil.ignore_patterns("__pycache__"))

    def roda(self):
        r = subprocess.run([sys.executable, str(self.raiz / "scripts" / "build.py")], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def reprova(self, trecho):
        codigo, saida = self.roda()
        self.assertEqual(codigo, 1, saida)
        self.assertIn(trecho, saida)

    def test_pacotes_atuais_conferem(self):
        codigo, saida = self.roda()
        self.assertEqual(codigo, 0, saida)

    def test_arquivo_do_inventario_ausente(self):
        (self.raiz / PACOTES[1] / "hooks.json").unlink()
        self.reprova(PACOTES[1] + "/hooks.json: arquivo ausente")

    def test_arquivo_so_do_pacote_em_portugues_ausente(self):
        for nome in ("CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "SECURITY.md"):
            with self.subTest(nome=nome):
                caminho = self.raiz / PACOTES[0] / nome
                conteudo = caminho.read_bytes()
                caminho.unlink()
                self.reprova(PACOTES[0] + "/" + nome + ": arquivo ausente")
                caminho.write_bytes(conteudo)

    def test_scripts_diferentes(self):
        caminho = self.raiz / PACOTES[1] / SCRIPTS / "codex.py"
        caminho.write_text(caminho.read_text(encoding="utf-8") + "# outra linha\n", encoding="utf-8")
        self.reprova("codex.py")

    def test_arquivo_em_subpasta_de_scripts_so_em_um_pacote(self):
        subpasta = self.raiz / PACOTES[0] / SCRIPTS / "extra"
        subpasta.mkdir()
        (subpasta / "x.py").write_text("x = 1\n", encoding="utf-8")
        self.reprova("arquivos diferentes nos 2 pacotes")

    def test_so_a_linha_do_idioma_pode_mudar(self):
        caminho = self.raiz / PACOTES[1] / SCRIPTS / "hopper_documentation.py"
        texto = caminho.read_text(encoding="utf-8")
        self.assertIn('LANGUAGE = "en"', texto)
        codigo, saida = self.roda()
        self.assertEqual(codigo, 0, saida)
        caminho.write_text(texto.replace('ESFORCO = "high"', 'ESFORCO = "low"', 1), encoding="utf-8")
        self.reprova("hopper_documentation.py")

    def test_manifesto_com_nome_ou_versao_errados(self):
        caminho = self.raiz / PACOTES[1] / ".cursor-plugin" / "plugin.json"
        caminho.write_text(caminho.read_text(encoding="utf-8").replace('"3.0.0"', '"3.0.1"'), encoding="utf-8")
        self.reprova(".cursor-plugin/plugin.json: versão diferente de 3.0.0")
        caminho = self.raiz / PACOTES[0] / ".antigravity-plugin" / "plugin.json"
        caminho.write_text(caminho.read_text(encoding="utf-8").replace('"hopper-documentation"', '"outro"', 1),
                           encoding="utf-8")
        self.reprova(".antigravity-plugin/plugin.json: nome diferente de hopper-documentation")

    def test_json_invalido_em_qualquer_pasta(self):
        for pasta in ("build", "aceite/casos"):
            with self.subTest(pasta=pasta):
                destino = self.raiz / pasta
                destino.mkdir(parents=True, exist_ok=True)
                (destino / "quebrado.json").write_text("{", encoding="utf-8")
                self.reprova("quebrado.json: JSON inválido")
                (destino / "quebrado.json").unlink()


if __name__ == "__main__":
    unittest.main()
