"""Talk MCP to the container over stdio and fetch a real page in every mode.

    python tests/box_smoke.py <image>
"""
import json
import queue
import subprocess
import sys
import threading

URL = "https://example.com"
CALLS = [
    {"url": URL, "mode": "http"},
    {"url": URL, "mode": "browser"},
    {"url": URL, "mode": "stealth"},
    {"url": URL, "mode": "nodriver"},
    {"url": URL, "mode": "http", "act": [{"do": "wait", "target": "h1"}]},
]


def main(image: str) -> int:
    p = subprocess.Popen(["docker", "run", "-i", "--rm", "--shm-size=1g", image],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    lines: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [lines.put(x) for x in p.stdout], daemon=True).start()

    def send(msg):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\u000a")
        p.stdin.flush()

    def ask(n, method, params):
        send({"id": n, "method": method, "params": params})
        while True:
            m = json.loads(lines.get(timeout=240))
            if m.get("id") == n:
                return m

    bad = 0
    try:
        hello = ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "box-smoke", "version": "0"}})
        print("server:", hello["result"]["serverInfo"])
        send({"method": "notifications/initialized"})
        names = [x["name"] for x in ask(2, "tools/list", {})["result"]["tools"]]
        print("tools:", names)
        bad += names != ["scrapling_net"]
        for n, args in enumerate(CALLS, 3):
            r = ask(n, "tools/call", {"name": "scrapling_net", "arguments": args})
            text = "".join(c.get("text", "") for c in r.get("result", {}).get("content", [])) or json.dumps(r)
            ok = text.startswith("状態: 成功") and "Example Domain" in text
            bad += not ok
            print("---", "ok" if ok else "NOT OK", args.get("mode"), "act" if "act" in args else "")
            print(text[:900])
    finally:
        p.stdin.close()
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            p.kill()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
