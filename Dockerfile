FROM python:3.10-slim

WORKDIR /app

# Install system dependencies for C++ compilation (needed for XGBoost/SHAP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Expose port 8000 for FastAPI REST & WebSockets
EXPOSE 8000

# Command to train model if missing and launch FastAPI web server
CMD ["sh", "-c", "python backend/ml/train.py && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
