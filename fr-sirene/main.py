"""French Company Search (SIRENE / RNE) via the official free API recherche-entreprises.api.gouv.fr.
Respects opposition to commercial reuse: such companies are returned without personal data."""
import asyncio
import httpx
from apify import Actor

API = "https://recherche-entreprises.api.gouv.fr/search"
UA = {"User-Agent": "Apify-FrenchCompanySearch/1.0"}
TRANCHES = {"NN": "Non employeur", "00": "0 salarié", "01": "1-2", "02": "3-5", "03": "6-9", "11": "10-19", "12": "20-49",
            "21": "50-99", "22": "100-199", "31": "200-249", "32": "250-499", "41": "500-999", "42": "1000-1999",
            "51": "2000-4999", "52": "5000-9999", "53": "10000+"}


def flat(r, with_people):
    s = r.get("siege") or {}
    private = r.get("statut_diffusion") != "O" or r.get("opposition_diffusion_commerciale") is True
    row = {
        "siren": r.get("siren"), "siret_siege": s.get("siret"), "name": r.get("nom_complet"),
        "legal_name": r.get("nom_raison_sociale"), "naf_code": r.get("activite_principale"),
        "category": r.get("categorie_entreprise"), "employees": TRANCHES.get(r.get("tranche_effectif_salarie") or "", r.get("tranche_effectif_salarie")),
        "created": r.get("date_creation"), "status": "active" if r.get("etat_administratif") == "A" else "closed",
        "nature_juridique": r.get("nature_juridique"), "establishments_open": r.get("nombre_etablissements_ouverts"),
        "address": s.get("adresse"), "postal_code": s.get("code_postal"), "city": s.get("libelle_commune"),
        "latitude": s.get("latitude"), "longitude": s.get("longitude"), "vat_number": (r.get("tva") or {}).get("numero_tva") if isinstance(r.get("tva"), dict) else None,
        "commercial_reuse_opposition": bool(r.get("opposition_diffusion_commerciale")),
    }
    fin = r.get("finances") or {}
    if fin:
        y = sorted(fin)[-1]
        row.update(finance_year=y, revenue=fin[y].get("ca"), net_result=fin[y].get("resultat_net"))
    if with_people and not private:
        row["executives"] = [
            {"name": (" ".join(filter(None, [d.get("prenoms"), d.get("nom")])) if d.get("type_dirigeant") == "personne physique" else d.get("denomination")),
             "role": d.get("qualite")} for d in (r.get("dirigeants") or [])]
    row["source"] = "recherche-entreprises.api.gouv.fr (INSEE SIRENE / RNE)"
    return row


async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        queries = inp.get("queries") or ([inp["query"]] if inp.get("query") else [])
        maxr = int(inp.get("maxResults", 100))
        params = {k: inp[k] for k in ("code_postal", "departement", "activite_principale", "etat_administratif",
                                      "categorie_entreprise", "tranche_effectif_salarie") if inp.get(k)}
        with_people = bool(inp.get("includeExecutives", True))
        if not queries and not params:
            raise ValueError("Give at least one query or a filter (postal code, department, NAF code).")
        async with httpx.AsyncClient(headers=UA, timeout=30) as cl:
            for q in queries or [""]:
                got, page = 0, 1
                while got < maxr:
                    p = dict(params, page=page, per_page=25)
                    if q: p["q"] = q
                    r = await cl.get(API, params=p)
                    if r.status_code == 429:
                        await asyncio.sleep(2); continue
                    r.raise_for_status()
                    j = r.json(); res = j.get("results") or []
                    if not res: break
                    rows = [dict(flat(x, with_people), query=q) for x in res][: maxr - got]
                    await Actor.push_data(rows); got += len(rows)
                    if page >= (j.get("total_pages") or 1): break
                    page += 1; await asyncio.sleep(0.2)
                Actor.log.info(f"{q!r}: {got} companies")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
