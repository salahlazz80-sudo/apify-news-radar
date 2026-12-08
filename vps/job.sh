#!/bin/bash
# job: inspect MyDaftar PWABuilder packages (no secrets printed)
echo "=== START $(date) ==="
U=/opt/dischem/uploads
B=/opt/mydaftar_build
mkdir -p $B
ls -la $U
i=0
for z in $U/*.zip; do
  [ -f "$z" ] || continue
  i=$((i+1)); d=$B/pkg$i; rm -rf $d; mkdir -p $d
  echo "--- ZIP $i: $(basename "$z") $(stat -c %s "$z") bytes"
  unzip -o -q "$z" -d $d && find $d -type f -printf "%s\t%P\n" | head -60
done
echo "=== KEY FILES ==="
find $B -iname "*.keystore" -o -iname "*.jks" -o -iname "signing-key-info*" | while read f; do echo "FOUND: $f $(stat -c %s "$f")"; done
echo "=== JAVA ==="
if ! command -v keytool >/dev/null; then
  DEBIAN_FRONTEND=noninteractive apt-get update -qq >/dev/null 2>&1
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openjdk-17-jdk-headless >/dev/null 2>&1
fi
command -v keytool && java -version 2>&1 | head -1
echo "=== FINGERPRINTS (target 50:B1:7C:F3...F6:D0) ==="
for ks in $(find $B -iname "*.keystore" -o -iname "*.jks"); do
  info=$(dirname "$ks")/signing-key-info.txt
  pw=""
  [ -f "$info" ] && pw=$(grep -i -m1 "store password\|keystore password\|password" "$info" | sed 's/.*:[[:space:]]*//' | tr -d '\r')
  echo "KS: $ks"
  keytool -list -v -keystore "$ks" -storepass "$pw" 2>/dev/null | grep -E "Alias name|SHA256:" | sed 's/^[[:space:]]*//'
  [ -f "$info" ] && echo "info keys: $(grep -o '^[^:]*:' "$info" | tr '\n' ' ')"
done
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.
