"""Carries Claude's tool calls to the running agent. Holds no powers of its own: the agent checks every call."""
import json, os, socket, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.dont_write_bytecode = True
from spec import SPEC

s = socket.socket(socket.AF_UNIX); s.connect(os.environ["TESSERA_MCP"]); f = s.makefile("rw")
f.write(os.environ["TESSERA_MCP_KEY"] + "\n"); f.flush()
for line in sys.stdin:
    try: q = json.loads(line)
    except ValueError: continue
    i, m = q.get("id"), q.get("method")
    if i is None: continue
    out = {"jsonrpc": "2.0", "id": i}
    if m == "initialize":
        out["result"] = {"protocolVersion": q["params"].get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "tessera", "version": "1"}}
    elif m == "tools/list":
        out["result"] = {"tools": [{"name": n, "description": d, "inputSchema": p} for n, d, p in SPEC]}
    elif m == "tools/call":
        f.write(json.dumps({"tool": q["params"]["name"], "args": q["params"].get("arguments") or {}}) + "\n"); f.flush()
        r = json.loads(f.readline() or '"The agent has stopped."')
        out["result"] = {"content": [{"type": "image", "data": r["png"], "mimeType": "image/png"} if isinstance(r, dict) else {"type": "text", "text": r}]}
    elif m == "ping": out["result"] = {}
    else: out["error"] = {"code": -32601, "message": "Not supported"}
    print(json.dumps(out), flush=True)
