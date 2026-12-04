"""Control de la flota. Uso: python ctl.py status | production V | canary V | promote | rollback"""
import json
import os
import sys
import urllib.error
import urllib.request

cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
body = None if cmd == "status" else json.dumps({"action": cmd, "version": (sys.argv[2:] or [None])[0]}).encode()
req = urllib.request.Request("http://127.0.0.1:9000/" + ("fleet" if body is None else "release"), data=body,
                             headers={"Authorization": "Bearer " + os.environ["FLEET_TOKEN"],
                                      "Content-Type": "application/json"})
try:
    data = json.load(urllib.request.urlopen(req, timeout=10))
except urllib.error.HTTPError as e:
    sys.exit(f"Error {e.code}: {e.read().decode()}")
if body is None:
    print("production:", data["production"], "| canary:", data["canary"], "| disponibles:", data["available"])
    for name, m in sorted(data["machines"].items()):
        print(f"  {name}  {m['tier']:<10} {m.get('version')}  {m.get('error', '')}")
else:
    print(data)
