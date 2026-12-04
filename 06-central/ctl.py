"""Control de la flota. Uso: python ctl.py status | production V | canary V [force] | promote | rollback"""
import json
import os
import sys
import urllib.error
import urllib.request

cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
body = None if cmd == "status" else json.dumps({"action": cmd, "version": (sys.argv[2:] or [None])[0],
                                                   "force": "force" in sys.argv[3:]}).encode()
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
    print("estados:", data["status"])
    for tier, g in data["groups"].items():
        print(f"  grupo {tier:<10} piezas={g['n']} rechazo={g['defect_rate']:.0%} ms={g['mean_ms']:.0f}")
    for line in data.get("events", [])[-5:]:
        print(" ", line)
else:
    print(data)
