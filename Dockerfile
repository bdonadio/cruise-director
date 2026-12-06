FROM python:3.13-slim
RUN pip install --no-cache-dir cryptography certifi && apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY app/ /app/
USER 1000:1000
CMD ["python", "-u", "/app/announcer.py"]
