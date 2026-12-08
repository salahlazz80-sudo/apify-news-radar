"""BODACC monitor: new companies, sales of businesses, insolvencies and closures in France (official open data)."""
import json
from datetime import date, timedelta
import httpx
from apify import Actor

API = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records"
UA = {"User-Agent": "Apify-BodaccMonitor/1.0"}
FAMILIES = {"creations": "Créations", "sales": "Ventes et cessions", "insolvency": "Procédures collectives",
            "closures": "Radiations", "modifications": "Modifications diverses", "accounts": "Dépôts des comptes",
            "immatriculations": "Immatriculations", "conciliation": "Procédures de conciliation", "other": "Annonces diverses"}


def parse(s):
    try: return json.loads(s) if isinstance(s, str) else (s or {})
    except Exception: return {}


def activity(r):
    e = (parse(r.get("listeetablissements")) or {}).get("etablissement")
    if isinstance(e, list): e = e[0] if e else {}
    return (e or {}).get("activite") if isinstance(e, dict) else None


def row(r):
    p = (parse(r.get("listepersonnes")) or {}).get("personne") or {}
    if isinstance(p, list): p = p[0] if p else {}
    j = parse(r.get("jugement"))
    act = parse(r.get("acte"))
    reg = r.get("registre") or []
    return {"date": r.get("dateparution"), "family": r.get("familleavis_lib"), "type": r.get("typeavis_lib"),
            "company": r.get("commercant") or p.get("denomination"), "siren": (reg[0] if reg else None),
            "legal_form": p.get("formeJuridique"), "capital": ((p.get("capital") or {}).get("montantCapital")),
            "activity": activity(r),
            "city": r.get("ville"), "postal_code": r.get("cp"), "department": r.get("numerodepartement"),
            "court": r.get("tribunal"), "judgment": j.get("nature") if j else None, "judgment_date": j.get("date") if j else None,
            "act_date": (act.get("dateImmatriculation") or act.get("dateCommencementActivite")) if act else None,
            "url": r.get("url_complete"), "announcement_id": r.get("id")}


async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        fams = [FAMILIES.get(f, f) for f in (inp.get("eventTypes") or ["creations", "insolvency"])]
        days = int(inp.get("daysBack", 7)); maxr = int(inp.get("maxResults", 500))
        where = [f"dateparution >= date'{(date.today() - timedelta(days=days)).isoformat()}'",
                 "(" + " or ".join(f'familleavis_lib = "{f}"' for f in fams) + ")"]
        if inp.get("departments"):
            where.append("(" + " or ".join(f'numerodepartement = "{d}"' for d in inp["departments"]) + ")")
        if inp.get("postalCodes"):
            where.append("(" + " or ".join(f'cp = "{c}"' for c in inp["postalCodes"]) + ")")
        if inp.get("keyword"):
            where.append('search("%s")' % str(inp["keyword"]).replace('"', ''))
        got, off = 0, 0
        async with httpx.AsyncClient(headers=UA, timeout=60) as cl:
            while got < maxr and off < 9900:
                r = await cl.get(API, params={"where": " and ".join(where), "order_by": "dateparution desc",
                                              "limit": min(100, maxr - got), "offset": off})
                r.raise_for_status(); res = r.json().get("results") or []
                if not res: break
                await Actor.push_data([row(x) for x in res]); got += len(res); off += len(res)
        Actor.log.info(f"{got} BODACC announcements")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
