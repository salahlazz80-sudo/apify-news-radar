#!/usr/bin/env python3
# METACULUS_V5 - fix MiniBench (0 questions handled): resolve the real MiniBench tournament ID,
# fetch open questions explicitly, then forecast them. Prints counts only (no publish here).
import shutil, subprocess, time
APP = "/opt/contests/metaculus"; BOT = APP + "/bot.py"
s = open(BOT, encoding="utf-8").read()
if "METACULUS_V5" in s: raise SystemExit("DEJA INSTALLE")
A = '''                got = await bot.forecast_on_tournament(t, return_exceptions=True)'''
B = '''                got = []  # METACULUS_V5
                for tid in tournament_ids(t):
                    try:
                        qs = MetaculusApi.get_all_open_questions_from_tournament(tid)
                    except Exception as e:
                        print("  id", tid, "ERR", str(e)[:120]); continue
                    print("  id", tid, "open questions:", len(qs))
                    if qs:
                        got = await bot.forecast_questions(qs, return_exceptions=True)
                        break'''
H = '''def tournament_ids(t):  # METACULUS_V5
    if t != "minibench":
        return [t]
    ids = [getattr(MetaculusApi, "CURRENT_MINIBENCH_ID", None)]
    try:
        tok = os.getenv("METACULUS_TOKEN", "")
        req = urllib.request.Request("https://www.metaculus.com/api/posts/?tournaments=minibench&statuses=open&limit=3",
                                     headers={"Authorization": "Token " + tok, **UA})
        for p in json.loads(urllib.request.urlopen(req, timeout=30).read()).get("results", []):
            for tr in ((p.get("projects") or {}).get("tournament") or []):
                ids.append(tr.get("id")); ids.append(tr.get("slug"))
    except Exception as e:
        print("  minibench lookup ERR", str(e)[:120])
    ids.append("minibench")
    out = []
    for x in ids:
        if x and x not in out: out.append(x)
    return out

def make_bot(publish):'''
if s.count(A) != 1 or s.count("def make_bot(publish):") != 1:
    raise SystemExit("ECHEC ancres")
b = BOT + ".bak_v4." + time.strftime("%H%M"); shutil.copy(BOT, b)
s = s.replace(A, B, 1).replace("def make_bot(publish):", H, 1)
open(BOT, "w", encoding="utf-8").write(s)
r = subprocess.run([APP + "/venv/bin/python", "-m", "py_compile", BOT], capture_output=True, text=True)
if r.returncode:
    shutil.copy(b, BOT); raise SystemExit("ERREUR, restaure: " + r.stderr[:300])
chk = '''
import sys; sys.argv=["x"]; sys.path.insert(0,"%s")
import bot
for t in bot.TOURNAMENTS:
    for tid in bot.tournament_ids(t):
        try: print(t, "->", tid, "open:", len(bot.MetaculusApi.get_all_open_questions_from_tournament(tid)))
        except Exception as e: print(t, "->", tid, "ERR", str(e)[:100])
''' % APP
r = subprocess.run([APP + "/venv/bin/python", "-c", chk], capture_output=True, text=True, cwd=APP)
print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "WARNING" not in l)[-1500:])
print("METACULUS_V5 OK (sauvegarde %s). Le cron horaire utilise deja la nouvelle version." % b)
