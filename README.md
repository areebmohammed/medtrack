# MedTrack — Dual-Mode (Local + AWS)

Real-time-ish patient vitals monitoring app that runs **locally** for free and also has an **AWS mode** you can deploy with CDK.

- **Local mode:** FastAPI + WebSocket + SQLite + React (instant run in VS Code)
- **AWS mode:** API Gateway + Lambda + DynamoDB (polling every 2s), deploy via CDK

> Note: To keep AWS setup fast and low-cost, AWS mode uses HTTP polling instead of WebSockets/AppSync. It still demonstrates ingestion, storage, query, and alert workflows with AWS-native services.

---

## Quick Start — Local Mode (no cloud, recommended first)

### Prereqs
- Python 3.10+
- Node 18+ and npm

### 1) Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

### 2) Frontend
```bash
cd frontend
# set mode to local (writes public/config.json)
./set-mode.sh local      # or: powershell -ExecutionPolicy Bypass -File .\set-mode.ps1 local
npm install
npm run dev              # http://localhost:5173
```

### 3) Simulator — send fake vitals
```bash
cd simulator
python publish.py --patient-id p1 --device-id d1 --rate 1.0
```

Open **http://localhost:5173**. You’ll see live vitals (via WebSocket), a 24h chart, policies, and an alert queue.

---

## AWS Mode — Deploy to Your AWS Account

### What this deploys
- **HTTP API** (API Gateway) with routes:
  - `POST /ingest`
  - `GET /latest/{patientId}`
  - `GET /vitals/{patientId}?hours=24`
  - `GET /alerts?patientId=...&status=...`
  - `POST /alerts/{alertId}/ack` and `/resolve`
  - `POST /policies/{patientId}`
- **DynamoDB tables** for vitals, latest, alerts, patients, policies
- **Lambdas** to implement all routes

### Prereqs
- Node 18+ and npm
- AWS CLI configured (`aws configure`)
- CDK installed: `npm i -g aws-cdk`
- (First time per account/region) **Bootstrap**: `cdk bootstrap`

### Deploy
```bash
cd infra/cdk
npm install
npm run build
cdk deploy
```
When it finishes, copy the `ApiUrl` output.

### Point the frontend to AWS
```bash
cd frontend
# create AWS config with your API URL
cp public/config.aws.example.json public/config.aws.json
# edit public/config.aws.json -> set "apiBase" to the ApiUrl output
./set-mode.sh aws     # or powershell .\set-mode.ps1 aws
npm run dev
```
The app will now **poll** AWS every ~2 seconds for latest/alerts. The simulator can target AWS too:
```bash
cd simulator
python publish.py --url https://<your-api-id>.execute-api.<region>.amazonaws.com/ingest
```

> Tip: Keep SMS off in dev to avoid costs; this stack doesn’t provision SNS by default. Alerts are visible in the UI.

---

## Project Structure
```
medtrack_dualmode/
  backend/             # Local mode FastAPI server
  frontend/            # React app; reads public/config.json to choose mode
  simulator/           # CLI to publish vitals
  infra/
    cdk/               # AWS CDK app (TypeScript)
    lambdas/           # Python Lambda handlers for API routes
```
- In **local mode**, the frontend connects to `ws://localhost:8000/ws` for real-time updates.
- In **AWS mode**, the frontend calls `https://...execute-api...` endpoints (polling).

---

## Resume bullets you can claim (after you deploy AWS mode once)
- Designed and deployed a serverless ingestion + query layer with **API Gateway, Lambda, DynamoDB** using **CDK (IaC)**.
- Implemented alert workflows and threshold policies; built React dashboard consuming AWS APIs.
- Built dual-mode architecture: local WebSocket dev loop, cloud deployment for production-like behavior.

If you want to extend to **AppSync subscriptions**, **IoT Core**, or **SNS**, those can be added on top of this foundation.
