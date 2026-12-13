"""Carrega o programa do pacote em teste no próprio processo, para os testes do executor (SPEC.md, glossário).

O pacote vem de `HOPPER_DOCUMENTATION_PACOTE` e o idioma de `HOPPER_DOCUMENTATION_IDIOMA`, como nos testes de
aceite; o idioma padrão dos testes é o português. A pasta de dados fica em uma pasta temporária criada aqui, para que
nenhum teste grave na pasta pessoal. Os testes que rodam o programa como processo gravam o idioma em config.json.
"""
import atexit
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CASOS = RAIZ / "dev" / "aceite" / "casos"
PACOTE = Path(os.environ.get("HOPPER_DOCUMENTATION_PACOTE", "hopper-documentation"))
if not PACOTE.is_absolute():
    PACOTE = RAIZ / PACOTE
IDIOMA = os.environ.get("HOPPER_DOCUMENTATION_IDIOMA", "pt-br")
SCRIPTS = PACOTE / "skills" / "hopper-documentation" / "scripts"
DADOS = Path(tempfile.mkdtemp(prefix="hopper-executor-"))
atexit.register(shutil.rmtree, str(DADOS), True)
os.environ["HOPPER_DOCUMENTATION_DADOS"] = str(DADOS)
sys.dont_write_bytecode = True
# Os testes que rodam o programa como processo usam o mesmo arquivo dos testes de aceite, que zera as esperas.
EXECUTAR = RAIZ / "dev" / "aceite" / "testes" / "executar.py"


def modulo(nome, caminho):
    especificacao = importlib.util.spec_from_file_location(nome, str(caminho))
    valor = importlib.util.module_from_spec(especificacao)
    sys.modules[nome] = valor
    especificacao.loader.exec_module(valor)
    return valor


if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
N = modulo("hopper_documentation", SCRIPTS / "hopper_documentation.py")
os.environ["HOPPER_DOCUMENTATION_ESCALA_DE_TEMPO"] = "0"
modulo("executar", EXECUTAR).preparar(N)
N.usar_idioma(IDIOMA)
CLAUDE = N.carregar_adaptador("claude-code")
