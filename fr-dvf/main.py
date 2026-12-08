"""French real-estate sale prices (DVF open data, data.gouv.fr geo-dvf) for any town."""
import csv, io, statistics
import httpx
from apify import Actor

UA = {"User-Agent": "Apify-FrenchPropertyPrices/1.0"}
GEO = "https://geo.api.gouv.fr/communes"
DVF = "https://files.data.gouv.fr/geo-dvf/latest/csv/{y}/communes/{dep}/{code}.csv"


async def towns(cl, items):
    out = []
    for t in items:
        t = str(t).strip()
        if len(t) == 5 and (t.isdigit() or t[:2] in ("2A", "2B")):
            # could be an INSEE code or a postal code: ask geo API
            r = await cl.get(GEO, params={"code": t, "fields": "nom,code,codeDepartement"})
            js = r.json() if r.status_code == 200 else []
            if not js:
                r = await cl.get(GEO, params={"codePostal": t, "fields": "nom,code,codeDepartement"})
                js = r.json() if r.status_code == 200 else []
        else:
            r = await cl.get(GEO, params={"nom": t, "fields": "nom,code,codeDepartement,population", "boost": "population", "limit": 1})
            js = r.json()[:1] if r.status_code == 200 else []
        if not js: Actor.log.warning(f"Town not found: {t}")
        out += js
    return out


async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        years = [int(y) for y in (inp.get("years") or [2025, 2024])]
        types = set(inp.get("propertyTypes") or ["Appartement", "Maison"])
        mode = inp.get("output", "both")
        maxr = int(inp.get("maxResults", 2000))
        async with httpx.AsyncClient(headers=UA, timeout=60, follow_redirects=True) as cl:
            for town in await towns(cl, inp.get("towns") or ["Colombes"]):
                rows = []
                for y in years:
                    r = await cl.get(DVF.format(y=y, dep=town["codeDepartement"], code=town["code"]))
                    if r.status_code != 200: continue
                    for d in csv.DictReader(io.StringIO(r.text)):
                        if d.get("nature_mutation") != "Vente" or d.get("type_local") not in types: continue
                        try:
                            price = float(d["valeur_fonciere"]); surf = float(d["surface_reelle_bati"] or 0)
                        except ValueError:
                            continue
                        if price <= 0 or surf <= 0: continue
                        rows.append({"town": town["nom"], "insee_code": town["code"], "date": d["date_mutation"],
                                     "type": d["type_local"], "price_eur": price, "surface_m2": surf,
                                     "price_per_m2": round(price / surf), "rooms": d.get("nombre_pieces_principales"),
                                     "address": " ".join(filter(None, [d.get("adresse_numero"), d.get("adresse_suffixe"), d.get("adresse_nom_voie")])),
                                     "postal_code": d.get("code_postal"), "land_m2": d.get("surface_terrain"),
                                     "latitude": d.get("latitude"), "longitude": d.get("longitude"), "mutation_id": d.get("id_mutation")})
                # one mutation can list the same sale several times: keep one line per mutation and type
                seen, uniq = set(), []
                for x in rows:
                    k = (x["mutation_id"], x["type"], x["surface_m2"])
                    if k not in seen: seen.add(k); uniq.append(x)
                if mode in ("both", "sales"):
                    await Actor.push_data([dict(x, record="sale") for x in uniq[:maxr]])
                if mode in ("both", "summary"):
                    summ = []
                    for t in sorted(types):
                        v = [x["price_per_m2"] for x in uniq if x["type"] == t and 300 < x["price_per_m2"] < 40000]
                        if v:
                            summ.append({"record": "summary", "town": town["nom"], "insee_code": town["code"], "type": t,
                                         "years": years, "sales": len(v), "median_price_per_m2": round(statistics.median(v)),
                                         "p25_price_per_m2": round(statistics.quantiles(v, n=4)[0]) if len(v) > 3 else None,
                                         "p75_price_per_m2": round(statistics.quantiles(v, n=4)[2]) if len(v) > 3 else None})
                    await Actor.push_data(summ)
                Actor.log.info(f"{town['nom']}: {len(uniq)} sales")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
