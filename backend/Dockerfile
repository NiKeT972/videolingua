FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY videolingua ./videolingua
RUN pip install --no-cache-dir ".[lipsync]"

ENV DATA_DIR=/tmp/videolingua
EXPOSE 8000
CMD ["sh", "-c", "uvicorn videolingua.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
