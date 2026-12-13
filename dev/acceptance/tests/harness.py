"""Runs the program of the package under test with the test overrides (C31). The program reads none of these variables:
this file loads the program as a module, replaces the constants and calls `main`, as the hook would.

- `HOPPER_DOCUMENTATION_PACKAGE`: folder of the package under test, `hopper-documentation` by default.
- `HOPPER_DOCUMENTATION_TIME_SCALE`: a number, 1 by default, that multiplies every wait and timeout.
- `HOPPER_DOCUMENTATION_PART_LIMIT` and `HOPPER_DOCUMENTATION_BUDGET`: characters, for the R43 limits.
- `HOPPER_DOCUMENTATION_INTERRUPT_AT`: `mid-copy`, `after-copy`, `after-journal`, `mid-write` or
  `before-index`. The program exits with code 1 at that stage, as if the process had been killed there.

The check that the hook starts goes through this file again, because the hook calls the same path it was called with."""

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROGRAM_REL = Path("skills") / "hopper-documentation" / "scripts" / "hopper_documentation.py"


def number(name, default):
    try:
        value = float(os.environ.get(name, default))
    except ValueError:
        return default
    return value if value >= 0 and value != float("inf") else default


def integer(name):
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return None
    return value if value > 0 else None


def abort(stage):
    sys.stderr.write("interrompido em %s\n" % stage)
    sys.stderr.flush()
    os._exit(1)


def after(core, name, condition=lambda *_: True):
    """Replaces the program's `name` function with one that calls it and exits when the condition holds."""
    original = getattr(core, name)

    def swapped(*args, **kw):
        value = original(*args, **kw)
        if condition(*args, **kw):
            abort(os.environ["HOPPER_DOCUMENTATION_INTERRUPT_AT"])
        return value

    setattr(core, name, swapped)


def interrupt(core, stage):
    if stage == "after-copy":
        after(core, "copy_messages")
    elif stage == "after-journal":
        after(core, "write_atomic", lambda path, _: Path(path).parent.name == "journals")
    elif stage == "mid-write":
        after(core, "write_document_3")
    elif stage == "before-index":
        # The run stops with documents 3 to 7 and the final line written, before rewriting document 1.
        core.write_document_1 = lambda *args, **kw: abort(stage)
    elif stage == "mid-copy":
        # Document 2 is written with only the 1st new message of the copy.
        document2, append = core.Document2, core.append_block
        open_paths = []

        class Document2(document2):
            def __init__(self, path):
                open_paths.append(path)
                super().__init__(path)

        def append_block(text, block):
            text = append(text, block)
            core.write_atomic(open_paths[-1], text)
            abort(stage)

        core.Document2, core.append_block = Document2, append_block


def prepare_adapters(core, scale):
    """Scales the adapters' timeouts when the program loads them, so the hook does not pay for the import."""
    load_adapter, ready = core.load_adapter, set()

    def load(surface):
        module = load_adapter(surface)
        if module.__name__ not in ready:
            ready.add(module.__name__)
            if module.__name__ == "codex":
                # The app-server timeouts have a floor, because starting the fake takes seconds on a slow machine.
                module.STARTUP_DEADLINE = max(10.0, module.STARTUP_DEADLINE * scale)
                module.REQUEST_DEADLINE = max(3.0, module.REQUEST_DEADLINE * scale)
                module.END_DEADLINE = max(1.0, module.END_DEADLINE * scale)
            elif module.__name__ == "grok_build":
                module.LOCK_TIME *= scale
        return module

    core.load_adapter = load


def prepare(core):
    """Applies the variable overrides to the program that is already loaded."""
    scale = number("HOPPER_DOCUMENTATION_TIME_SCALE", 1.0)
    for name in ("LOCK_WAIT", "HISTORY_WAIT", "HISTORY_STILL", "PAUSE_AFTER_FAILURE"):
        setattr(core, name, getattr(core, name) * scale)
    core.LOCK_PAUSE = max(0.005, min(core.LOCK_PAUSE * scale, core.LOCK_PAUSE))
    core.HISTORY_PAUSE = max(0.005, core.HISTORY_PAUSE * scale)
    core.WRITER_TIMEOUT = core.WRITER_TIMEOUT * scale or None
    prepare_adapters(core, scale)
    budget = integer("HOPPER_DOCUMENTATION_BUDGET")
    if budget:
        core.BUDGETS = {vendor: budget for vendor in core.BUDGETS}
    core.PART_LIMIT = integer("HOPPER_DOCUMENTATION_PART_LIMIT") or core.PART_LIMIT
    stage = os.environ.get("HOPPER_DOCUMENTATION_INTERRUPT_AT")
    if stage:
        interrupt(core, stage)


def load():
    package = Path(os.environ.get("HOPPER_DOCUMENTATION_PACKAGE", "hopper-documentation"))
    program = (package if package.is_absolute() else ROOT / package) / PROGRAM_REL
    specification = importlib.util.spec_from_file_location("hopper_documentation", str(program))
    core = importlib.util.module_from_spec(specification)
    sys.modules["hopper_documentation"] = core
    specification.loader.exec_module(core)
    return core


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    CORE = load()
    prepare(CORE)
    sys.exit(CORE.main(sys.argv[1:]))
