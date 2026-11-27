# Build from the repository root so both the backend and the dataset are in context:
#   docker build -f backend/Dockerfile -t larder-api .
#   docker run -p 8000:8000 -e GEMINI_API_KEY=... larder-api
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LARDER_DATA=/app/data \
    LARDER_ARTIFACTS=/app/backend/artifacts

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app backend/app
COPY backend/artifacts backend/artifacts
COPY data data

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
