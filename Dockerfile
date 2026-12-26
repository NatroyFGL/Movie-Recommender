FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api ./api
COPY scripts ./scripts
COPY seed ./seed
COPY app.py .

#fill the database if it is empty, then start the API. hosts like Render choose the port with $PORT
CMD ["sh", "-c", "python -m scripts.bootstrap && uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
