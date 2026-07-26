import os
import numpy as np
import pandas as pd

def generate_dialysis_dataset(num_sessions=1000, records_per_session=48, output_path=None):
    """
    Generates an expanded clinical dataset of 1,000 patient dialysis sessions (~48,000 telemetry records).
    Includes:
    - Fluid Accumulation & IDWG (Interdialytic Weight Gain)
    - Dialysis History & Gaps
    - Laboratory Biomarkers (BUN, Creatinine, K+, Na+, Hemoglobin)
    - Clinical Symptoms (Dyspnea, Edema)
    - Continuous Telemetry Vitals & Slopes
    - Multi-target Complication Labels (Hypotension, Fluid Overload, Need for Dialysis, Cardiac Event)
    """
    np.random.seed(42)
    rows = []

    for session_idx in range(1, num_sessions + 1):
        patient_id = f"P{(session_idx % 100) + 101}"  # 100 unique patient baseline profiles
        session_id = f"SESS_{session_idx:04d}"

        # Baseline patient demographics
        age = int(np.random.normal(63, 9))
        age = max(30, min(88, age))
        dry_weight_kg = round(float(np.random.normal(70.0, 10.0)), 1)
        kidney_stage = np.random.choice([4, 5], p=[0.2, 0.8])
        has_diabetes = int(np.random.choice([0, 1], p=[0.45, 0.55]))

        # Fluid Status & Interdialytic Weight Gain (IDWG)
        days_since_last_dialysis = int(np.random.choice([2, 3, 4, 5], p=[0.55, 0.30, 0.10, 0.05]))
        missed_sessions = 1 if days_since_last_dialysis > 3 else 0

        # Normal IDWG is 1.5 - 2.5 kg. Severe fluid overload is > 3.5 kg.
        base_idwg = round(float(days_since_last_dialysis * np.random.normal(1.1, 0.3)), 1)
        base_idwg = max(0.5, min(6.0, base_idwg))
        weight_kg = round(dry_weight_kg + base_idwg, 1)

        daily_fluid_intake_l = round(float(np.random.normal(2.2, 0.5)), 1)
        daily_urine_output_ml = int(np.random.choice([50, 150, 300, 600], p=[0.4, 0.3, 0.2, 0.1]))

        # Clinical Edema & Congestion Score
        if base_idwg > 3.5:
            edema_score = np.random.choice([2, 3], p=[0.4, 0.6])
            lung_congestion_score = np.random.choice([2, 3], p=[0.5, 0.5])
            breathing_difficulty = 1
        elif base_idwg > 2.5:
            edema_score = np.random.choice([1, 2], p=[0.6, 0.4])
            lung_congestion_score = np.random.choice([0, 1, 2], p=[0.4, 0.4, 0.2])
            breathing_difficulty = int(np.random.choice([0, 1], p=[0.7, 0.3]))
        else:
            edema_score = 0
            lung_congestion_score = 0
            breathing_difficulty = 0

        leg_swelling = 1 if edema_score >= 2 else 0

        # Laboratory Biomarkers
        creatinine_mg_dl = round(float(np.random.normal(9.5, 2.0)), 1)
        bun_mg_dl = round(float(np.random.normal(65.0, 15.0)), 1)
        potassium_mmol_l = round(float(np.random.normal(5.2, 0.6)), 1)
        sodium_mmol_l = round(float(np.random.normal(137.0, 3.0)), 1)
        hemoglobin_g_dl = round(float(np.random.normal(10.2, 1.2)), 1)

        # Complication Event Scenario
        has_hypotension_event = np.random.choice([0, 1], p=[0.70, 0.30])
        hypotension_onset = np.random.randint(60, 210) if has_hypotension_event else 999

        # Baseline Vitals
        base_hr = np.random.normal(74, 6)
        base_sbp = np.random.normal(126, 9) + (base_idwg * 3.0)  # Fluid overload increases BP
        base_dbp = np.random.normal(80, 5)
        base_spo2 = np.random.normal(98.0, 0.6) - (lung_congestion_score * 1.5)
        base_temp = np.random.normal(36.6, 0.15)

        for record_idx in range(records_per_session):
            minute = record_idx * 5

            # Telemetry Noise
            hr_noise = np.random.normal(0, 1.2)
            sbp_noise = np.random.normal(0, 1.5)
            dbp_noise = np.random.normal(0, 1.0)
            spo2_noise = np.random.normal(0, 0.2)
            temp_noise = np.random.normal(0, 0.03)

            # Hypotension progression curve
            if has_hypotension_event and minute >= (hypotension_onset - 30):
                mins_before = hypotension_onset - minute
                decay = max(0, (30 - mins_before) / 30.0)

                hr_delta = 30.0 * decay
                sbp_delta = -42.0 * decay
                dbp_delta = -24.0 * decay
                spo2_delta = -4.0 * decay
            else:
                hr_delta = 0.0
                sbp_delta = 0.0
                dbp_delta = 0.0
                spo2_delta = 0.0

            hr = max(42, min(175, round(base_hr + hr_delta + hr_noise, 1)))
            sbp = max(55, min(195, round(base_sbp + sbp_delta + sbp_noise, 1)))
            dbp = max(30, min(125, round(base_dbp + dbp_delta + dbp_noise, 1)))
            spo2 = max(70.0, min(100.0, round(base_spo2 + spo2_delta + spo2_noise, 1)))
            temp = max(35.5, min(41.0, round(base_temp + temp_noise, 2)))

            # Multi-Target Complication Flags
            target_hypotension = 1 if (has_hypotension_event and 0 <= (hypotension_onset - minute) <= 30) else 0
            target_fluid_overload = 1 if (base_idwg >= 3.0 or lung_congestion_score >= 2) else 0
            target_need_dialysis = 1 if (base_idwg >= 3.5 or missed_sessions == 1 or potassium_mmol_l >= 6.0) else 0
            target_cardiac = 1 if (hr > 110 or (sbp < 85 and hr > 100)) else 0

            rows.append({
                "patient_id": patient_id,
                "session_id": session_id,
                "age": age,
                "weight_kg": weight_kg,
                "dry_weight_kg": dry_weight_kg,
                "idwg_kg": base_idwg,
                "days_since_last_dialysis": days_since_last_dialysis,
                "missed_sessions": missed_sessions,
                "kidney_stage": kidney_stage,
                "has_diabetes": has_diabetes,
                "edema_score": edema_score,
                "lung_congestion_score": lung_congestion_score,
                "breathing_difficulty": breathing_difficulty,
                "leg_swelling": leg_swelling,
                "creatinine_mg_dl": creatinine_mg_dl,
                "bun_mg_dl": bun_mg_dl,
                "potassium_mmol_l": potassium_mmol_l,
                "sodium_mmol_l": sodium_mmol_l,
                "hemoglobin_g_dl": hemoglobin_g_dl,
                "minute": minute,
                "heart_rate": hr,
                "systolic_bp": sbp,
                "diastolic_bp": dbp,
                "spo2": spo2,
                "temperature": temp,
                "risk_hypotension": target_hypotension,
                "risk_fluid_overload": target_fluid_overload,
                "risk_need_dialysis": target_need_dialysis,
                "risk_cardiac": target_cardiac
            })

    df = pd.DataFrame(rows)

    # Feature Engineering (Slopes, Rolling Means)
    df = df.sort_values(by=["session_id", "minute"]).reset_index(drop=True)
    grouped = df.groupby("session_id")

    df["hr_mean_15m"] = grouped["heart_rate"].transform(lambda x: x.rolling(3, min_periods=1).mean())
    df["hr_slope_15m"] = grouped["heart_rate"].transform(lambda x: x.diff(3).fillna(0))
    
    df["sbp_mean_15m"] = grouped["systolic_bp"].transform(lambda x: x.rolling(3, min_periods=1).mean())
    df["sbp_slope_15m"] = grouped["systolic_bp"].transform(lambda x: x.diff(3).fillna(0))

    df["dbp_slope_15m"] = grouped["diastolic_bp"].transform(lambda x: x.diff(3).fillna(0))
    df["spo2_mean_15m"] = grouped["spo2"].transform(lambda x: x.rolling(3, min_periods=1).mean())
    df["spo2_slope_15m"] = grouped["spo2"].transform(lambda x: x.diff(3).fillna(0))

    df["temp_slope_15m"] = grouped["temperature"].transform(lambda x: x.diff(3).fillna(0))
    df["pulse_pressure"] = df["systolic_bp"] - df["diastolic_bp"]
    df["idwg_ratio"] = round(df["idwg_kg"] / df["dry_weight_kg"] * 100, 2)

    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        df.to_csv(output_path, index=False)
        print(f"Generated {len(df)} clinical telemetry records across {num_sessions} sessions -> Saved to {output_path}")

    return df

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "..", "..", "models", "dialysis_telemetry_dataset.csv")
    generate_dialysis_dataset(num_sessions=1000, output_path=out)
