import math
import random
from datetime import datetime

class BedTelemetrySimulator:
    """
    Simulates realistic clinical dialysis patient telemetry with natural physiological
    variability (HRV, respiratory sinus arrhythmia, pulse pressure dynamics)
    and progressive complication deterioration trajectories.
    """
    def __init__(self, bed_id, patient_info):
        self.bed_id = bed_id
        self.patient_id = patient_info["id"]
        self.patient_name = patient_info["name"]
        self.patient_info = patient_info

        self.tick = 0
        self.minute = 30
        self.scenario = "normal"  # normal, hypotension, cardiac, hypoxemia, fever
        self.scenario_step = 0

        # Baseline patient vitals
        self.base_hr = 74.0 + (bed_id * 2)
        self.base_sbp = 124.0 - (bed_id * 3)
        self.base_dbp = 78.0 - (bed_id * 1.5)
        self.base_spo2 = 98.2 - (bed_id * 0.3)
        self.base_temp = 36.6

    def set_scenario(self, scenario_name):
        self.scenario = scenario_name
        self.scenario_step = 0

    def generate_next_reading(self):
        self.tick += 1
        self.minute += 1
        self.scenario_step += 1

        # Realistic physiological micro-oscillations (respiratory modulation & HRV)
        resp_wave = math.sin(self.tick * 0.4) * 1.8
        hrv_wave = math.cos(self.tick * 0.25) * 1.4
        bp_wave = math.sin(self.tick * 0.15) * 2.2

        hr_noise = random.uniform(-0.8, 0.8)
        sbp_noise = random.uniform(-1.2, 1.2)
        dbp_noise = random.uniform(-0.8, 0.8)
        spo2_noise = random.uniform(-0.15, 0.15)
        temp_noise = random.uniform(-0.02, 0.02)

        hr_mod = 0.0
        sbp_mod = 0.0
        dbp_mod = 0.0
        spo2_mod = 0.0
        temp_mod = 0.0

        # Emergency deteriorating trajectories
        if self.scenario == "hypotension":
            # Progressive intradialytic hypotension: SBP drops up to 45 mmHg, HR compensates
            factor = min(1.0, self.scenario_step / 8.0)
            sbp_mod = -42.0 * factor
            dbp_mod = -26.0 * factor
            hr_mod = 32.0 * (factor ** 0.8)

        elif self.scenario == "cardiac":
            # Acute cardiac tachycardia & pulse pressure narrowing
            factor = min(1.0, self.scenario_step / 6.0)
            hr_mod = 52.0 * factor
            sbp_mod = -18.0 * factor
            dbp_mod = 8.0 * factor

        elif self.scenario == "hypoxemia":
            # Rapid oxygen desaturation
            factor = min(1.0, self.scenario_step / 7.0)
            spo2_mod = -10.5 * factor
            hr_mod = 18.0 * factor

        elif self.scenario == "fever":
            # Pyrogenic febrile response
            factor = min(1.0, self.scenario_step / 8.0)
            temp_mod = 2.1 * factor
            hr_mod = 22.0 * factor

        hr = round(max(42, min(180, self.base_hr + hr_mod + resp_wave + hrv_wave + hr_noise)), 1)
        sbp = round(max(50, min(195, self.base_sbp + sbp_mod + bp_wave + sbp_noise)), 1)
        dbp = round(max(30, min(125, self.base_dbp + dbp_mod + (bp_wave * 0.6) + dbp_noise)), 1)
        spo2 = round(max(70.0, min(100.0, self.base_spo2 + spo2_mod + (resp_wave * 0.05) + spo2_noise)), 1)
        temp = round(max(35.2, min(41.2, self.base_temp + temp_mod + temp_noise)), 2)

        return {
            "bed_number": self.bed_id,
            "patient_id": self.patient_id,
            "patient_name": self.patient_name,
            "session_id": f"SESS_BED_{self.bed_id}",
            "timestamp": datetime.now().isoformat(),
            "minute": self.minute,
            "heart_rate": hr,
            "systolic_bp": sbp,
            "diastolic_bp": dbp,
            "spo2": spo2,
            "temperature": temp,
            "venous_pressure": round(random.uniform(115.0, 140.0), 1),
            "scenario": self.scenario
        }
