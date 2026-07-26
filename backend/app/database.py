import os
import json
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "dialysis.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    weight_kg = Column(Float, nullable=False)
    kidney_stage = Column(Integer, default=5)
    has_diabetes = Column(Integer, default=0)
    bed_number = Column(Integer, nullable=False, unique=True)
    gender = Column(String, default="M")
    primary_nephrologist = Column(String, default="Dr. Sarah Jenkins")
    created_at = Column(DateTime, default=datetime.utcnow)

    telemetries = relationship("SensorTelemetry", back_populates="patient")
    predictions = relationship("PredictionLog", back_populates="patient")
    alerts = relationship("AlertLog", back_populates="patient")

class DialysisSession(Base):
    __tablename__ = "dialysis_sessions"

    id = Column(String, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    start_time = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="IN_PROGRESS")  # IN_PROGRESS, COMPLETED
    target_uf_ml = Column(Float, default=2500.0)
    current_uf_ml = Column(Float, default=0.0)

class SensorTelemetry(Base):
    __tablename__ = "sensor_telemetry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    session_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    minute = Column(Integer, default=0)
    
    # Vitals
    heart_rate = Column(Float, nullable=False)
    systolic_bp = Column(Float, nullable=False)
    diastolic_bp = Column(Float, nullable=False)
    spo2 = Column(Float, nullable=False)
    temperature = Column(Float, nullable=False)
    
    # Machine Sensors
    blood_flow_rate = Column(Float, default=300.0)
    venous_pressure = Column(Float, default=145.0)
    arterial_pressure = Column(Float, default=-140.0)
    ultrafiltration_rate = Column(Float, default=800.0)

    patient = relationship("Patient", back_populates="telemetries")

class PredictionLog(Base):
    __tablename__ = "prediction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    session_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    risk_score = Column(Integer, nullable=False)
    risk_tier = Column(String, nullable=False)  # Low, Moderate, High, Critical
    risk_probability = Column(Float, nullable=False)
    estimated_time_mins = Column(Integer, nullable=True)
    top_drivers_json = Column(Text, nullable=True)

    patient = relationship("Patient", back_populates="predictions")

class AlertLog(Base):
    __tablename__ = "alert_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    session_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    alert_type = Column(String, nullable=False)  # Hypotension, Cardiac Event, Hypoxemia, Venous Blockage
    risk_score = Column(Integer, nullable=False)
    message = Column(Text, nullable=False)
    recommended_actions_json = Column(Text, nullable=False)
    status = Column(String, default="ACTIVE")  # ACTIVE, ACKNOWLEDGED, RESOLVED

    patient = relationship("Patient", back_populates="alerts")

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Seed initial 4 patients if database is newly created
    db = SessionLocal()
    if db.query(Patient).count() == 0:
        seed_patients = [
            Patient(id="P101", name="Robert Chen", age=68, weight_kg=76.5, kidney_stage=5, has_diabetes=1, bed_number=1, gender="M", primary_nephrologist="Dr. Sarah Jenkins"),
            Patient(id="P102", name="Maria Garcia", age=54, weight_kg=62.0, kidney_stage=4, has_diabetes=0, bed_number=2, gender="F", primary_nephrologist="Dr. Alex Rivera"),
            Patient(id="P103", name="James Wilson", age=72, weight_kg=81.0, kidney_stage=5, has_diabetes=1, bed_number=3, gender="M", primary_nephrologist="Dr. Sarah Jenkins"),
            Patient(id="P104", name="Elena Rostova", age=61, weight_kg=68.4, kidney_stage=5, has_diabetes=0, bed_number=4, gender="F", primary_nephrologist="Dr. Michael Vance")
        ]
        db.add_all(seed_patients)
        db.commit()
        print("Initialized SQLite DB and seeded 4 dialysis bed profiles.")
    db.close()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
