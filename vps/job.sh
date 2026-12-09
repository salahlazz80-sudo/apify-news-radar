#!/bin/bash
# job 9: verify IBKR config (no secrets printed) + WSDM preflight
echo "=== START $(date) ==="
F=/opt/ibkr/config.ini
ls -la --time-style=full-iso $F
grep '^IbLoginId=' $F
P=$(grep -m1 '^IbPassword=' $F | cut -d= -f2-)
echo "password set: $([ -n "$P" ] && echo yes || echo no), length=${#P}"
unset P
cd /opt/wsdm
curl -fsSL -o preflight.py https://wsdm2027-submission-portal.wsdm2027-cup.workers.dev/preflight.py && echo "preflight downloaded"
docker images --format '{{.Repository}}:{{.Tag}} {{.Size}}' | head -6
unzip -p submission.zip README.md 2>/dev/null | head -20
TAG=$(docker images --format '{{.Repository}}:{{.Tag}}' | grep -v '<none>' | head -1)
echo "TAG=$TAG"
python3 preflight.py submission.zip --image "$TAG" 2>&1 | tail -40
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.
