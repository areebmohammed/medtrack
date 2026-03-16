import os
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta

from storage import database
from ws_manager import WSManager
import services

PORT = int(os.getenv("PORT", "8000"))
ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

app = FastAPI(title="MedTrack Local Server")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ORIGIN, "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api = APIRouter(prefix="/api")
ws_manager = WSManager()

@app.on_event("startup")
async def startup():
    await database.connect()
    await services.get_or_create_patient("p1", "Alice Smith")

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()

class IngestBody(BaseModel):
    ts: datetime
    patient_id: str
    device_id: str
    hr: int | None = None
    spo2: int | None = None
    steps: int | None = None
    motion: float | None = None

@api.get("/patients")
async def patients():
    return await services.list_patients()

@api.get("/latest/{patient_id}")
async def latest(patient_id: str):
    lv = await services.get_latest(patient_id)
    if not lv:
        raise HTTPException(404, "No data")
    return lv

@api.get("/vitals/{patient_id}")
async def vitals_window(patient_id: str, hours: int = 24):
    since = datetime.utcnow() - timedelta(hours=hours)
    return await services.get_vitals_window(patient_id, since)

class PolicyBody(BaseModel):
    hr_min: int | None = None
    hr_max: int | None = None
    spo2_min: int | None = None

@api.post("/policies/{patient_id}")
async def set_policy(patient_id: str, body: PolicyBody):
    policy = await services.get_policy(patient_id)
    for k in ["hr_min","hr_max","spo2_min"]:
        v = getattr(body, k)
        if v is not None:
            policy[k] = v
    from storage import policies
    await database.execute(policies.insert().values(**policy).prefix_with("OR REPLACE"))
    return policy

@api.get("/alerts")
async def get_alerts(patient_id: str | None = None, status: str | None = None):
    return await services.list_alerts(patient_id, status)

@api.post("/alerts/{alert_id}/ack")
async def ack_alert(alert_id: str):
    await services.update_alert_status(alert_id, "acked")
    return {"ok": True}

@api.post("/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: str):
    await services.update_alert_status(alert_id, "resolved")
    return {"ok": True}

@api.post("/ingest")
async def ingest(body: IngestBody):
    result = await services.ingest_reading(body.model_dump())
    await ws_manager.broadcast({"type": "latest", "data": result["latest"]})
    if result["alert"]:
        await ws_manager.broadcast({"type": "alert", "data": result["alert"]})
    return {"ok": True}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            _ = await ws.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(ws)
# add below the existing @api.post("/ingest") handler
@app.post("/ingest")
async def ingest_compat(body: IngestBody):
    # reuse the existing handler mounted at /api/ingest
    result = await services.ingest_reading(body.model_dump())
    await ws_manager.broadcast({"type": "latest", "data": result["latest"]})
    if result["alert"]:
        await ws_manager.broadcast({"type": "alert", "data": result["alert"]})
    return {"ok": True}



app.include_router(api)
