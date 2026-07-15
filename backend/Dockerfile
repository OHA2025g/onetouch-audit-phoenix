FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN grep -v '^emergentintegrations' requirements.txt > requirements.docker.txt \
    && echo httpx >> requirements.docker.txt \
    && echo openpyxl >> requirements.docker.txt \
    && pip install --no-cache-dir -r requirements.docker.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
