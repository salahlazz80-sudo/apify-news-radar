# French Company Search – SIRENE / RNE

Find French companies and build B2B lead lists from the **official, free government database** (INSEE SIRENE + RNE via recherche-entreprises.api.gouv.fr). No API key, no login.

**Search by** company name or keyword, postal code, department, activity code (NAF/APE), status.

**You get for each company:** SIREN, SIRET of the head office, name, NAF code, size (employees), category (PME, ETI…), creation date, status, full address, GPS coordinates, latest revenue and net result when published, and executives (name and role).

## Use cases
- Lead generation: all plumbers in the 92, all bakeries in Lyon 3e, new SaaS companies in Paris
- Enrich a CRM with SIREN and addresses
- Market sizing by activity and area

## Privacy
Companies that opted out of commercial reuse are returned **without any personal data**. Birth dates are never output.

## Example input
```json
{"queries": ["boulangerie"], "code_postal": "75011", "maxResults": 100}
```
