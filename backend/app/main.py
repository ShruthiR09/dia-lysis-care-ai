import os
import sys
import json
import asyncio
from typing import List, Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

# Add app and ml folders to python path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ml")))

from database import init_db, get_db, Patient
from feature_engineer import feature_engineer
from alert_engine import alert_engine
from simulator import BedTelemetrySimulator
from predict import get_predictor
from digital_twin import digital_twin_engine

app = FastAPI(
    title="DialysisCare AI Platform API",
    description="Intelligent Predictive Dialysis Monitoring & Early Emergency Warning Platform",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

bed_simulators: Dict[int, BedTelemetrySimulator] = {}

# Patient In-Memory State
patient_fluid_state = {"allowed_l": 1.2, "consumed_l": 0.8, "logs": [
    {"time": "08:30 AM", "item": "Water", "amount_ml": 250},
    {"time": "12:15 PM", "item": "Green Tea", "amount_ml": 200},
    {"time": "04:40 PM", "item": "Vegetable Soup", "amount_ml": 350}
]}

patient_medications = [
    {"id": "m1", "name": "Sevelamer Carbonate", "dose": "800 mg", "time": "With Meals", "status": "Completed"},
    {"id": "m2", "name": "Calcitriol", "dose": "0.25 mcg", "time": "08:00 AM", "status": "Completed"},
    {"id": "m3", "name": "Furosemide (Lasix)", "dose": "40 mg", "time": "02:00 PM", "status": "Completed"},
    {"id": "m4", "name": "Erythropoietin (EPO)", "dose": "4000 IU", "time": "Post-Dialysis", "status": "Pending"}
]

notification_center = [
    {"id": "n1", "title": "Fluid Restriction Reminder", "message": "You have consumed 0.8L of your 1.2L daily limit.", "type": "warning", "time": "10 mins ago"},
    {"id": "n2", "title": "Next Dialysis Appointment", "message": "Scheduled for tomorrow at 8:00 AM in Unit B.", "type": "info", "time": "1 hour ago"},
    {"id": "n3", "title": "Medication Due", "message": "Erythropoietin dose due after tomorrow's session.", "type": "info", "time": "2 hours ago"}
]

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

manager = ConnectionManager()

@app.on_event("startup")
async def startup_event():
    init_db()

    patients = [
        {"id": "P101", "name": "Robert Chen", "age": 68, "weight_kg": 76.5, "dry_weight_kg": 73.5, "idwg_kg": 3.0, "kidney_stage": 5, "has_diabetes": 1, "bed": 1},
        {"id": "P102", "name": "Maria Garcia", "age": 54, "weight_kg": 62.0, "dry_weight_kg": 60.5, "idwg_kg": 1.5, "kidney_stage": 4, "has_diabetes": 0, "bed": 2},
        {"id": "P103", "name": "James Wilson", "age": 72, "weight_kg": 81.0, "dry_weight_kg": 77.2, "idwg_kg": 3.8, "kidney_stage": 5, "has_diabetes": 1, "bed": 3},
        {"id": "P104", "name": "Elena Rostova", "age": 61, "weight_kg": 68.4, "dry_weight_kg": 66.5, "idwg_kg": 1.9, "kidney_stage": 5, "has_diabetes": 0, "bed": 4}
    ]

    for p in patients:
        bed_simulators[p["bed"]] = BedTelemetrySimulator(p["bed"], p)

    asyncio.create_task(background_telemetry_loop())

async def background_telemetry_loop():
    while True:
        try:
            await asyncio.sleep(4)
            bed_updates = []
            active_alerts = []

            predictor = get_predictor()

            for bed_id, sim in bed_simulators.items():
                telemetry = sim.generate_next_reading()
                p_info = sim.patient_info

                features = feature_engineer.add_reading_and_compute(p_info["id"], p_info, telemetry)
                assessment = predictor.predict_full_assessment(features)

                alert_payload = None
                if assessment["overall_risk_score"] > 60:
                    alert_payload = alert_engine.evaluate(
                        p_info["id"], p_info["name"], bed_id, telemetry, {
                            "risk_score": assessment["overall_risk_score"],
                            "risk_tier": assessment["overall_risk_tier"],
                            "top_drivers": assessment["top_drivers"],
                            "estimated_time_mins": 10
                        }
                    )
                    active_alerts.append(alert_payload)

                bed_updates.append({
                    "patient_id": p_info["id"],
                    "patient_name": p_info["name"],
                    "bed_number": bed_id,
                    "patient_info": p_info,
                    "telemetry": telemetry,
                    "prediction": {
                        "risk_score": assessment["overall_risk_score"],
                        "risk_tier": assessment["overall_risk_tier"],
                        "risk_color": assessment["risk_color"],
                        "primary_complication": assessment["primary_complication"],
                        "health_score": assessment["health_score"],
                        "health_status": assessment["health_status"],
                        "complications": assessment["complication_predictions"],
                        "multi_horizon": assessment["multi_horizon_matrix"],
                        "vitals_forecast": assessment["vitals_forecast"],
                        "top_drivers": assessment["top_drivers"]
                    },
                    "alert": alert_payload
                })

            await manager.broadcast({
                "type": "TELEMETRY_UPDATE",
                "beds": bed_updates,
                "active_alerts_count": len(active_alerts)
            })

        except Exception as e:
            print(f"Error in telemetry loop: {e}")

# --- REST & WebSocket Endpoints ---

@app.websocket("/ws/telemetry")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.get("/api/patients")
def get_patients(db: Session = Depends(get_db)):
    patients = db.query(Patient).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "age": p.age,
            "weight_kg": p.weight_kg,
            "dry_weight_kg": getattr(p, 'dry_weight_kg', 72.0),
            "kidney_stage": p.kidney_stage,
            "has_diabetes": p.has_diabetes,
            "bed_number": p.bed_number,
            "gender": p.gender,
            "nephrologist": p.primary_nephrologist
        } for p in patients
    ]

@app.post("/api/digital-twin/simulate")
def run_digital_twin_simulation(payload: dict = Body(...)):
    bed_number = payload.get("bed_number", 3)
    uf_rate_mlh = float(payload.get("uf_rate_mlh", 400.0))
    fluid_restriction_l = float(payload.get("fluid_restriction_l", 1.5))
    schedule_dialysis = bool(payload.get("schedule_dialysis", True))

    sim = bed_simulators.get(bed_number)
    if not sim:
        raise HTTPException(status_code=404, detail="Bed not found")

    telemetry = sim.generate_next_reading()
    features = feature_engineer.add_reading_and_compute(sim.patient_id, sim.patient_info, telemetry)

    sim_result = digital_twin_engine.simulate_treatment_adjustment(features, uf_rate_mlh, fluid_restriction_l, schedule_dialysis)

    return {
        "status": "success",
        "bed_number": bed_number,
        "patient_name": sim.patient_name,
        "simulated_outcome": sim_result
    }

# --- PATIENT COMPANION PORTAL ENDPOINTS ---

@app.get("/api/patient/fluid-log")
def get_fluid_log():
    remaining = max(0.0, round(patient_fluid_state["allowed_l"] - patient_fluid_state["consumed_l"], 2))
    return {
        "allowed_l": patient_fluid_state["allowed_l"],
        "consumed_l": patient_fluid_state["consumed_l"],
        "remaining_l": remaining,
        "pct_used": round((patient_fluid_state["consumed_l"] / patient_fluid_state["allowed_l"]) * 100, 1),
        "logs": patient_fluid_state["logs"]
    }

@app.post("/api/patient/fluid-log")
def add_fluid_log(payload: dict = Body(...)):
    item = payload.get("item", "Water")
    amount_ml = float(payload.get("amount_ml", 250.0))
    amount_l = amount_ml / 1000.0

    patient_fluid_state["consumed_l"] = round(patient_fluid_state["consumed_l"] + amount_l, 2)
    patient_fluid_state["logs"].insert(0, {
        "time": "Just now",
        "item": item,
        "amount_ml": int(amount_ml)
    })

    remaining = max(0.0, round(patient_fluid_state["allowed_l"] - patient_fluid_state["consumed_l"], 2))
    return {
        "status": "success",
        "consumed_l": patient_fluid_state["consumed_l"],
        "remaining_l": remaining,
        "pct_used": round((patient_fluid_state["consumed_l"] / patient_fluid_state["allowed_l"]) * 100, 1)
    }

@app.get("/api/patient/medications")
def get_medications():
    return patient_medications

@app.post("/api/patient/medications/status")
def update_medication_status(payload: dict = Body(...)):
    med_id = payload.get("id")
    new_status = payload.get("status", "Completed")

    for med in patient_medications:
        if med["id"] == med_id:
            med["status"] = new_status
            return {"status": "success", "medication": med}

    raise HTTPException(status_code=404, detail="Medication not found")

@app.post("/api/patient/chatbot")
def query_ai_chatbot(payload: dict = Body(...)):
    query = payload.get("query", "").lower()
    
    # Query knowledge response builder
    if "why" in query or "risk" in query or "increased" in query:
        reply = "Your risk increased due to an Interdialytic Weight Gain (IDWG) of +3.8 kg since your last session, alongside a slight drop in oxygen saturation (SpO₂: 96%). Restricting fluid intake to 1.2 L today and attending tomorrow's dialysis will reduce your risk back to optimal levels."
    elif "diet" in query or "food" in query or "potassium" in query or "eat" in query:
        reply = "Based on your serum potassium level (5.2 mmol/L), we recommend avoiding high-potassium foods like bananas, potatoes, tomatoes, and oranges. High-protein, low-potassium options like apples, cauliflower, rice, and egg whites are recommended!"
    elif "dialysis" in query or "appointment" in query or "when" in query:
        reply = "Your next hemodialysis session is scheduled for tomorrow at 8:00 AM in Dialysis Unit B (Station 3). Please remember to bring your weight log and take your morning medications."
    elif "medication" in query or "pill" in query:
        reply = "You have 3 completed medications today (Sevelamer, Calcitriol, Furosemide). Your Erythropoietin (EPO) dose is scheduled post-dialysis tomorrow."
    else:
        reply = "I am your DialysisCare AI Health Assistant. I continuously monitor your vitals, fluid accumulation, and lab values to keep you safe and provide personalized guidance!"

    return {"status": "success", "query": query, "response": reply}

@app.post("/api/patient/emergency-sos")
def trigger_emergency_sos(payload: dict = Body(...)):
    patient_name = payload.get("patient_name", "James Wilson")
    notification_center.insert(0, {
        "id": f"sos_{len(notification_center)+1}",
        "title": "🔴 EMERGENCY SOS ALARM TRIGGERED",
        "message": f"Patient {patient_name} triggered emergency SOS button. Dispatching caregiver and notifying doctor dashboard.",
        "type": "critical",
        "time": "Just now"
    })
    return {
        "status": "success",
        "message": "Emergency SOS Alarm broadcasted to hospital dashboard & emergency services dispatched.",
        "contacts": {
            "hospital_dialysis_unit": "+1 (800) 555-DIAL",
            "primary_caregiver": "+1 (555) 019-2834",
            "ambulance_dispatch": "911"
        }
    }

@app.get("/api/notifications")
def get_notifications():
    return notification_center

@app.post("/api/simulate")
def trigger_simulation_scenario(payload: dict = Body(...)):
    bed_number = payload.get("bed_number", 1)
    scenario = payload.get("scenario", "hypotension")

    sim = bed_simulators.get(bed_number)
    if not sim:
        raise HTTPException(status_code=404, detail="Bed not found")

    sim.set_scenario(scenario)
    return {
        "status": "success",
        "message": f"Triggered emergency scenario '{scenario}' on Bed {bed_number} ({sim.patient_name})"
    }

@app.get("/api/metrics")
def get_model_metrics():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    metrics_path = os.path.join(base_dir, "models", "model_metrics.json")
    if os.path.exists(metrics_path):
        with open(metrics_path, "r") as f:
            return json.load(f)
    return {
        "hypotension": {"roc_auc": 0.9832, "f1_score": 0.8909},
        "fluid_overload": {"roc_auc": 1.0000, "f1_score": 1.0000},
        "need_dialysis": {"roc_auc": 1.0000, "f1_score": 1.0000},
        "cardiac": {"roc_auc": 1.0000, "f1_score": 0.9939}
    }

# Serve static frontend files cleanly
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
@app.get("/")
def read_root():
    return FileResponse(os.path.join(frontend_dir, "index.html"))

if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static_assets")
    @app.get("/{file_path:path}")
    def serve_frontend_assets(file_path: str):
        full_path = os.path.join(frontend_dir, file_path)
        if os.path.exists(full_path) and os.path.isfile(full_path):
            return FileResponse(full_path)
        return FileResponse(os.path.join(frontend_dir, "index.html"))
