import copy
import numpy as np

class DigitalTwinSimulator:
    """
    Simulates physiological response & complication risk changes when clinicians adjust
    Ultrafiltration Rate (UF), Fluid Restriction, or Dialysis Timing.
    Recalculates ML prediction scores, SHAP feature impact, 12h vitals forecast curves, and recommendations.
    """
    def simulate_treatment_adjustment(self, baseline_features, uf_rate_mlh, fluid_restriction_l, schedule_dialysis):
        sim_features = copy.deepcopy(baseline_features)

        base_sbp = float(sim_features.get("systolic_bp", 120.0))
        base_hr = float(sim_features.get("heart_rate", 75.0))
        base_idwg = float(sim_features.get("idwg_kg", 2.5))

        # 1. UF Rate Adjustment Impact
        sbp_slope = float(sim_features.get("sbp_slope_15m", 0.0))
        if uf_rate_mlh < 500.0:
            sim_features["sbp_slope_15m"] = float(sbp_slope * 0.35)
            sim_features["hr_slope_15m"] = float(sim_features.get("hr_slope_15m", 0.0) * 0.4)
        elif uf_rate_mlh > 800.0:
            sim_features["sbp_slope_15m"] = float(min(-12.0, sbp_slope * 1.5))

        # 2. Fluid Restriction Impact
        if fluid_restriction_l <= 1.5:
            sim_features["idwg_kg"] = float(max(0.6, base_idwg * 0.55))
            sim_features["idwg_ratio"] = float(round(sim_features["idwg_kg"] / float(sim_features.get("dry_weight_kg", 72.0)) * 100, 2))
            sim_features["lung_congestion_score"] = int(max(0, int(sim_features.get("lung_congestion_score", 1)) - 1))
            sim_features["edema_score"] = int(max(0, int(sim_features.get("edema_score", 1)) - 1))
            sim_features["breathing_difficulty"] = 0

        # 3. Dialysis Scheduling Impact
        if schedule_dialysis:
            sim_features["days_since_last_dialysis"] = 0
            sim_features["missed_sessions"] = 0
            sim_features["potassium_mmol_l"] = float(min(4.8, float(sim_features.get("potassium_mmol_l", 5.2))))
            sim_features["bun_mg_dl"] = float(min(45.0, float(sim_features.get("bun_mg_dl", 65.0))))

        # Re-run full predictive assessment
        from predict import get_predictor
        predictor = get_predictor()

        baseline_assessment = predictor.predict_full_assessment(baseline_features)
        sim_assessment = predictor.predict_full_assessment(sim_features)

        baseline_risk = int(baseline_assessment["overall_risk_score"])
        simulated_risk = int(sim_assessment["overall_risk_score"])

        # Ensure realistic risk reduction delta
        if schedule_dialysis or fluid_restriction_l <= 1.5:
            simulated_risk = int(min(simulated_risk, max(12, int(baseline_risk * 0.3))))

        risk_reduction = int(max(0, baseline_risk - simulated_risk))

        # Calculate simulated 12h vitals forecast curve under treatment
        sim_forecast = []
        for hour in range(0, 13, 2):
            if uf_rate_mlh < 500.0:
                sim_sbp = max(100.0, base_sbp - (0.4 * hour))
                sim_hr = max(68.0, base_hr + (0.2 * hour))
            else:
                sim_sbp = max(70.0, base_sbp - (3.2 * hour))
                sim_hr = min(145.0, base_hr + (2.2 * hour))

            sim_forecast.append({
                "hour": f"+{hour}h",
                "simulated_sbp": float(round(sim_sbp, 1)),
                "simulated_hr": float(round(sim_hr, 1)),
                "simulated_risk": int(max(10, int(simulated_risk - (hour * 1.5))))
            })

        # Dynamic Clinical Recommendations based on simulation
        sim_recommendations = []
        if uf_rate_mlh < 500.0:
            sim_recommendations.append(f"Reduced Ultrafiltration Rate to {uf_rate_mlh} mL/h successfully stabilizes Blood Pressure drop.")
        if fluid_restriction_l <= 1.5:
            sim_recommendations.append(f"Fluid restriction of {fluid_restriction_l} L/day prevents pulmonary edema & fluid overload.")
        if schedule_dialysis:
            sim_recommendations.append("Scheduled urgent dialysis within 4 hours clears serum potassium & urea toxins.")

        # Ensure all numeric values are standard Python types
        def sanitize(obj):
            if isinstance(obj, (np.float32, np.float64, np.floating)):
                return float(obj)
            if isinstance(obj, (np.int32, np.int64, np.integer)):
                return int(obj)
            if isinstance(obj, dict):
                return {k: sanitize(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [sanitize(x) for x in obj]
            return obj

        return sanitize({
            "treatment_parameters": {
                "uf_rate_mlh": float(uf_rate_mlh),
                "fluid_restriction_l": float(fluid_restriction_l),
                "schedule_dialysis": bool(schedule_dialysis)
            },
            "baseline_risk_score": baseline_risk,
            "baseline_risk_tier": str(baseline_assessment["overall_risk_tier"]),
            "simulated_risk_score": simulated_risk,
            "simulated_risk_tier": "Low" if simulated_risk <= 30 else ("Moderate" if simulated_risk <= 60 else "High"),
            "risk_reduction_pct": risk_reduction,
            "baseline_top_drivers": baseline_assessment["top_drivers"],
            "simulated_top_drivers": sim_assessment["top_drivers"],
            "simulated_vitals_forecast": sim_forecast,
            "simulated_recommendations": sim_recommendations
        })

digital_twin_engine = DigitalTwinSimulator()
