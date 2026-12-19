# CivicResolve AI — Hackathon Starter

This is a Flask + SQLite prototype for the CivicResolve GOV-01 challenge.

## Included features
- Separate role-based Citizen, Supervisor and Authorised Official dashboards.
- Citizen complaint submission with location, description and original problem photo.
- Supervisor case queue showing the same complaint and original citizen photo.
- Supervisor after-work photo upload and work notes.
- Citizen accepts the proposed resolution or disputes it, with optional new evidence.
- Authorised official makes the final decision: Resolved, Reopened or Escalated.
- Case history / audit trail so transfers and decisions remain visible.
- Explainable keyword-based department and priority suggestions.
- Possible duplicate detection baseline; flags cases for human review and never auto-rejects.
- Olostep Search API integration for public information research.
- Weather page using Open-Meteo current conditions and rainfall forecast.

## Run on Windows / VS Code
Open the extracted `CivicResolve-AI` folder in VS Code. If prompted, choose **Trust this folder**.

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env`, add your own Olostep key and a private Flask secret. Then run:

```powershell
.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and keep the terminal running.

## Demo accounts
- Citizen: `citizen@demo.com` / `Citizen123!`
- Supervisor: `supervisor@demo.com` / `Officer123!`
- Authorised official: `admin@demo.com` / `Admin123!`

New public registrations are citizen-only. Demo supervisor and official accounts are for local hackathon demonstration only.

## Olostep
The Supervisor/Admin Olostep page calls `POST https://api.olostep.com/v1/searches` using the `OLOSTEP_API_KEY` stored server-side in `.env`. Use it to discover public municipal guidelines, department responsibilities or public weather API sources. If the key is missing, the app displays a setup message. Never expose the key in browser JavaScript or commit `.env`.

Official docs: https://docs.olostep.com/get-started/quickstart and https://www.olostep.com/searches-endpoint

## Weather / XGBoost note
The Weather page fetches live conditions and rainfall from Open-Meteo. It is supporting context only. This ZIP does **not** claim to include a trained XGBoost model. To train a credible risk model, first collect historical rainfall, location, complaint records and verified incident outcomes, then split data for training/testing and evaluate it. Do not show an untrained model as a working prediction.

## Honest prototype limitations
- Department and urgency outputs are rule-based suggestions, not a production LLM.
- Duplicate matching uses a simple text similarity baseline; nearby separate incidents need human review.
- Uploaded images are stored and displayed; computer-vision verification is not implemented.
- Weather is a demo integration, not a municipal alert service.
- This is not connected to any real government department. Use fictional/demo cases in your pitch.
- Before public deployment, add CSRF protection, stronger secret management, rate limiting, secure admin provisioning, backups and production hosting settings.


## Interactive map and dashboard upgrade
- Citizen and supervisor dashboards include an interactive Leaflet/OpenStreetMap map.
- Citizens can click the map to set the complaint latitude/longitude during submission.
- Case details show a map marker and a Google Maps link when coordinates exist.
- Dashboard map markers are shown only for saved coordinates; no location is fabricated.
- Map tiles require an internet connection.

Run from this folder in PowerShell:
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```
Then open http://127.0.0.1:5000.
