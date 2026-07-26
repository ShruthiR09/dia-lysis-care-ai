from collections import defaultdict, deque
import numpy as np

class RealtimeFeatureEngineer:
    """
    Maintains a sliding buffer of sensor readings for each active patient.
    Computes real-time rolling vitals metrics, rate of change (slopes), and delta trends.
    """
    def __init__(self, max_buffer_size=15):
        self.buffers = defaultdict(lambda: deque(maxlen=max_buffer_size))

    def add_reading_and_compute(self, patient_id, patient_info, telemetry):
        """
        telemetry: dict containing raw patient vitals:
          - heart_rate, systolic_bp, diastolic_bp, spo2, temperature, minute
        """
        buffer = self.buffers[patient_id]
        buffer.append(telemetry)

        hr = telemetry["heart_rate"]
        sbp = telemetry["systolic_bp"]
        dbp = telemetry["diastolic_bp"]
        spo2 = telemetry["spo2"]
        temp = telemetry["temperature"]
        minute = telemetry.get("minute", 30)

        hrs = [r["heart_rate"] for r in buffer]
        sbps = [r["systolic_bp"] for r in buffer]
        dbps = [r["diastolic_bp"] for r in buffer]
        spo2s = [r["spo2"] for r in buffer]
        temps = [r["temperature"] for r in buffer]

        hr_mean_15m = float(np.mean(hrs))
        sbp_mean_15m = float(np.mean(sbps))
        spo2_mean_15m = float(np.mean(spo2s))

        lookback = min(len(buffer), 3)
        old_idx = -lookback

        hr_slope_15m = float(hr - hrs[old_idx])
        sbp_slope_15m = float(sbp - sbps[old_idx])
        dbp_slope_15m = float(dbp - dbps[old_idx])
        spo2_slope_15m = float(spo2 - spo2s[old_idx])
        temp_slope_15m = float(temp - temps[old_idx])

        pulse_pressure = float(sbp - dbp)

        feature_dict = {
            "age": float(patient_info.get("age", 60)),
            "weight_kg": float(patient_info.get("weight_kg", 70.0)),
            "kidney_stage": float(patient_info.get("kidney_stage", 5)),
            "has_diabetes": float(patient_info.get("has_diabetes", 1)),
            "minute": float(minute),
            "heart_rate": float(hr),
            "systolic_bp": float(sbp),
            "diastolic_bp": float(dbp),
            "spo2": float(spo2),
            "temperature": float(temp),
            "hr_mean_15m": hr_mean_15m,
            "hr_slope_15m": hr_slope_15m,
            "sbp_mean_15m": sbp_mean_15m,
            "sbp_slope_15m": sbp_slope_15m,
            "dbp_slope_15m": dbp_slope_15m,
            "spo2_mean_15m": spo2_mean_15m,
            "spo2_slope_15m": spo2_slope_15m,
            "temp_slope_15m": temp_slope_15m,
            "pulse_pressure": pulse_pressure
        }

        return feature_dict

feature_engineer = RealtimeFeatureEngineer()
