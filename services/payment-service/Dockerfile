FROM python:3.11-slim

WORKDIR /app

COPY services/payment-service/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY shared/ /shared/
COPY services/payment-service/ .

EXPOSE 8003

CMD ["python", "main.py"]
