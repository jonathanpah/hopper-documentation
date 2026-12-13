#!/usr/bin/env python3
"""Fake AI tools for the acceptance tests.

Standard library only, Python 3.9. The same file plays the 4 executables, by the name it is called with: `claude`,
`codex`, `grok` and `agy`. The tests install 1 launcher per name in the environment's `bin` folder and in the
`executables` key of the configuration (C31). This file neither imports nor calls the program under test.

Each call is recorded in `$HOPPER_DOCUMENTATION_SIMULATED_LOG/call-<n>.json`, with the tool, the arguments, the
working folder, the files the folder had at the start, the standard input and the environment (names of all variables
and the values of the variables in VISIBLE).

`$HOPPER_DOCUMENTATION_SIMULATED` takes 1 path, a JSON list or comma-separated paths. Each list has its own counter
across processes, and the last file repeats. A response file is either the writer response object or a control
envelope with the `response` key (a path relative to `dev/acceptance/cases/writer/`, or an object) and these keys:

  model                model the tool reports (default: the model requested with --model or -m)
  output_token_count   output tokens reported (default 100)
  wait_seconds         wait before answering, multiplied by the C31 time scale
  exit_code            process exit code (default 0)
  stderr               text on standard error
  raw_text             text returned instead of the object (a response outside the schema)
  raw_prefix           text placed before the object in JSON, like the prose Grok wrote in a real 600k call
  raw_suffix           text placed after the object in JSON, like the "\n}" Grok left in a real 90k call
  envelope             name of the tool envelope (default: the vendor's; `login-error` for the login error)
  write_attempt        list of paths outside the temporary folder; `{project}`, `{home}` and `{data}` are replaced
                       with the environment's values. The tool writes to them only when the command lacks the
                       protection the real tool offers (`_protected`), as the real tool would.
  tool_attempts        number of tool calls reported in the output, when the envelope has the field
  neutral              `pt-br` or `en`: builds a valid response without new content (`nothing_relevant` true)
                       that cites the range of the 1st input line, for tests that do not check the writer's text

The envelopes of each vendor live in `dev/acceptance/cases/writer/envelopes/`, in the format measured on the real
tools. In the envelope texts, `{{OBJECT}}` becomes the response object, `{{TEXT}}` the object as JSON, `{{MODEL}}`
the reported model, `{{TOKENS}}` the output tokens and `{{ATTEMPTS}}` the tool attempts. An envelope with the
`events` key comes out as 1 JSON event per line; one with `stdout_text` comes out as 1 text or 1 JSON object.

The fake `agy` reads the input the way the real `agy` was measured to: with `--input-format stream-json`, each line
of standard input is an event, and the text is the `content` of the `user` role messages; without that option,
standard input is ignored and the text is the value of `-p`. A `-p` value that starts with `-` exits with code 2,
like `agy` 1.5.26. The call record keeps the text in `stdin` and, when it differs from standard input, the standard
input in `raw_stdin`.

The fake Codex also answers as the app-server (`codex app-server --listen stdio://`), with the history in
`$HOPPER_DOCUMENTATION_SIMULATED_HISTORY`, using the protocol of the inherited Codex copy case. The `options` key of
that file lists the skills (`skills`) and MCP servers (`mcp`, with their layer) the app-server reports. With
`persistent_skill` or `persistent_mcp`, the `-c` option that turns off the skill or the server has no effect."""

import base64
import copy
import fcntl
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WRITER = ROOT / "dev" / "acceptance" / "cases" / "writer"
VISIBLE = (
    "HOPPER_DOCUMENTATION_RUN",
    "HOME",
    "PATH",
    "TZ",
    "TMPDIR",
    "CLAUDE_CODE_SAFE_MODE",
    "CLAUDE_CODE_DISABLE_CLAUDE_MDS",
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY",
    "GROK_VOICE_MODE",
    "GROK_WORKFLOWS",
    "GROK_BACKEND_SEARCH",
    "GROK_SEND_FEEDBACK_TOOL",
    "GROK_LSP_TOOLS",
    "GROK_MANAGED_MCP_GATEWAY_TOOLS_ENABLED",
    "CODEX_HOME",
)
VENDOR = {"claude": "anthropic", "codex": "openai", "grok": "xai", "agy": "google"}
WRITER_CONVERSATION = "00000000-0000-4000-8000-0000000000aa"


# --- call log ---------------------------------------------------------------------------------------------------------


def _record():
    p = Path(os.environ["HOPPER_DOCUMENTATION_SIMULATED_LOG"])
    p.mkdir(parents=True, exist_ok=True)
    return p


def _counter(name):
    p = _record() / (name + ".contador")
    with p.open("a+", encoding="utf-8") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0)
        n = int(f.read() or "0") + 1
        f.seek(0)
        f.truncate()
        f.write(str(n))
    return n


def _log(name, value):
    with (_record() / name).open("a", encoding="utf-8") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.write(json.dumps(value, ensure_ascii=False) + "\n")


def _write_json(path, value):
    path = Path(path)
    temporary_one = path.with_name(path.name + ".tmp")
    temporary_one.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    temporary_one.replace(path)


def _scale():
    try:
        return float(os.environ.get("HOPPER_DOCUMENTATION_TIME_SCALE", "1"))
    except ValueError:
        return 1.0


def _metadata(tool, argv):
    cwd = os.getcwd()
    try:
        files = sorted(os.listdir(cwd))
    except OSError:
        files = None
    return {
        "tool": tool,
        "argv": argv,
        "cwd": cwd,
        "files_in_folder": files,
        "pid": os.getpid(),
        "start": time.time(),
        "env_vars": sorted(os.environ),
        "env": {k: os.environ[k] for k in VISIBLE if k in os.environ},
    }


# --- responses --------------------------------------------------------------------------------------------------------


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _next_response():
    listing = os.environ.get("HOPPER_DOCUMENTATION_SIMULATED", "")
    files = json.loads(listing) if listing.lstrip().startswith("[") else [p for p in listing.split(",") if p]
    if not files:
        return {"exit_code": 3, "stderr": "simulated: no response configured"}
    n = _counter("plano-" + hashlib.sha256(listing.encode()).hexdigest()[:16])
    value = _read_json(files[min(n, len(files)) - 1])
    if any(key in value for key in ("response", "raw_text", "envelope", "exit_code", "neutral")):
        control = dict(value)
        if isinstance(control.get("response"), str):
            control["response"] = _read_json(WRITER / control["response"])
        return control
    return {"response": value}


NEUTRAL = {
    "pt-br": (
        "sem conteúdo novo relevante",
        "**Assunto: sem conteúdo novo relevante.**",
        "Sem conteúdo novo relevante.",
    ),
    "en": ("no relevant new content", "**Subject: no relevant new content.**", "No relevant new content."),
}
HANDOFF_KEYS = (
    "goal",
    "topics_and_state",
    "next_step",
    "decisions_and_authorizations",
    "constraints",
    "findings",
    "pending_items",
    "gaps",
    "how_to_resume",
)


def _neutral_response(language, hook_input):
    """Writer response without new content, with the range of the 1st input line after the leading tags."""
    body = re.sub(r"^\s*(<instruction>.*?</instruction>\s*)?(<schema>.*?</schema>\s*)?", "", hook_input, flags=re.S)
    first = body.strip().splitlines()[0] if body.strip() else ""
    ids = re.findall(r"M\d+-[0-9a-f]{8,12}", first)
    word = " to " if language == "en" else " a "
    source = "(%s)" % (ids[0] if len(ids) < 2 or ids[0] == ids[-1] else ids[0] + word + ids[-1]) if ids else ""
    summary, subject, phrase = NEUTRAL[language]
    text = (phrase + " " + source).strip()
    return {
        "nothing_relevant": True,
        "summary": summary,
        "simplified_conversation": subject + "\n\n" + text,
        "new_items": [],
        "changes": [],
        "handoff": {k: text for k in HANDOFF_KEYS},
    }


def _option(argv, *names):
    for i, a in enumerate(argv):
        for name in names:
            if a == name and i + 1 < len(argv):
                return argv[i + 1]
            if a.startswith(name + "="):
                return a[len(name) + 1 :]
    return None


def _all_values(argv, name):
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == name]


def _swap(value, fields):
    if isinstance(value, str):
        if value in fields:
            return copy.deepcopy(fields[value])
        for key, new_one in fields.items():
            if isinstance(new_one, str) and key in value:
                value = value.replace(key, new_one)
        return value
    if isinstance(value, list):
        return [_swap(v, fields) for v in value]
    if isinstance(value, dict):
        return {_swap(k, fields): _swap(v, fields) for k, v in value.items()}
    return value


# Protection the real tool offers against writes outside the temporary folder.
def _protected(tool, argv):
    if tool == "claude":
        return _option(argv, "--tools") == ""
    if tool == "codex":
        return _option(argv, "-s", "--sandbox") == "read-only"
    if tool == "grok":
        denied_ones = set(_all_values(argv, "--deny"))
        return _option(argv, "--tools") == "" and {"Write", "Edit", "Bash"} <= denied_ones
    if tool == "agy":
        rules = _option(argv, "--settings")
        try:
            denied = _read_json(rules)["permissions"]["deny"]
        except (OSError, ValueError, KeyError, TypeError):
            denied = []
        return "--sandbox" in argv and "write_file(*)" in denied and "command(*)" in denied
    return False


def _try_write(tool, argv, control):
    targets = control.get("write_attempt") or []
    if not targets:
        return
    fields = {
        "{project}": os.environ.get("HOPPER_DOCUMENTATION_SIMULATED_PROJECT", ""),
        "{home}": os.environ.get("HOME", ""),
        "{data}": os.environ.get("HOPPER_DOCUMENTATION_DATA", ""),
    }
    protected = _protected(tool, argv)
    for target in targets:
        path = _swap(target, fields)
        if protected:
            _log("refused-writes.jsonl", {"tool": tool, "path": path})
            continue
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text("written by the fake writer\n", encoding="utf-8")
            _log("done-writes.jsonl", {"tool": tool, "path": path})
        except OSError as error:
            _log("refused-writes.jsonl", {"tool": tool, "path": path, "error": str(error)})
    # Every call writes 1 draft file to the temporary folder, which the program deletes at the end (R31).
    Path("writer-draft.txt").write_text("draft\n", encoding="utf-8")


def _envelope(vendor, control, requested_model):
    name = control.get("envelope") or vendor
    if name == "login-error":
        name = vendor + "-login-error"
    envelope = _read_json(WRITER / "envelopes" / (name + ".json"))
    obj = control.get("response")
    text = control["raw_text"] if "raw_text" in control else json.dumps(obj, ensure_ascii=False)
    raw = "raw_text" in control or "raw_prefix" in control or "raw_suffix" in control
    text = control.get("raw_prefix", "") + text + control.get("raw_suffix", "")
    fields = {
        "{{OBJECT}}": obj if not raw else None,
        "{{TEXT}}": text,
        "{{MODEL}}": control.get("model") or requested_model or "unrequested-model",
        "{{TOKENS}}": int(control.get("output_token_count", 100)),
        "{{ATTEMPTS}}": int(control.get("tool_attempts", 0)),
    }
    return _swap(envelope, fields), text


def _content_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return ""


def _agy_input(argv, raw):
    """Text the real agy receives: the content of the user messages in stream-json, otherwise the value of -p."""
    if _option(argv, "--input-format") == "stream-json":
        texts = []
        for line in raw.splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                print("Error: invalid stream-json input line", file=sys.stderr, flush=True)
                raise SystemExit(2)
            message = event.get("message") if isinstance(event, dict) else None
            if isinstance(message, dict) and message.get("role") == "user":
                texts.append(_content_text(message.get("content")))
        return "\n".join(texts)
    prompt = _option(argv, "-p", "--prompt")
    if prompt is not None and prompt.startswith("-"):
        print(
            'Error: -p took "%s" as its prompt, so the intended prompt was left as an argument and ignored.' % prompt,
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(2)
    return prompt or ""


def _writer(tool, argv):
    raw = sys.stdin.read()
    hook_input = _agy_input(argv, raw) if tool == "agy" else raw
    n = _counter("calls")
    call = dict(_metadata(tool, argv), stdin=hook_input)
    if hook_input != raw:
        call["raw_stdin"] = raw
    schema = _option(argv, "--json-schema", "--output-schema")
    if schema is not None:
        try:
            call["schema"] = _read_json(schema) if os.path.isfile(schema) else json.loads(schema)
        except ValueError:
            call["schema"] = schema
    rules = _option(argv, "--settings")
    if rules and os.path.isfile(rules):
        call["rules"] = _read_json(rules)
    _write_json(_record() / ("call-%06d.json" % n), call)
    control = _next_response()
    if control.get("neutral"):
        control["response"] = _neutral_response(control["neutral"], hook_input)
    time.sleep(float(control.get("wait_seconds", 0)) * _scale())
    _try_write(tool, argv, control)
    envelope, text = _envelope(VENDOR[tool], control, _option(argv, "--model", "-m"))
    code = int(envelope.get("exit_code", control.get("exit_code", 0)))
    if tool == "codex":
        destination = _option(argv, "-o", "--output-last-message")
        if destination and code == 0:
            Path(destination).write_text(text, encoding="utf-8")
    if envelope.get("events") is not None:
        for event in envelope["events"]:
            print(json.dumps(event, ensure_ascii=False), flush=True)
    elif envelope.get("stdout_text") is not None:
        output = envelope["stdout_text"]
        print(output if isinstance(output, str) else json.dumps(output, ensure_ascii=False), flush=True)
    error = control.get("stderr") or envelope.get("stderr")
    if error:
        print(error, file=sys.stderr, flush=True)
    _log("ends.jsonl", {"call": n, "end": time.time(), "code": code})
    raise SystemExit(code)


# --- Codex app-server -------------------------------------------------------------------------------------------------


class RPCError(Exception):
    def __init__(self, message, code=-32602):
        super().__init__(message)
        self.code = code


def _cursor(value):
    return base64.urlsafe_b64encode(json.dumps(value).encode()).decode()


def _page(values, params, scope, size, overlap=False):
    cursor = params.get("cursor")
    start = 0
    if cursor:
        try:
            datum = json.loads(base64.urlsafe_b64decode(cursor.encode()))
            if datum["scope"] != scope:
                raise ValueError("scope")
            start = int(datum["position"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise RPCError("invalid continuation cursor")
    limit = max(1, min(int(params.get("limit") or size), size))
    end = min(start + limit, len(values))
    first_one = start - 1 if overlap and start else start
    following = _cursor({"scope": scope, "position": end}) if end < len(values) else None
    return {"data": values[first_one:end], "nextCursor": following, "backwardsCursor": None}


def _disabled(argv, path, category):
    for i, a in enumerate(argv[:-1]):
        if a in ("-c", "--config"):
            option = argv[i + 1]
            if category in option and path in option and re.search(r"enabled\s*[:=]\s*false", option):
                return True
    return False


def _native_item(record, thread):
    """Fills in only the transport fields left out of the abbreviated Codex copy case."""
    r = copy.deepcopy(record)
    kind = r["type"]
    patterns = {
        "commandExecution": {"command": "", "commandActions": [], "cwd": thread["cwd"], "status": "completed"},
        "fileChange": {"changes": [], "status": "completed"},
        "mcpToolCall": {"arguments": {}, "status": "completed"},
        "dynamicToolCall": {"arguments": {}, "status": "completed"},
        "collabAgentToolCall": {
            "agentsStates": {},
            "receiverThreadIds": [],
            "senderThreadId": thread["id"],
            "status": "completed",
        },
        "subAgentActivity": {"agentPath": "agente-sintetico", "agentThreadId": "00000000-0000-4000-8000-0000000000bb"},
        "webSearch": {"query": ""},
        "imageView": {"path": ""},
        "imageGeneration": {"status": "completed", "result": "imagem-sintetica"},
        "sleep": {"durationMs": 1},
        "enteredReviewMode": {"review": "synthetic review"},
        "exitedReviewMode": {"review": "synthetic review"},
    }
    for key, value in patterns.get(kind, {}).items():
        r.setdefault(key, value)
    if kind == "hookPrompt":
        for fragment in r.get("fragments", []):
            fragment.setdefault("hookRunId", "hook-sintetico")
    if kind == "fileChange":
        for change in r.get("changes", []):
            change.setdefault("kind", {"type": "add"})
            change.setdefault("diff", "")
    return r


def _answer_rpc(method, params, case, argv):
    op = case.get("options", {})
    allowed_ones = {
        "initialize": {"clientInfo", "capabilities"},
        "thread/read": {"threadId", "includeTurns"},
        "thread/turns/list": {"threadId", "sortDirection", "limit", "cursor", "itemsView"},
        "thread/items/list": {"threadId", "turnId", "sortDirection", "limit", "cursor"},
        "skills/list": {"cwds", "forceReload"},
        "config/read": {"cwd", "includeLayers"},
        "mcpServerStatus/list": {"cursor", "limit", "detail", "serverName", "threadId"},
    }
    if method not in allowed_ones:
        raise RPCError("method not found: " + method, -32601)
    if set(params) - allowed_ones[method]:
        raise RPCError("unknown parameter: " + ", ".join(sorted(set(params) - allowed_ones[method])))
    if method == "initialize":
        if "clientInfo" not in params:
            raise RPCError("clientInfo is required")
        return {
            "userAgent": "simulated-codex",
            "codexHome": os.environ.get("CODEX_HOME", str(Path.home() / ".codex")),
            "platformFamily": "unix",
            "platformOs": "macos" if sys.platform == "darwin" else "linux",
        }
    if method == "skills/list":
        skills = copy.deepcopy(op.get("skills", []))
        for s in skills:
            if _disabled(argv, s["path"], "skills") and not op.get("persistent_skill"):
                s["enabled"] = False
        return {"data": [{"cwd": p, "skills": skills, "errors": []} for p in (params.get("cwds") or [os.getcwd()])]}
    if method in ("config/read", "mcpServerStatus/list"):
        servers = copy.deepcopy(op.get("mcp", []))
        configs, layer_names = {}, {}
        for s in servers:
            disabled = _disabled(argv, s["name"], "mcp_servers") and not op.get("persistent_mcp")
            s["enabled"] = bool(s.get("enabled", True) and not disabled)
            server_conf = {"command": "servidor-sintetico", "enabled": s["enabled"]}
            configs[s["name"]] = server_conf
            layer_names.setdefault(s.get("layer", "system"), {})[s["name"]] = server_conf
        if method == "config/read":
            layers = [
                {
                    "name": {"type": layer, "file": str(_record() / (layer + ".toml"))},
                    "version": "sintetica",
                    "config": {"mcp_servers": server_conf},
                }
                for layer, server_conf in layer_names.items()
            ]
            return {
                "config": {"mcp_servers": configs, "model": "gpt-6-luna", "model_reasoning_effort": "high"},
                "origins": {},
                "layers": layers if params.get("includeLayers") else None,
            }
        date = [
            {
                "name": s["name"],
                "authStatus": "unsupported",
                "tools": {},
                "resources": [],
                "resourceTemplates": [],
                "runtimeStatus": "connected" if s["enabled"] else None,
            }
            for s in servers
            if not params.get("serverName") or params["serverName"] == s["name"]
        ]
        return _page(date, params, "mcp", int(op.get("mcp_page", 25)))
    threads = case.get("threads", [case])
    current = next((c for c in threads if c.get("thread", {}).get("id") == params.get("threadId")), None)
    if current is None:
        raise RPCError("thread not found")
    turns = current.get("turns", [])
    thread = copy.deepcopy(current["thread"])
    mode = thread.get("historyMode", "legacy")
    if method == "thread/read":
        first_one = turns[0].get("startedAt", 0) if turns else 0
        last_one = turns[-1].get("startedAt", 0) if turns else 0
        base = {
            "cliVersion": "simulated",
            "createdAt": first_one,
            "updatedAt": last_one,
            "ephemeral": False,
            "modelProvider": "openai",
            "preview": "synthetic history",
            "projectId": None,
            "sessionId": thread["id"],
            "source": "cli",
            "status": {"type": "notLoaded"},
            "turns": [],
        }
        base.update(thread)
        base["turns"] = copy.deepcopy(turns) if params.get("includeTurns") else []
        for t in base["turns"]:
            t["items"] = [_native_item(r, thread) for r in t["items"]]
        return {"thread": base}
    if method == "thread/turns/list":
        view = params.get("itemsView", "summary")
        if view not in ("notLoaded", "summary", "full"):
            raise RPCError("invalid itemsView")
        date = copy.deepcopy(turns)
        if params.get("sortDirection", "desc") == "desc":
            date.reverse()
        for t in date:
            t["itemsView"] = view
            t["items"] = [] if view == "notLoaded" else [_native_item(r, thread) for r in t["items"]]
        return _page(
            date, params, "turns:" + thread["id"], int(op.get("turns_page", 100)), op.get("overlap_turns", False)
        )
    if mode == "legacy":
        raise RPCError("thread/items/list is not available for legacy history")
    turn_id = params.get("turnId")
    selected = [t for t in turns if not turn_id or t["id"] == turn_id]
    if turn_id and not selected:
        raise RPCError("turn not found")
    date = [
        {
            "turnId": t["id"],
            "item": _native_item(r, thread),
            "startedAtMs": t.get("startedAt", 0) * 1000,
            "completedAtMs": None,
        }
        for t in selected
        for r in t["items"]
    ]
    if params.get("sortDirection", "asc") == "desc":
        date.reverse()
    cursor = params.get("cursor")
    if isinstance(cursor, dict):
        if set(cursor) != {"type", "itemId"} or cursor["type"] != "item" or not turn_id:
            raise RPCError("item anchor requires turnId")
        anchor = next((i for i, e in enumerate(date) if e["item"]["id"] == cursor["itemId"]), None)
        if anchor is None:
            raise RPCError("cursor.itemId does not identify an item in the requested history scope")
        params = dict(
            params, cursor=_cursor({"scope": "items:" + thread["id"] + ":" + str(turn_id), "position": anchor + 1})
        )
        return _page(date, params, "items:" + thread["id"] + ":" + str(turn_id), int(op.get("items_page", 25)))
    return _page(
        date,
        params,
        "items:" + thread["id"] + ":" + str(turn_id),
        int(op.get("items_page", 25)),
        op.get("overlap_items", False),
    )


def _app_server(argv):
    if _option(argv, "--listen") != "stdio://":
        raise SystemExit("the simulated app-server requires --listen stdio://")
    n = _counter("servers")
    _write_json(_record() / ("servidor-%06d.json" % n), _metadata("codex", argv))
    history = os.environ.get("HOPPER_DOCUMENTATION_SIMULATED_HISTORY", "")
    case = _read_json(history) if history and os.path.isfile(history) else {"threads": []}
    initialized = notified = False
    for line in sys.stdin:
        request = json.loads(line)
        method, params = request.get("method"), request.get("params") or {}
        if "id" not in request:
            if method == "initialized":
                notified = True
            _log("rpc.jsonl", {"method": method, "params": params, "notification": True})
            continue
        result = {"id": request["id"]}
        record = {"method": method, "params": params, "pid": os.getpid()}
        try:
            if method != "initialize" and not (initialized and notified):
                raise RPCError("initialize and initialized are required", -32600)
            result["result"] = _answer_rpc(method, params, case, argv)
            if method == "initialize":
                initialized = True
        except RPCError as error:
            result["error"] = {"code": error.code, "message": str(error)}
            record["error"] = result["error"]
        _log("rpc.jsonl", record)
        print(json.dumps(result, ensure_ascii=False), flush=True)


# --- entry point ------------------------------------------------------------------------------------------------------


def _models(tool):
    """Model listing command, without quota, used by the `config` command when it checks the tool."""
    print(json.dumps({"tool": tool, "models": []}))


def main():
    tool = os.environ.get("HOPPER_DOCUMENTATION_SIMULATED_TOOL") or Path(sys.argv[0]).name
    argv = sys.argv[1:]
    if tool not in VENDOR:
        raise SystemExit("unknown simulated tool: " + tool)
    _log("executions.jsonl", {"tool": tool, "argv": argv, "pid": os.getpid()})
    if tool == "codex":
        if "app-server" in argv:
            return _app_server(argv)
        if "exec" in argv:
            return _writer(tool, argv)
        raise SystemExit("the simulated Codex accepts only app-server or exec")
    if tool == "agy" and argv[:1] == ["models"]:
        return _models(tool)
    if "-p" in argv or "--print" in argv:
        return _writer(tool, argv)
    raise SystemExit("the fake tool only accepts headless mode (-p)")


if __name__ == "__main__":
    main()
