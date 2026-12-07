#!/usr/bin/env python3
# INSTALL_IBKR_V1 - IB Gateway + IBC + service systemd (compte reel)
# Salah tape lui-meme ses identifiants; ils restent sur le VPS (chmod 600).
import os, re, glob, json, shutil, subprocess, getpass, urllib.request, zipfile

def sh(c): print("+", c); subprocess.run(c, shell=True, check=True)

BASE = "/opt/ibkr"; JTS = "/root/Jts"; IBC = "/opt/ibc"
os.makedirs(BASE, exist_ok=True)

# 1) paquets
sh("apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq xvfb unzip wget libxtst6 libxrender1 libxi6 >/dev/null")

# 2) IB Gateway (version stable officielle)
inst = "/tmp/ibgw.sh"
sh(f"wget -q -O {inst} https://download2.interactivebrokers.com/installers/ibgateway/stable-standalone/ibgateway-stable-standalone-linux-x64.sh && chmod +x {inst}")
sh(f"rm -rf /tmp/igw && {inst} -q -dir /tmp/igw") if not glob.glob("/tmp/igw/jars/twslaunch-*.jar") else None
jar = glob.glob("/tmp/igw/jars/twslaunch-*.jar")
if not jar: raise SystemExit("ECHEC: version Gateway introuvable")
ver = "".join(re.findall(r"\d+", os.path.basename(jar[0])))[:4]
if not ver: raise SystemExit("ECHEC version: " + jar[0])
dest = f"{JTS}/ibgateway/{ver}"
shutil.rmtree(dest, ignore_errors=True); os.makedirs(os.path.dirname(dest), exist_ok=True)
shutil.move("/tmp/igw", dest)
print("Gateway version", ver)

# 3) IBC (derniere release GitHub)
rel = json.load(urllib.request.urlopen("https://api.github.com/repos/IbcAlpha/IBC/releases/latest"))
url = [a["browser_download_url"] for a in rel["assets"] if re.match(r"IBCLinux-.*\.zip", a["name"])][0]
urllib.request.urlretrieve(url, "/tmp/ibc.zip")
shutil.rmtree(IBC, ignore_errors=True)
zipfile.ZipFile("/tmp/ibc.zip").extractall(IBC)
sh(f"chmod +x {IBC}/*.sh {IBC}/scripts/*.sh")

# 4) identifiants (tapes par Salah, jamais affiches)
user = input("IBKR username: ").strip()
pwd = getpass.getpass("IBKR password: ")
ini = f"{BASE}/config.ini"
with open(ini, "w") as f:
    f.write(f"""IbLoginId={user}
IbPassword={pwd}
TradingMode=live
AcceptIncomingConnectionAction=accept
ReadOnlyApi=no
AcceptNonBrokerageAccountWarning=yes
ExistingSessionDetectedAction=primary
ReloginAfterSecondFactorAuthenticationTimeout=yes
SecondFactorAuthenticationExitInterval=60
OverrideTwsApiPort=4001
AutoRestartTime=11:45 PM
""")
os.chmod(ini, 0o600); del pwd

# 5) service systemd (Xvfb + Gateway via IBC)
svc = f"""[Unit]
Description=IB Gateway (IBC)
After=network-online.target
[Service]
Environment=DISPLAY=:91
ExecStartPre=-/bin/sh -c 'Xvfb :91 -screen 0 1024x768x16 &'
ExecStart={IBC}/scripts/ibcstart.sh {ver} --gateway --tws-path={JTS} --ibc-path={IBC} --ibc-ini={ini} --mode=live
Restart=always
RestartSec=60
[Install]
WantedBy=multi-user.target
"""
open("/etc/systemd/system/ibgateway.service", "w").write(svc)
sh("systemctl daemon-reload && systemctl enable --now ibgateway")

# 6) lib Python pour le futur agent
venv = "/opt/lhomme-cle/.venv/bin/pip"
if os.path.exists(venv): sh(f"{venv} install -q ib_async")
print("\nINSTALL OK. Approuve la connexion dans IBKR Mobile maintenant.")
print("Verifier: ss -ltn | grep 4001")

# 7) agent rule23 (mode test tant que /opt/ibkr/state/ibkr-rule23.enabled n'existe pas)
urllib.request.urlretrieve("https://raw.githubusercontent.com/salahlazz80-sudo/apify-news-radar/main/vps/ibkr_agent.py", f"{BASE}/ibkr_agent.py")
open("/etc/systemd/system/ibkr-agent.service", "w").write(f"""[Unit]
Description=IBKR rule23 agent
After=ibgateway.service
[Service]
ExecStartPre=/bin/sleep 90
ExecStart=/opt/lhomme-cle/.venv/bin/python {BASE}/ibkr_agent.py
Restart=always
RestartSec=120
[Install]
WantedBy=multi-user.target
""")
sh("systemctl daemon-reload && systemctl enable --now ibkr-agent")
print("AGENT OK (mode test). Pour le reel: touch /opt/ibkr/state/ibkr-rule23.enabled")
