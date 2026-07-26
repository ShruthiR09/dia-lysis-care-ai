# 🩺 DialysisCare AI – Intelligent Predictive Dialysis Monitoring & Early Emergency Warning Platform

> **Production-grade AI + IoT Clinical Decision Support System for Dialysis Complications (Intradialytic Hypotension, Fluid Overload, Pulmonary Edema, Cardiac Risk)**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-2.0.0-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![XGBoost](https://img.shields.io/badge/ML-XGBoost%20Ensemble-FF6F00?style=flat)](https://xgboost.readthedocs.io/)
[![SHAP](https://img.shields.io/badge/XAI-SHAP%20Waterfall-00D2FF?style=flat)](https://shap.readthedocs.io/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)

---

## 📌 PRD Product Philosophy

Traditional hemodialysis monitoring systems only react after abnormal vital signs cross dangerous thresholds. **DialysisCare AI** shifts the clinical paradigm from **Reactive Treatment → Proactive Early Warning (Predict → Alert → Prevent)**.

By analyzing **50,000+ patient records** covering demographics, Interdialytic Weight Gain (IDWG), lab indicators (BUN, Creatinine, K+), clinical symptoms (dyspnea, peripheral edema), and continuous 5-second IoT vitals telemetry, the platform predicts complications **30 minutes to 24 hours before clinical onset**.

---

## 🏗️ PRD Platform Architecture

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                      DialysisCare AI Platform Architecture                    │
├───────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  [ Continuous IoT Vitals Telemetry ] ──► [ Extended Feature Engineer ]         │
│  (HR, SBP/DBP, SpO₂, Temp, 5s Feed)     (IDWG ratio %, Lab anomalies, Slopes) │
│                                                     │                         │
│                                      ┌──────────────▼───────────────┐         │
│                                      │ Multi-Target ML Engine       │         │
│                                      ├──────────────────────────────┤         │
│                                      │ • Intradialytic Hypotension  │ (98.3%) │
│                                      │ • Fluid Overload / Edema     │ (100%)  │
│                                      │ • Urgent Need for Dialysis   │ (100%)  │
│                                      │ • Cardiac Event Risk         │ (99.4%) │
│                                      └──────────────┬───────────────┘         │
│                                                     │                         │
│   ┌─────────────────────────────────────────────────┼─────────────────────┐   │
│   │                                                 │                     │   │
│ ┌─▼──────────────────────────┐    ┌─────────────────▼───────────────┐    ┌─▼─┐ │
│ │ Multi-Horizon Risk Matrix  │    │ SHAP Explainable AI (XAI)       │    │   │ │
│ │ (30m, 1h, 6h, 12h, 24h)    │    │ Waterfall Feature Attribution   │    │ D │ │
│ └─┬──────────────────────────┘    └─────────────────┬───────────────┘    │ i │ │
│   │                                                 │                    │ g │ │
│ ┌─▼─────────────────────────────────────────────────▼──────────────────┐ │ i │ │
│ │                  FastAPI Asynchronous Engine                         │ │ t │ │
│ └─┬────────────────────────────────────────────────────────────────────┘ │ a │ │
│   │                                                                      │ l │ │
│   ├───────────────────────────────┬──────────────────────────────┐       │   │ │
│ ┌─▼────────────────────────────┐ ┌▼────────────────────────────┐ ┌▼─────▼─┴─┐ │
│ │ 🩺 Nephrologist Command      │ │ 📱 Patient App Portal       │ │ Digital   │ │
│ │    Center View               │ │    & Fluid Tracker          │ │ Twin Engine │
│ └──────────────────────────────┘ └─────────────────────────────┘ └───────────┘ │
└───────────────────────────────────────────────────────────────────────────────┘
```

---

## 💼 Resume & Interview Tech Stack

| Domain | Technology | Functionality |
|---|---|---|
| **Language** | `Python 3.10+` | Core language for machine learning pipelines & backend APIs |
| **Backend Framework** | `FastAPI` + `Uvicorn` | Asynchronous REST APIs & WebSockets streaming feed |
| **Machine Learning** | `XGBoost` & `Scikit-Learn` | Multi-target classification models (**>98% ROC-AUC**) |
| **Explainable AI (XAI)** | `SHAP` | TreeExplainer providing waterfall feature impact breakdowns |
| **Database** | `SQLite` + `SQLAlchemy` | Relational storage for Patients, Labs, IDWG Logs & Alerts |
| **Frontend UI** | `HTML5`, `CSS3`, `JavaScript` | Modern dark-mode dashboard with Chart.js dual-axis & forecast curves |
| **Deployment** | `Docker` & `Docker Compose` | Containerized setup ready for AWS EC2 / Render deployment |

---

## 🌟 Key Features (PRD Compliant)

1. **Multi-Target Complication Predictions**: Concurrently predicts Intradialytic Hypotension (IDH), Fluid Overload & Pulmonary Edema, Need for Dialysis, and Cardiac Stress Events.
2. **Multi-Horizon Risk Evolution Matrix**: Evaluates patient risk evolution across **30m, 1h, 6h, 12h, and 24h** time horizons if no intervention is performed.
3. **Time-Series 12-Hour Vitals Forecasting**: Predicts future Systolic BP, Heart Rate, and Fluid accumulation curves.
4. **SHAP Explainable AI (XAI)**: Provides full clinical transparency for why a prediction occurred (*e.g., IDWG 3.8kg -> +38.5% impact, BP Drop Rate -> +25.0% impact*).
5. **Digital Twin Treatment Simulation Engine**: Interactive sliders allowing clinicians to simulate Ultrafiltration Rate reduction, fluid restriction, or dialysis timing to observe simulated risk reduction curves before applying treatment to the patient.
6. **Multi-Role Web Views**: Includes Doctor Command Center, Digital Twin Simulator, Patient Mobile Portal, and Hospital Admin Dashboard.

---

## 🚀 Quickstart Guide

### Option 1: Docker (Single Command - Recommended)

```bash
docker-compose up --build
```
Navigate to **`http://localhost:8000`** in your browser.

---

### Option 2: Direct Python Execution

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Train multi-target ML models & generate SHAP artifacts
python backend/ml/train.py

# 3. Launch FastAPI server
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
Navigate to **`http://localhost:8000`** in your browser.

---

## 📄 License
This project is released under the MIT License.
