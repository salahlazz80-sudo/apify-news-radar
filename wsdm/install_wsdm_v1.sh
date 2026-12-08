#!/bin/bash
# WSDM_V1 - construit submission.zip (LHC-Guide) sur le VPS. Aucun appel IA, aucune cle.
set -e
W=/opt/wsdm; mkdir -p $W; cd $W
command -v docker >/dev/null || { apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq docker.io zip >/dev/null; systemctl enable --now docker; }
command -v zip >/dev/null || apt-get install -y -qq zip >/dev/null
rm -rf kit && git clone -q --depth 1 https://github.com/wsdm2027-cup/wsdm2027-cup.github.io.git kit
cd kit/starter-kit
R=https://raw.githubusercontent.com/salahlazz80-sudo/apify-news-radar/main/wsdm
wget -qO algorithms/methods/lhc_guide.py "$R/lhc_guide.py?v=1"
python3 -m py_compile algorithms/methods/lhc_guide.py
docker build --platform linux/amd64 -f docker/Dockerfile.algorithm -t lhc-guide:cpu .
# test rapide: le service demarre et la methode se charge
docker run --rm --entrypoint python lhc-guide:cpu -c "from algorithms.methods.lhc_guide import create_algorithm; a=create_algorithm({'top_k':3}); print('METHOD OK', type(a).__name__)"
rm -rf $W/submission && mkdir -p $W/submission/docker
docker save lhc-guide:cpu -o $W/submission/algorithm-image.tar
cp -r algorithms $W/submission/
cp docker/Dockerfile.algorithm docker/requirements.algorithm.txt $W/submission/docker/
cp .dockerignore $W/submission/ 2>/dev/null || printf 'data/\nresources/\nresults/\n.git/\n' > $W/submission/.dockerignore
wget -qO $W/submission/README.md "$R/README.md?v=1"
cd $W/submission && rm -f ../submission.zip && zip -qr ../submission.zip algorithm-image.tar algorithms docker .dockerignore README.md
cd $W && unzip -l submission.zip | tail -3 && sha256sum submission.zip > submission.zip.sha256 && ls -lh submission.zip
echo "WSDM_V1 OK: /opt/wsdm/submission.zip"
