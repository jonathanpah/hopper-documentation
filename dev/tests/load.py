"""Loads the program of the package under test into the test process, for the executor tests.

The package comes from `HOPPER_DOCUMENTATION_PACKAGE` and the language from `HOPPER_DOCUMENTATION_LANGUAGE`, as in
the acceptance tests; the default test language is Portuguese. The data folder is a temporary folder created here, so
no test writes to the home folder. Tests that run the program as a process write the language to config.json."""
import atexit
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "dev" / "acceptance" / "cases"
PACKAGE = Path(os.environ.get("HOPPER_DOCUMENTATION_PACKAGE", "hopper-documentation"))
if not PACKAGE.is_absolute():
    PACKAGE = ROOT / PACKAGE
LANGUAGE = os.environ.get("HOPPER_DOCUMENTATION_LANGUAGE", "en")
SCRIPTS = PACKAGE / "skills" / "hopper-documentation" / "scripts"
DATA = Path(tempfile.mkdtemp(prefix="hopper-executor-"))
atexit.register(shutil.rmtree, str(DATA), True)
os.environ["HOPPER_DOCUMENTATION_DATA"] = str(DATA)
sys.dont_write_bytecode = True
# Tests that run the program as a process use the same file as the acceptance tests, which sets the waits to zero.
HARNESS = ROOT / "dev" / "acceptance" / "tests" / "harness.py"


def module(name, path):
    specification = importlib.util.spec_from_file_location(name, str(path))
    value = importlib.util.module_from_spec(specification)
    sys.modules[name] = value
    specification.loader.exec_module(value)
    return value


if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
N = module("hopper_documentation", SCRIPTS / "hopper_documentation.py")
os.environ["HOPPER_DOCUMENTATION_TIME_SCALE"] = "0"
module("harness", HARNESS).prepare(N)
N.use_language(LANGUAGE)
CLAUDE = N.load_adapter("claude-code")
