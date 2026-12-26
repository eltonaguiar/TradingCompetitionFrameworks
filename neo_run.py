import json, sys, urllib.request

URL = "http://127.0.0.1:9010/mcp"
sid = None

def post(body):
    global sid
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        h["mcp-session-id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h)
    r = urllib.request.urlopen(req, timeout=180)
    raw = r.read().decode()
    sid_new = r.headers.get("mcp-session-id")
    if sid_new:
        sid = sid_new
    msgs = []
    for line in raw.splitlines():
        if line.startswith("data:") and line[5:].strip():
            msgs.append(json.loads(line[5:]))
    if not msgs and raw.strip():
        try:
            msgs = [json.loads(raw)]
        except json.JSONDecodeError:
            pass
    return msgs

# initialize
msgs = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pi", "version": "1.0"}}})
post({"jsonrpc": "2.0", "method": "notifications/initialized"})

# Read code from file
code_file = sys.argv[1]
with open(code_file, 'r') as f:
    code = f.read()

msgs = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "run", "arguments": {"code": code}}})
for m in msgs:
    if "result" in m:
        print(json.dumps(m["result"], indent=2))
    elif "error" in m:
        print("ERROR:", json.dumps(m["error"]))
