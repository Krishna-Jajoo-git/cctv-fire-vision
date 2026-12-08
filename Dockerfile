# Spatiotemporal Early Fire & Smoke Detection (PyTorch 2.x + YOLO11s)
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

WORKDIR /app

# System libraries required by OpenCV and Ultralytics
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (PyTorch/torchvision already in base image)
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy model, backend, shared config/contracts, tests, and entrypoints
COPY shared/ /app/shared/
COPY model/ /app/model/
COPY backend/ /app/backend/
COPY tests/ /app/tests/
COPY run_eval.py /app/run_eval.py

# Ensure data and output mount points exist
RUN mkdir -p /app/data/raw /app/data/processed /app/data/feature_cache /app/data/manifests /app/outputs

CMD ["python", "run_eval.py", "--config", "shared/configs/config.yaml", "--dry-run"]
