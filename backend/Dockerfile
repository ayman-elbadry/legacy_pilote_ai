FROM python:3.14-slim
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt && apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY backend /app/backend
COPY sandbox /app/sandbox
ENV PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 10001 --create-home pilot && mkdir /data && chown pilot:pilot /data
USER pilot
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
