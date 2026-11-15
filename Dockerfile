FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api ./api
COPY scripts ./scripts
COPY app.py .

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
