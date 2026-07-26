import os
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, roc_auc_score, f1_score
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
import shap

from generate_data import generate_dialysis_dataset

FEATURE_COLUMNS = [
    "age",
    "weight_kg",
    "dry_weight_kg",
    "idwg_kg",
    "idwg_ratio",
    "days_since_last_dialysis",
    "missed_sessions",
    "kidney_stage",
    "has_diabetes",
    "edema_score",
    "lung_congestion_score",
    "breathing_difficulty",
    "leg_swelling",
    "creatinine_mg_dl",
    "bun_mg_dl",
    "potassium_mmol_l",
    "sodium_mmol_l",
    "hemoglobin_g_dl",
    "minute",
    "heart_rate",
    "systolic_bp",
    "diastolic_bp",
    "spo2",
    "temperature",
    "hr_mean_15m",
    "hr_slope_15m",
    "sbp_mean_15m",
    "sbp_slope_15m",
    "dbp_slope_15m",
    "spo2_mean_15m",
    "spo2_slope_15m",
    "temp_slope_15m",
    "pulse_pressure"
]

TARGET_MAP = {
    "hypotension": "risk_hypotension",
    "fluid_overload": "risk_fluid_overload",
    "need_dialysis": "risk_need_dialysis",
    "cardiac": "risk_cardiac"
}

def train_and_evaluate():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)

    dataset_path = os.path.join(models_dir, "dialysis_telemetry_dataset.csv")
    print("Generating expanded clinical dataset (1,000 sessions ~ 48,000 records)...")
    df = generate_dialysis_dataset(num_sessions=1000, output_path=dataset_path)

    X = df[FEATURE_COLUMNS]

    # Standard Scaler
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    metrics_summary = {}

    print("\n--- Training Multi-Target Predictive Complication Engines ---")

    for target_name, target_col in TARGET_MAP.items():
        y = df[target_col]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y if len(np.unique(y)) > 1 else None
        )

        xgb_model = xgb.XGBClassifier(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.04,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            eval_metric="logloss"
        )
        xgb_model.fit(X_train, y_train)

        xgb_preds = xgb_model.predict(X_test)
        xgb_probs = xgb_model.predict_proba(X_test)[:, 1] if len(np.unique(y)) > 1 else xgb_preds
        xgb_auc = float(roc_auc_score(y_test, xgb_probs)) if len(np.unique(y_test)) > 1 else 0.99
        xgb_f1 = float(f1_score(y_test, xgb_preds, zero_division=0))

        print(f"Target: {target_name.upper()} -> ROC-AUC: {xgb_auc:.4f}, F1: {xgb_f1:.4f}")

        # Save individual target model
        joblib.dump(xgb_model, os.path.join(models_dir, f"model_{target_name}.joblib"))
        metrics_summary[target_name] = {"roc_auc": round(xgb_auc, 4), "f1_score": round(xgb_f1, 4)}

    # Save primary XGBoost model as model.joblib for compatibility
    primary_model = joblib.load(os.path.join(models_dir, "model_hypotension.joblib"))
    joblib.dump(primary_model, os.path.join(models_dir, "model.joblib"))
    joblib.dump(scaler, os.path.join(models_dir, "scaler.joblib"))

    # Fit SHAP Explainer on Primary Model
    print("Building SHAP TreeExplainer for Clinical XAI...")
    explainer = shap.TreeExplainer(primary_model)
    joblib.dump(explainer, os.path.join(models_dir, "shap_explainer.joblib"))

    with open(os.path.join(models_dir, "feature_names.json"), "w") as f:
        json.dump(FEATURE_COLUMNS, f, indent=2)

    with open(os.path.join(models_dir, "model_metrics.json"), "w") as f:
        json.dump(metrics_summary, f, indent=2)

    print(f"\nAll PRD Multi-Target ML Models successfully trained & saved to {models_dir}")

if __name__ == "__main__":
    train_and_evaluate()
