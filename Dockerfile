FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    APP_HOST=0.0.0.0

# System deps: Tesseract OCR for Linux WhatsApp screenshot extraction + OpenCV runtime libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir \
    starlette>=0.40.0 \
    uvicorn>=0.30.0 \
    python-multipart>=0.0.9 \
    requests>=2.31.0 \
    beautifulsoup4>=4.12.0 \
    pillow>=10.0.0 \
    opencv-python-headless>=4.9.0 \
    numpy>=2.0.0

COPY . .

# Ensure trained model & demo WhatsApp screenshots exist inside image
RUN python scripts/train_model.py && python scripts/generate_demo_assets.py

EXPOSE 7860

CMD ["python", "run.py"]
