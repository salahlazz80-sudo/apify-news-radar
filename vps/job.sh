cd /opt/dischem/uploads && ls -la
for f in *.json; do echo "== $f"; python3 - "$f" <<'PY'
import json,sys,re
d=json.load(open(sys.argv[1]))
def walk(x,p=""):
    if isinstance(x,dict):
        for k,v in x.items(): walk(v,p+"."+k)
    elif isinstance(x,list):
        print(p,"[list len %d]"%len(x)); [walk(v,p+"[%d]"%i) for i,v in enumerate(x[:3])]
    else:
        s=str(x)
        if re.search(r"pass|secret|token|key(?!s)|alias",p,re.I) and not re.search(r"keystore.?path|file",p,re.I): s="<REDACTED len=%d>"%len(s)
        print(p,"=",s[:120])
walk(d)
PY
done
for f in *.aab *.apk; do echo "== $f"; unzip -l "$f" | grep -E "META-INF|AndroidManifest|base/manifest" | head; done
