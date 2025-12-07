FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
COPY main.py .
COPY data/processed/scores_dept_26.json ./data/processed/scores_dept_26.json
COPY data/processed/duplicates.json ./data/processed/duplicates.json

RUN pip install --no-cache-dir -r requirements.txt

ENV DATA_DIR=/app/data/processed

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]