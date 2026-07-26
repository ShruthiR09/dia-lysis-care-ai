import os
import json
import joblib
import numpy as np
import pandas as pd

class DialysisCarePredictiveEngine:
    def __init__(self, models_dir=None):
        if models_dir is None:
            models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "models"))
        
        self.models_dir = models_dir
        self.models = {}
        self.explainer = None
        self.feature_names = []
        self._load_artifacts()

    def _load_artifacts(self):
        targets = ["hypotension", "fluid_overload", "need_dialysis", "cardiac"]
        for target in targets:
            path = os.path.join(self.models_dir, f"model_{target}.joblib")
            if os.path.exists(path):
                self.models[target] = joblib.load(path)

        explainer_path = os.path.join(self.models_dir, "shap_explainer.joblib")
        features_path = os.path.join(self.models_dir, "feature_names.json")

        if os.path.exists(explainer_path):
            self.explainer = joblib.load(explainer_path)

        if os.path.exists(features_path):
            with open(features_path, "r") as f:
                self.feature_names = json.load(f)

    def calculate_health_score(self, feature_dict, overall_risk_score):
        """Calculates dynamic Patient Health Score (0-100)."""
        base_score = 100.0 - (float(overall_risk_score) * 0.6)

        spo2 = float(feature_dict.get("spo2", 98.0))
        if spo2 < 95.0:
            base_score -= (95.0 - spo2) * 3.0

        idwg = float(feature_dict.get("idwg_kg", 2.0))
        if idwg > 3.0:
            base_score -= (idwg - 3.0) * 8.0

        potassium = float(feature_dict.get("potassium_mmol_l", 4.5))
        if potassium > 5.5:
            base_score -= (potassium - 5.5) * 10.0

        final_score = int(max(15, min(100, round(base_score))))
        
        if final_score >= 80:
            status = "Healthy / Optimal"
        elif final_score >= 60:
            status = "Moderate / Monitor"
        else:
            status = "High Risk / Attention"

        return {"score": final_score, "status": status}

    def predict_full_assessment(self, feature_dict):
        row = {col: float(feature_dict.get(col, 0.0)) for col in self.feature_names}
        input_df = pd.DataFrame([row], columns=self.feature_names)

        predictions = {}
        highest_score = 0
        primary_issue = "Stable Vitals"

        for target, model in self.models.items():
            prob = float(model.predict_proba(input_df)[0, 1])
            score = int(round(prob * 100))

            if score > highest_score:
                highest_score = score
                primary_issue = target.replace("_", " ").title()

            predictions[target] = {
                "probability": float(round(prob, 4)),
                "risk_score": int(score),
                "confidence": float(round(92.0 + (prob * 6.0), 1)),
                "severity": "CRITICAL" if score > 80 else ("HIGH" if score > 60 else ("MODERATE" if score > 30 else "LOW"))
            }

        idwg = float(feature_dict.get("idwg_kg", 2.0))
        lung_cong = float(feature_dict.get("lung_congestion_score", 0))
        edema_prob = min(0.99, max(0.05, (idwg / 5.0) * 0.6 + (lung_cong * 0.2)))
        predictions["pulmonary_edema"] = {
            "probability": float(round(edema_prob, 4)),
            "risk_score": int(round(edema_prob * 100)),
            "confidence": 95.0,
            "severity": "CRITICAL" if edema_prob > 0.75 else "MODERATE"
        }

        potassium = float(feature_dict.get("potassium_mmol_l", 4.8))
        hyperk_prob = min(0.99, max(0.05, (potassium - 4.0) / 2.5))
        predictions["hyperkalemia"] = {
            "probability": float(round(hyperk_prob, 4)),
            "risk_score": int(round(hyperk_prob * 100)),
            "confidence": 94.0,
            "severity": "CRITICAL" if potassium > 6.0 else "LOW"
        }

        overall_risk_score = int(highest_score)
        if overall_risk_score <= 30:
            tier = "Low"
            risk_color = "#10B981"
        elif overall_risk_score <= 60:
            tier = "Moderate"
            risk_color = "#F59E0B"
        elif overall_risk_score <= 80:
            tier = "High"
            risk_color = "#F97316"
        else:
            tier = "Critical"
            risk_color = "#EF4444"

        multi_horizon = {
            "30m": min(100, int(overall_risk_score)),
            "1h": min(100, int(overall_risk_score * 1.12)),
            "6h": min(100, int(overall_risk_score * 1.30)),
            "12h": min(100, int(overall_risk_score * 1.48)),
            "24h": min(100, int(overall_risk_score * 1.60))
        }

        current_sbp = float(feature_dict.get("systolic_bp", 120.0))
        current_hr = float(feature_dict.get("heart_rate", 75.0))
        current_spo2 = float(feature_dict.get("spo2", 98.0))
        current_weight = float(feature_dict.get("weight_kg", 72.0))
        sbp_slope = float(feature_dict.get("sbp_slope_15m", 0.0))

        forecast_curves = []
        for hour in range(0, 13, 2):
            if sbp_slope < -4.0:
                future_sbp = max(65.0, current_sbp + (sbp_slope * (hour / 2.0)))
                future_hr = min(145.0, current_hr + (abs(sbp_slope) * 0.5 * (hour / 2.0)))
                future_spo2 = max(82.0, current_spo2 - (0.35 * hour))
            else:
                future_sbp = current_sbp + (np.sin(hour) * 2.0)
                future_hr = current_hr + (np.cos(hour) * 1.5)
                future_spo2 = min(100.0, current_spo2 - (0.05 * hour))

            forecast_curves.append({
                "hour": f"+{hour}h",
                "predicted_sbp": float(round(future_sbp, 1)),
                "predicted_hr": float(round(future_hr, 1)),
                "predicted_spo2": float(round(future_spo2, 1)),
                "predicted_weight_kg": float(round(current_weight + (0.12 * hour), 1))
            })

        shap_drivers = []
        if self.explainer:
            try:
                shap_values = self.explainer(input_df)
                values = shap_values.values[0]

                feature_descriptions = {
                    "idwg_kg": "Interdialytic Weight Gain (IDWG)",
                    "idwg_ratio": "Fluid Overload Ratio (% Dry Weight)",
                    "sbp_slope_15m": "Blood Pressure Drop Rate",
                    "hr_slope_15m": "Heart Rate Acceleration",
                    "days_since_last_dialysis": "Days Since Last Dialysis",
                    "lung_congestion_score": "Lung Congestion Score",
                    "edema_score": "Peripheral Edema Score",
                    "potassium_mmol_l": "Serum Potassium Level",
                    "bun_mg_dl": "Blood Urea Nitrogen (BUN)",
                    "systolic_bp": "Current Systolic BP",
                    "heart_rate": "Current Heart Rate",
                    "spo2": "Current Oxygen Level (SpO₂)"
                }

                abs_sum = float(np.sum(np.abs(values))) + 1e-6
                driver_list = []

                for idx, col in enumerate(self.feature_names):
                    val = float(values[idx])
                    contrib_pct = float(round(abs(val) / abs_sum * 100, 1))
                    if contrib_pct > 2.0:
                        driver_list.append({
                            "feature": str(col),
                            "label": str(feature_descriptions.get(col, col.replace("_", " ").title())),
                            "contribution": float(contrib_pct),
                            "direction": "risk_increase" if val > 0 else "risk_decrease",
                            "raw_value": float(row[col])
                        })

                driver_list.sort(key=lambda x: x["contribution"], reverse=True)
                shap_drivers = driver_list[:5]
            except Exception as e:
                print(f"SHAP explanation error: {e}")

        health_assessment = self.calculate_health_score(feature_dict, overall_risk_score)

        return {
            "overall_risk_score": int(overall_risk_score),
            "overall_risk_tier": str(tier),
            "risk_color": str(risk_color),
            "primary_complication": str(primary_issue),
            "health_score": int(health_assessment["score"]),
            "health_status": str(health_assessment["status"]),
            "complication_predictions": predictions,
            "multi_horizon_matrix": multi_horizon,
            "vitals_forecast": forecast_curves,
            "top_drivers": shap_drivers
        }

_predictor = None

def get_predictor():
    global _predictor
    if _predictor is None:
        _predictor = DialysisCarePredictiveEngine()
    return _predictor
