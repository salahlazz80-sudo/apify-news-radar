"""News Radar: Google News RSS + GDELT DOC API, merged and de-duplicated."""
import re, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
from apify import Actor

UA = {"User-Agent": "Mozilla/5.0 (compatible; NewsRadarActor/0.1)"}
GDELT_LANG = {"en": "english", "fr": "french", "de": "german", "es": "spanish", "it": "italian", "ar": "arabic"}

def norm_title(t: str) -> str:
    t = re.sub(r"\s+-\s+[^-]{2,60}$", "", t or "")          # drop trailing " - Source"
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()

async def google_news(client, q, days, lang, limit):
    hl, gl = lang, lang.split("-")[1]
    url = ("https://news.google.com/rss/search?q=%s&hl=%s&gl=%s&ceid=%s:%s"
           % (urllib.parse.quote(f"{q} when:{days}d"), hl, gl, gl, hl.split("-")[0]))
    r = await client.get(url); r.raise_for_status()
    out = []
    for it in ET.fromstring(r.text).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = it.find("source")
        pub = it.findtext("pubDate")
        try: pub = parsedate_to_datetime(pub).astimezone(timezone.utc).isoformat()
        except Exception: pass
        out.append({"title": title, "url": it.findtext("link"), "source": src.text if src is not None else None,
                    "published": pub, "provider": "google_news"})
        if len(out) >= limit: break
    return out

async def gdelt(client, q, days, lang, limit):
    lg = GDELT_LANG.get(lang.split("-")[0], "english")
    url = ("https://api.gdeltproject.org/api/v2/doc/doc?query=%s&mode=artlist&format=json&maxrecords=%d&timespan=%dd&sourcelang=%s"
           % (urllib.parse.quote(q), min(limit, 250), days, lg))
    r = await client.get(url)
    if r.status_code != 200 or not r.text.strip().startswith("{"): return []
    out = []
    for a in r.json().get("articles", []):
        d = a.get("seendate", "")
        try: d = datetime.strptime(d, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()
        except Exception: pass
        out.append({"title": a.get("title"), "url": a.get("url"), "source": a.get("domain"),
                    "published": d, "provider": "gdelt", "country": a.get("sourcecountry")})
    return out[:limit]

async def main():
    async with Actor:
        inp = await Actor.get_input() or {}
        queries = [q.strip() for q in inp.get("queries", []) if q and q.strip()]
        days = int(inp.get("days", 7)); limit = int(inp.get("maxPerQuery", 50))
        lang = inp.get("language", "en-US"); sources = inp.get("sources", ["google", "gdelt"])
        if not queries:
            raise ValueError("Please give at least one keyword in 'queries'.")
        total = 0
        async with httpx.AsyncClient(headers=UA, timeout=30, follow_redirects=True) as client:
            for q in queries:
                rows = []
                for name, fn in (("google", google_news), ("gdelt", gdelt)):
                    if name in sources:
                        try: rows += await fn(client, q, days, lang, limit)
                        except Exception as e: Actor.log.warning(f"{name} failed for '{q}': {e}")
                seen, uniq = set(), []
                for r in rows:
                    k = norm_title(r.get("title"))
                    if k and k not in seen:
                        seen.add(k); r["query"] = q; uniq.append(r)
                uniq.sort(key=lambda r: str(r.get("published") or ""), reverse=True)
                uniq = uniq[:limit]
                await Actor.push_data(uniq)
                total += len(uniq)
                Actor.log.info(f"'{q}': {len(uniq)} articles")
        Actor.log.info(f"Done: {total} articles")
