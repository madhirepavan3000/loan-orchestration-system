#!/bin/bash

# Quick Start Guide for KreditBee Loan Disbursement System

echo "🚀 KreditBee Backend - Quick Start"
echo "=================================="

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

echo "✅ Docker found"

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install it: https://docs.docker.com/compose/install/"
    exit 1
fi

echo "✅ Docker Compose found"

# Start services
echo ""
echo "🔄 Starting services with Docker Compose..."
docker-compose -f infra/docker-compose.yml up -d

echo ""
echo "⏳ Waiting for services to start..."
sleep 5

# Check health of services
echo ""
echo "🏥 Checking service health..."

services=("8001" "8002" "8003" "8004")
service_names=("User" "Loan" "Payment" "Notification")

for i in "${!services[@]}"; do
    port="${services[$i]}"
    name="${service_names[$i]}"
    
    if curl -s "http://localhost:$port/health" > /dev/null; then
        echo "✅ $name Service (port $port) - HEALTHY"
    else
        echo "⚠️  $name Service (port $port) - NOT READY YET (still starting...)"
    fi
done

echo ""
echo "✅ All services started!"
echo ""
echo "📡 Available Endpoints:"
echo "   User Service:         http://localhost:8001"
echo "   Loan Service:         http://localhost:8002"
echo "   Payment Service:      http://localhost:8003"
echo "   Notification Service: http://localhost:8004"
echo ""
echo "📚 Next Steps:"
echo "   1. Read README.md for API documentation"
echo "   2. Test endpoints with: curl -X GET http://localhost:8001/health"
echo "   3. Check logs with: docker-compose -f infra/docker-compose.yml logs -f"
echo "   4. Stop services: docker-compose -f infra/docker-compose.yml down"
echo ""
echo "💡 Try the first API call:"
echo "   curl -X POST http://localhost:8001/register \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"email\":\"user@example.com\",\"phone\":\"+919876543210\",\"password\":\"Pass123\",\"first_name\":\"John\",\"last_name\":\"Doe\"}'"
echo ""
