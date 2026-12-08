#!/usr/bin/env python3
# APIFY_MONITOR_V1 - surveille les Actors Apify de Salah, rapport Telegram quotidien, rebuild si build en echec.
# Aucun appel IA (cout Luna = 0). Le token Apify est tape par Salah et reste sur le VPS (chmod 600).
import os, getpass, json, subprocess, textwrap

BASE = "/opt/apify-monitor"
os.makedirs(BASE, exist_ok=True)
tok_file = f"{BASE}/token"
if not os.path.exists(tok_file) or input("Token deja enregistre. Le remplacer ? (o/N) ").strip().lower() == "o":
    t = getpass.getpass("Apify API token (Settings > API & Integrations) : ").strip()
    if not t.startswith("apify_api_"):
        raise SystemExit("Token invalide (doit commencer par apify_api_).")
    with open(tok_file, "w") as f: f.write(t)
    os.chmod(tok_file, 0o600)

MON = textwrap.dedent(r'''
#!/usr/bin/env python3
import json, glob, sys, urllib.request, datetime
BASE = "/opt/apify-monitor"
TOKEN = open(f"{BASE}/token").read().strip()
API = "https://api.apify.com/v2"
def call(path, method="GET", data=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"{}")
def telegram():
    tok = chat = None
    for f in ["/opt/ibkr/ibkr.env"] + glob.glob("/opt/lhomme-cle/*.env") + glob.glob("/opt/lhomme-cle/.env"):
        try:
            for line in open(f, encoding="utf-8"):
                k, _, v = line.strip().partition("="); v = v.strip().strip('"').strip("'"); ku = k.upper()
                if not tok and "TOKEN" in ku and ("TELEGRAM" in ku or "BOT" in ku or ku == "TOKEN"): tok = v
                if not chat and "CHAT" in ku: chat = v
        except OSError: pass
    return tok, chat
def send(msg):
    tok, chat = telegram()
    if not (tok and chat): print(msg); return
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", method="POST",
                                 data=json.dumps({"chat_id": chat, "text": msg[:3900]}).encode(), headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30)
state_f = f"{BASE}/state.json"
try: state = json.load(open(state_f))
except Exception: state = {}
acts = call("/acts?my=1&limit=100")["data"]["items"]
lines, alerts = [], []
test = "--test" in sys.argv
for a in acts:
    d = call(f"/acts/{a['id']}")["data"]; st = d.get("stats") or {}
    runs, users = st.get("totalRuns", 0), st.get("totalUsers", 0)
    prev = state.get(a["id"], {"runs": 0, "users": 0})
    new_runs, new_users = runs - prev["runs"], users - prev["users"]
    state[a["id"]] = {"runs": runs, "users": users}
    last = call(f"/acts/{a['id']}/runs?desc=1&limit=1")["data"]["items"]
    ls = last[0]["status"] if last else "-"
    b = call(f"/acts/{a['id']}/builds?desc=1&limit=1")["data"]["items"]
    bs = b[0]["status"] if b else "-"
    if bs in ("FAILED", "TIMED-OUT", "ABORTED"):
        call(f"/acts/{a['id']}/builds?version=0.0&tag=latest", "POST"); alerts.append(f"Rebuild lance: {d['name']}")
    if ls == "FAILED": alerts.append(f"Dernier run en echec: {d['name']}")
    if test:
        r = call(f"/acts/{a['id']}/runs?waitForFinish=120&maxTotalChargeUsd=0.05", "POST", {})["data"]
        items = r.get("stats", {}).get("resultCount") or "?"
        alerts.append(f"Test {d['name']}: {r['status']} ({items} resultats)")
    lines.append(f"- {d['name']}: {runs} runs (+{new_runs}), {users} utilisateurs (+{new_users}), dernier run {ls}")
json.dump(state, open(state_f, "w"))
day = datetime.date.today().isoformat()
send(f"Apify – rapport du {day}\n" + "\n".join(lines) + ("\n\n" + "\n".join(alerts) if alerts else "\nTout fonctionne."))
''').lstrip()
open(f"{BASE}/monitor.py", "w").write(MON)
os.chmod(f"{BASE}/monitor.py", 0o700)
cron = ("17 9 * * * root /usr/bin/python3 /opt/apify-monitor/monitor.py >> /opt/apify-monitor/log.txt 2>&1\n"
        "47 9 * * 1 root /usr/bin/python3 /opt/apify-monitor/monitor.py --test >> /opt/apify-monitor/log.txt 2>&1\n")
open("/etc/cron.d/apify-monitor", "w").write(cron)
r = subprocess.run(["/usr/bin/python3", f"{BASE}/monitor.py"], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-800:])
print("APIFY_MONITOR OK: rapport chaque jour a 9h17, test des Actors chaque lundi.")
