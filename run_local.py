"""Initialize database and start all services."""
import subprocess
import time
import os
import sys

# Add shared to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from shared.utils.db_local import engine
from shared.models.base import Base

print("=" * 80)
print("🚀 KreditBee Local Development Startup")
print("=" * 80)

# Initialize database
print("\n📦 Initializing database...")
Base.metadata.create_all(bind=engine)
print("✅ Database initialized (SQLite: kreditbee.db)")

# Define services
services = [
    ("User Service", "services/user-service/main.py", 8001),
    ("Loan Service", "services/loan-service/main.py", 8002),
    ("Payment Service", "services/payment-service/main.py", 8003),
    ("Notification Service", "services/notification-service/main.py", 8004),
]

print("\n🎯 Starting services...\n")

# Start each service in background
processes = []
for name, file, port in services:
    print(f"Starting {name} (port {port})...")
    proc = subprocess.Popen(
        [sys.executable, file],
        cwd=os.path.dirname(__file__),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    processes.append((name, proc, port))
    time.sleep(1)

# Also start worker service
print(f"Starting Worker Service...")
worker_proc = subprocess.Popen(
    [sys.executable, "services/worker-service/main.py"],
    cwd=os.path.dirname(__file__),
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE
)
processes.append(("Worker Service", worker_proc, None))

print("\n" + "=" * 80)
print("✅ All services started!")
print("=" * 80)
print("\n📡 Services available at:")
print("   User Service:         http://localhost:8001")
print("   Loan Service:         http://localhost:8002")
print("   Payment Service:      http://localhost:8003")
print("   Notification Service: http://localhost:8004")
print("\n💡 Test with: curl http://localhost:8001/health")
print("\n📚 Documentation: See README.md for API endpoints")
print("\n⚠️  Press Ctrl+C to stop all services")
print("=" * 80 + "\n")

# Keep services running
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n\n🛑 Shutting down services...")
    for name, proc, port in processes:
        try:
            proc.terminate()
            print(f"  ✓ {name} stopped")
        except:
            pass
    print("✅ All services stopped\n")
