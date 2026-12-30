FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    UPLOAD_DIR=/tmp/ctc \
    OMP_THREAD_LIMIT=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=10000

WORKDIR /app

# Install OCR dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-eng && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/production.lock .

RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if [ -f /run/secrets/build_ca ]; then \
        export PIP_CERT=/run/secrets/build_ca; \
    fi; \
    pip install --no-cache-dir -r production.lock && pip check

# Copy application files
COPY backend backend
COPY frontend frontend
COPY sample_documents sample_documents

# Set permissions
RUN chmod -R a+rX /app

# Run as a non-root user
USER 10001:10001

# Render default port
EXPOSE 10000

# Application health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','10000')+'/api/v1/health',timeout=3)"

# Start FastAPI
CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips '*' --workers 1 --no-access-log --no-server-header --timeout-keep-alive 5 --limit-concurrency 64"]