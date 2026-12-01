\# DEPLOYMENT.md — End-to-End Architecture \& Deployment Guide (Vercel + Render + Blynk)



\## 1. End-to-End Telemetry Flow

1\. \*\*Hardware Nodes:\*\* Collar ESP32 (`TMPL350aBT-ZS`), Left/Right Leg NodeMCU ESP8266 (`TMPL3\_es2XzuB`), and Farm Unit ESP32 (`TMPL3AVqyP4JI`) publish readings to Blynk Cloud (`https://blynk.cloud`).

2\. \*\*Backend Collector (`blynk\_collector.py`):\*\* Polls Blynk Cloud exclusively on the backend using `.env` secrets (`BLYNK\_COLLAR\_TOKEN`, `BLYNK\_LEG\_LEFT\_TOKEN`, `BLYNK\_LEG\_RIGHT\_TOKEN`, `BLYNK\_FARM\_TOKEN`), validates sensor ranges, tracks device heartbeats and stale readings, and writes `actual` rows to SQLite.

3\. \*\*AI \& Risk Engines:\*\* Aligns 30s windows (`feature\_processor.py`), updates rolling per-animal baselines (`baseline\_engine.py`), detects behaviour anomalies via Isolation Forest (`ml\_risk\_engine.py`), evaluates all 8 health risk categories (`condition\_risk\_engine.py`), generates deduplicated alerts (`explainable\_alerts.py`), and logs adaptive cadence (`adaptive\_monitor.py`).

4\. \*\*FastAPI + WebSocket (`api.py`):\*\* Serves REST endpoints and `/ws/live` to the React dashboard.

5\. \*\*React Dashboard on Vercel:\*\* Connects strictly to `VITE\_API\_BASE\_URL` and `VITE\_WS\_URL` — zero Blynk tokens or secrets ever exist in frontend code or GitHub.



\## 2. Backend Deployment (Render)

\- \*\*Root Directory:\*\* `backend`

\- \*\*Build Command:\*\* `pip install --only-binary=:all: -r requirements.txt`

\- \*\*Start Command:\*\* `uvicorn api:app --host 0.0.0.0 --port $PORT`

\- \*\*Environment Variables (Set in Render Dashboard — never commit `.env`):\*\*

&#x20; - `BLYNK\_SERVER`

&#x20; - `BLYNK\_COLLAR\_TOKEN`

&#x20; - `BLYNK\_LEG\_LEFT\_TOKEN`

&#x20; - `BLYNK\_LEG\_RIGHT\_TOKEN`

&#x20; - `BLYNK\_FARM\_TOKEN`

&#x20; - `POLL\_INTERVAL\_SECONDS`

&#x20; - `SQLITE\_DB\_PATH` (Note: Render free ephemeral disk resets on redeploy; attach a persistent disk or migrate to managed PostgreSQL for durable production storage.)

&#x20; - `FRONTEND\_ORIGIN` (Your Vercel production URL, e.g., `https://your-app.vercel.app`)



\## 3. Frontend Deployment (Vercel)

\- \*\*Root Directory:\*\* `frontend`

\- \*\*Build Command:\*\* `npm run build`

\- \*\*Output Directory:\*\* `dist`

\- \*\*Environment Variables (Set in Vercel Project Settings):\*\*

&#x20; - `VITE\_API\_BASE\_URL` (`https://<your-render-service>.onrender.com`)

&#x20; - `VITE\_WS\_URL` (`wss://<your-render-service>.onrender.com/ws/live`)



\## 4. Local Run Commands

\- \*\*Terminal 1 (FastAPI Backend):\*\*

&#x20; ```cmd

&#x20; cd "C:\\Users\\garvit yadav\\Desktop\\Livestock\_AI\_Platform"

&#x20; venv\\Scripts\\activate

&#x20; set PYTHONPATH=backend \&\& uvicorn api:app --reload --host 0.0.0.0 --port 8000

