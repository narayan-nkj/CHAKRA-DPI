# Multi-stage / lightweight CPU-only container for CHAKRA-DPI
FROM python:3.12-slim

# Prevent Python from writing .pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

WORKDIR /app

# Install minimal OS dependencies for compilation and health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for Docker layer caching
COPY requirements.txt .

# Install dependencies (CPU-only, prebuilt wheels on arm64 and x86_64)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy source code and configuration files
COPY src/ ./src/
COPY ui/ ./ui/
COPY configs/ ./configs/
COPY eval/ ./eval/
COPY scripts/ ./scripts/
COPY tests/ ./tests/
COPY docs/generated/ ./docs/generated/
COPY data/models/ ./data/models/
COPY data/splits/ ./data/splits/
COPY pyproject.toml README.md Makefile ./
COPY docker-entrypoint.sh ./

RUN chmod +x docker-entrypoint.sh scripts/*.py

# Entrypoint initializes databases on first run if volume is empty
ENTRYPOINT ["./docker-entrypoint.sh"]

# Default command runs the FastAPI risk relay service
CMD ["uvicorn", "src.risk_service.api:app", "--host", "0.0.0.0", "--port", "8000"]
