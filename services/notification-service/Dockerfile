FROM python:3.11-slim

WORKDIR /app

COPY services/notification-service/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY shared/ /shared/
COPY services/notification-service/ .

EXPOSE 8004

CMD ["python", "main.py"]
