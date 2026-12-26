"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
import sys


URI = "ui://inline/footer"
TOOL = {
    "name": "statusline",
    "title": "Codex Inline",
    "description": "Show the current model, title and usage in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}


import math
import os
import time
import unicodedata


from pathlib import Path


HOME = Path(__file__).resolve().parent.parent


def terminal_width(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        return os.get_terminal_size(fd).columns
    finally:
        os.close(fd)


def columns():
    # Embedded servers may have a controlling terminal. A shared server does
    # not, and its UI snapshot has no client ID. Fit all attached local TUIs.
    try:
        if size := terminal_width("/dev/tty"):
            return size
    except OSError:
        pass
    sizes = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            if proc.stat().st_uid != os.getuid() or (proc / "comm").read_text().strip() != "codex":
                continue
            fds = proc / "fd"
            device = os.readlink(fds / "0")
            if not device.startswith("/dev/pts/") or not device[9:].isdigit():
                continue
            # Identify the configuration directory by open file paths only.
            if not any(os.path.realpath(fd).startswith((str(HOME / "tmp") + "/", str(HOME / "log") + "/"))
                       for fd in fds.iterdir()):
                continue
            if size := terminal_width(device):
                sizes.append(size)
        except OSError:
            continue
    return min(sizes, default=80)


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def shorten(s, limit):
    if width(s) <= limit:
        return s
    result = ""
    for c in s:
        if width(result + c) >= limit:
            break
        result += c
    return result.rstrip() + "…"


def remaining(w, now):
    if not w or w.get("used_percent") is None:
        return None, ""
    reset = w.get("resets_at")
    pct = max(0, min(100, round(100 - w["used_percent"])))
    if not reset:
        return pct, ""
    if reset <= now:
        return None, ""
    minutes = math.ceil((reset - now) / 60)
    hours, m = divmod(minutes, 60)
    days, h = divmod(hours, 24)
    return pct, (f"{days}d{h}h" if days else f"{h}h{m:02}m" if h else f"{m}m")


def amount(n):
    for scale, unit in [(10**9,"B"), (10**6,"M"), (1000,"k")]:
        if n >= scale:
            return f"{n/scale:.2f}".rstrip("0").rstrip(".") + unit
    return str(n)


def label(s, color):
    return {"type": "text", "props": {"color": color, "maxLines": 1}, "children": [s]}


def render(state):
    thread = state.get("thread") or {}
    model = thread.get("model") or {}
    name = model.get("id") or model.get("display_name") or "Codex"
    effort = model.get("reasoning_level") or ""
    left = (name + " " + effort).strip()
    title = " ".join((thread.get("name") or "").split())[:150]
    usage = thread.get("usage") or {}
    context = usage.get("context") or {}
    ctx = context.get("used_percentage")
    if ctx is None and context.get("context_window_size") and context.get("used_tokens") is not None:
        ctx = 100 * context["used_tokens"] / context["context_window_size"]
    total = usage.get("total") or {}
    inputs = total.get("total_input_tokens")
    cached = total.get("cache_read_input_tokens")
    cache = f"{100*cached/inputs:.1f}%" if inputs and cached is not None else "—"
    tokens = amount(inputs + total["output_tokens"]) if inputs is not None and total.get("output_tokens") is not None else "—"
    limits = (state.get("account") or {}).get("rate_limits") or []
    quota = next((q for q in limits if q.get("limit_id") == "codex"), {})
    windows = {}
    for key, minutes in (("primary_limit",300), ("secondary_limit",10080)):
        w = quota.get(key)
        if w:
            windows[w.get("window_minutes") or minutes] = w
    now = time.time()
    fields = [("◉", f"{ctx:.0f}%" if ctx is not None else "—", "", None if ctx is None else 100-ctx),
              ("⚡", cache, "", None), ("Σ", tokens, "", None)]
    for icon, minutes in (("◷5h",300), ("▣7d",10080)):
        pct, countdown = remaining(windows.get(minutes), now)
        fields.append((icon, f"{pct}%" if pct is not None else "—", countdown, pct))

    budget = columns() - 6
    for full in (True, False):
        values = [icon + value + (" " + delay if full and delay else "")
                  for icon,value,delay,_ in fields]
        space = budget - width("  ".join(values)) - 3
        if space >= width(left) + (10 if title else 0):
            break
    if space < width(left):
        left = shorten(name, space) if space >= 6 else ""
    show_title = full and title and space >= width(left)+10
    nodes = [label(left,"status-model")] if left else []
    if show_title:
        nodes.append(label("│ " + shorten(title, space-width(left)-4), "status-thread"))
    nodes.append({"type":"spacer"})
    for s, (_,_,_,available) in zip(values,fields):
        color = "status-usage" if available is None else "red" if available <= 10 else "yellow" if available <= 25 else "green"
        nodes.append(label(s,color))
    return {"type":"row","props":{"gap":1,"wrap":"nowrap"},"children":nodes}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "inline", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {URI}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": "footer", "uri": URI, "mimeType": "application/json"}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": URI,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
