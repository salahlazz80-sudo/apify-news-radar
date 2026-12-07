# News Radar - Google News + GDELT keyword monitor

Get the **latest news for any keywords** in one clean, de-duplicated table: title, source, date and link. It merges two free sources:

- **Google News** (RSS search) - mainstream outlets, fast.
- **GDELT** - a global database that monitors news in 100+ languages every 15 minutes.

No API key, no login.

## Use cases
- Brand and competitor monitoring
- Market and crypto news feeds for trading research
- Feeding fresh news to AI agents and forecasting bots
- Daily news digests (schedule it and connect to Slack, Google Sheets or email)

## Input
| Field | Example | Notes |
|---|---|---|
| Keywords | `gold price`, `Nvidia` | one search per line |
| Look back (days) | 7 | 1-30 |
| Max articles per keyword | 50 | |
| Language / country | English (US) | Google News edition + GDELT language |
| Sources | google, gdelt | pick one or both |

## Output (one row per article)
```json
{"query": "gold price", "title": "Gold climbs as dollar slips", "source": "Reuters",
 "published": "2026-12-06T14:02:00+00:00", "url": "https://...", "provider": "google_news"}
```

## Notes
Articles are de-duplicated across sources by normalised title and sorted newest first. Respect the terms of the news publishers when reusing article content; the Actor returns headlines and links only.
