FROM python:3.11-slim

WORKDIR /app

COPY configurator/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY configurator/ .
COPY shared/alerts /app/alerts

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
