import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from storage import database, vitals, latest_vitals, alerts, policies, patients

def ulid() -> str:
    return uuid.uuid4().hex

async def get_or_create_patient(pid: str, name: str = "Patient") -> Dict[str, Any]:
    row = await database.fetch_one(patients.select().where(patients.c.id == pid))
    if row:
        return dict(row)
    await database.execute(patients.insert().values(id=pid, name=name))
    return {"id": pid, "name": name}

async def get_policy(patient_id: str) -> Dict[str, Any]:
    row = await database.fetch_one(policies.select().where(policies.c.patient_id == patient_id))
    if row:
        return dict(row)
    policy = {"patient_id": patient_id, "hr_min": 40, "hr_max": 140, "spo2_min": 92}
    await database.execute(policies.insert().values(**policy))
    return policy

def severity_for(reading: Dict[str, Any], policy: Dict[str, Any]) -> Optional[str]:
    sev = None
    hr = reading.get("hr")
    spo2 = reading.get("spo2")
    if hr is not None:
        if hr < policy["hr_min"] - 10 or hr > policy["hr_max"] + 10:
            sev = "critical"
        elif hr < policy["hr_min"] or hr > policy["hr_max"]:
            sev = "high"
    if spo2 is not None:
        if spo2 < policy["spo2_min"] - 4:
            sev = "critical"
        elif spo2 < policy["spo2_min"]:
            sev = max(sev, "high") if sev else "high"
    return sev

async def ingest_reading(reading: Dict[str, Any]) -> Dict[str, Any]:
    vid = ulid()
    await database.execute(vitals.insert().values(
        id=vid,
        ts=reading["ts"],
        patient_id=reading["patient_id"],
        device_id=reading["device_id"],
        hr=reading.get("hr"),
        spo2=reading.get("spo2"),
        steps=reading.get("steps"),
        motion=reading.get("motion"),
    ))
    await database.execute(latest_vitals.insert().values(
        patient_id=reading["patient_id"],
        ts=reading["ts"],
        hr=reading.get("hr"),
        spo2=reading.get("spo2"),
        steps=reading.get("steps"),
        motion=reading.get("motion"),
    ).prefix_with("OR REPLACE"))

    policy = await get_policy(reading["patient_id"])
    sev = severity_for(reading, policy)
    alert_obj = None
    if sev:
        aid = ulid()
        alert = {
            "id": aid,
            "patient_id": reading["patient_id"],
            "type": "threshold",
            "severity": sev,
            "status": "open",
            "opened_at": reading["ts"],
            "resolved_at": None,
            "context": {"reading": reading, "policy": policy},
        }
        await database.execute(alerts.insert().values(**alert))
        alert_obj = alert
    return {"latest": reading, "alert": alert_obj}

async def list_patients():
    rows = await database.fetch_all(patients.select())
    return [dict(r) for r in rows]

async def get_latest(patient_id: str):
    row = await database.fetch_one(latest_vitals.select().where(latest_vitals.c.patient_id == patient_id))
    return dict(row) if row else None

async def get_vitals_window(patient_id: str, since: datetime):
    query = vitals.select().where(
        (vitals.c.patient_id == patient_id) & (vitals.c.ts >= since)
    ).order_by(vitals.c.ts.asc())
    rows = await database.fetch_all(query)
    return [dict(r) for r in rows]

async def list_alerts(patient_id: str | None = None, status: str | None = None):
    query = alerts.select()
    if patient_id:
        query = query.where(alerts.c.patient_id == patient_id)
    if status:
        query = query.where(alerts.c.status == status)
    query = query.order_by(alerts.c.opened_at.desc())
    rows = await database.fetch_all(query)
    return [dict(r) for r in rows]

async def update_alert_status(alert_id: str, status: str):
    from datetime import datetime as dt
    await database.execute(alerts.update().where(alerts.c.id == alert_id).values(status=status, resolved_at=dt.utcnow() if status=="resolved" else None))
