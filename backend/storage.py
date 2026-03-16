# import os
# import databases
# import sqlalchemy
# from sqlalchemy import Column, String, Integer, Float, DateTime, JSON
# from datetime import datetime

# DB_URL = os.getenv("DB_URL", "sqlite:///./medtrack.db")
# database = databases.Database(DB_URL)
# metadata = sqlalchemy.MetaData()

import os
from pathlib import Path
import databases
import sqlalchemy
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON

# Fix the database path
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "medtrack.db"
DB_URL = os.getenv("DB_URL", f"sqlite:///{DB_PATH}")

database = databases.Database(DB_URL)
metadata = sqlalchemy.MetaData()

vitals = sqlalchemy.Table(
    "vitals",
    metadata,
    Column("id", String, primary_key=True),
    Column("ts", DateTime, index=True),
    Column("patient_id", String, index=True),
    Column("device_id", String, index=True),
    Column("hr", Integer),
    Column("spo2", Integer),
    Column("steps", Integer),
    Column("motion", Float),
)

latest_vitals = sqlalchemy.Table(
    "latest_vitals",
    metadata,
    Column("patient_id", String, primary_key=True),
    Column("ts", DateTime),
    Column("hr", Integer),
    Column("spo2", Integer),
    Column("steps", Integer),
    Column("motion", Float),
)

alerts = sqlalchemy.Table(
    "alerts",
    metadata,
    Column("id", String, primary_key=True),
    Column("patient_id", String, index=True),
    Column("type", String),
    Column("severity", String),
    Column("status", String),
    Column("opened_at", DateTime),
    Column("resolved_at", DateTime, nullable=True),
    Column("context", JSON),
)

patients = sqlalchemy.Table(
    "patients",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String),
)

policies = sqlalchemy.Table(
    "policies",
    metadata,
    Column("patient_id", String, primary_key=True),
    Column("hr_min", Integer),
    Column("hr_max", Integer),
    Column("spo2_min", Integer),
)

engine = sqlalchemy.create_engine(DB_URL)
metadata.create_all(engine)
