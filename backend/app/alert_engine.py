from datetime import datetime

class ClinicalAlertEngine:
    """
    Evaluates ML prediction risk score and live telemetry thresholds.
    Generates actionable clinical recommendations for doctors & nurses.
    """
    def evaluate(self, patient_id, patient_name, bed_number, telemetry, prediction):
        risk_score = prediction["risk_score"]
        tier = prediction["risk_tier"]
        drivers = prediction["top_drivers"]
        
        sbp = telemetry["systolic_bp"]
        hr = telemetry["heart_rate"]
        spo2 = telemetry["spo2"]
        temp = telemetry["temperature"]
        vp = telemetry.get("venous_pressure", 120.0)

        alert_type = None
        message = ""
        actions = []

        # Determine primary clinical issue
        if sbp < 95 or any(d["feature"] == "sbp_slope_15m" and d["direction"] == "risk_increase" for d in drivers):
            alert_type = "Hypotension Risk (IDH)"
            message = f"Rapid Systolic BP decline detected on Bed {bed_number} ({sbp} mmHg). Hypotension likely within {prediction.get('estimated_time_mins', 12)} mins."
            actions = [
                "Reduce Ultrafiltration (UF) rate to 300 mL/h",
                "Prepare 200 mL IV Normal Saline bolus",
                "Place patient in Trendelenburg position (legs elevated)",
                "Re-check BP manually in 3 minutes"
            ]
        elif hr > 105 or any(d["feature"] == "hr_slope_15m" for d in drivers):
            alert_type = "Cardiac Complication Risk"
            message = f"Tachycardia & rising heart rate trend on Bed {bed_number} ({hr} BPM)."
            actions = [
                "Perform 12-lead ECG check",
                "Assess patient for chest discomfort or dyspnea",
                "Verify dialysate sodium concentration",
                "Notify attending nephrologist"
            ]
        elif spo2 < 93:
            alert_type = "Oxygen Desaturation (Hypoxemia)"
            message = f"SpO₂ level dropped on Bed {bed_number} ({spo2}%)."
            actions = [
                "Initiate supplemental O₂ via nasal cannula at 2L/min",
                "Elevate bed head to 45 degrees",
                "Check pulse oximeter sensor alignment"
            ]
        elif vp > 175:
            alert_type = "Venous Line Pressure Blockage"
            message = f"High Venous Line Pressure detected on Dialysis Machine Bed {bed_number} ({vp} mmHg)."
            actions = [
                "Check venous needle insertion site for infiltration",
                "Verify vascular access line is unclamped and unkinked",
                "Pause ultrafiltration pump temporarily if pressure > 200 mmHg"
            ]
        else:
            alert_type = "Multi-Parameter Complication Risk"
            message = f"Elevated multi-vital deterioration risk score ({risk_score}%) on Bed {bed_number}."
            actions = [
                "Increase bedside clinical monitoring frequency to every 5 minutes",
                "Review baseline patient chart & electrolyte panel",
                "Assess patient vitals manually"
            ]

        alert_payload = {
            "patient_id": patient_id,
            "patient_name": patient_name,
            "bed_number": bed_number,
            "timestamp": datetime.now().isoformat(),
            "alert_type": alert_type,
            "risk_score": risk_score,
            "risk_tier": tier,
            "message": message,
            "recommended_actions": actions,
            "top_drivers": drivers
        }

        return alert_payload

alert_engine = ClinicalAlertEngine()
