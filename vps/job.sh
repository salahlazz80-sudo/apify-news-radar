cat > /opt/dischem/srv.py <<'EOF'
import base64,gzip,http.server,os,re
T='/56ed4f3d73e71d02';D='/opt/dischem'
PAGE=b'''<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;padding:40px">
<h2>Envoyer le fichier au serveur</h2>
<input type="file" id="f"> <button onclick="go()">Envoyer</button><p id="s"></p>
<script>async function go(){const f=document.getElementById('f').files[0];if(!f)return;
document.getElementById('s').textContent='Envoi en cours... '+f.name;
const r=await fetch('raw/'+encodeURIComponent(f.name.replace(/[^\\w.-]/g,'_')),{method:'POST',body:f});
document.getElementById('s').textContent=r.ok?'OK - fichier recu ('+f.size+' octets)':'Erreur '+r.status;}</script>'''
class H(http.server.BaseHTTPRequestHandler):
    def _s(self,c,b,t='text/plain'):
        self.send_response(c);self.send_header('Content-Type',t);self.end_headers();self.wfile.write(b)
    def do_GET(self):
        p=self.path
        if p==T+'/':return self._s(200,b'<html><body>ok</body></html>','text/html')
        if p==T+'/upload/':return self._s(200,PAGE,'text/html; charset=utf-8')
        m=re.fullmatch(T+r'/out/([\w.-]+)',p)
        if m and os.path.isfile(D+'/out/'+m[1]):return self._s(200,open(D+'/out/'+m[1],'rb').read())
        self._s(404,b'no')
    def do_POST(self):
        n=int(self.headers['Content-Length'])
        m=re.fullmatch(T+r'/upload/raw/([\w.-]+)',self.path)
        if m:
            os.makedirs(D+'/uploads',exist_ok=True)
            with open(D+'/uploads/'+m[1],'wb') as f:
                left=n
                while left>0:
                    b=self.rfile.read(min(left,1<<20));f.write(b);left-=len(b)
            return self._s(200,b'saved')
        m=re.fullmatch(T+r'/up/([\w.-]+)',self.path)
        if not m:return self._s(404,b'no')
        b=gzip.decompress(base64.b64decode(self.rfile.read(n)))
        open(D+'/in/'+m[1],'wb').write(b);self._s(200,b'saved %d'%len(b))
os.makedirs(D+'/in',exist_ok=True);os.makedirs(D+'/out',exist_ok=True)
http.server.ThreadingHTTPServer(('',8765),H).serve_forever()
EOF
pkill -f "python3 srv.py" ; sleep 1
cd /opt/dischem && nohup python3 srv.py > srv.log 2>&1 &
sleep 2; ss -ltn | grep 8765 && echo SRV2_OK
python3 --version; java -version 2>&1 | head -1; free -g | head -2; df -h / | tail -1
