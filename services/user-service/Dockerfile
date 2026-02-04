FROM python:3.11-slim

WORKDIR /app

# Copy requirements
COPY services/user-service/requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared modules
COPY shared/ /shared/

# Copy service code
COPY services/user-service/ .

EXPOSE 8001

CMD ["python", "main.py"]
