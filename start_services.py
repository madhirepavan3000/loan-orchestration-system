"""Start all services concurrently and keep them alive."""
import subprocess
import sys
import os
import time

# Suppress buffering
sys.stdout = open(sys.stdout.fileno(), mode='w', buffering=1)

sys.path.insert(0, os.path.dirname(__file__))
from shared.utils.db_local import engine
from shared.models.base import Base

print("=" * 80)
print("🚀 KreditBee Services Startup")
print("=" * 80)

# Initialize database
print("\n📦 Initializing SQLite database...")
Base.metadata.create_all(bind=engine)
print("✅ Database ready\n")

# Services to start
services = {
    "user": ("services/user-service/main.py", 8001),
    "loan": ("services/loan-service/main.py", 8002),
    "payment": ("services/payment-service/main.py", 8003),
    "notification": ("services/notification-service/main.py", 8004),
}

processes = []

# Start each service
for name, (script, port) in services.items():
    print(f"🚀 Starting {name.upper()} service on port {port}...")
    try:
        proc = subprocess.Popen(
            [sys.executable, script],
            cwd=os.path.dirname(__file__),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == 'win32' else 0
        )
        processes.append(proc)
    except Exception as e:
        print(f"❌ Failed to start {name}: {e}")

# Start worker
print(f"🚀 Starting WORKER service...")
try:
    worker = subprocess.Popen(
        [sys.executable, "services/worker-service/main.py"],
        cwd=os.path.dirname(__file__),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == 'win32' else 0
    )
    processes.append(worker)
except Exception as e:
    print(f"❌ Failed to start worker: {e}")

print("\n" + "=" * 80)
print("✅ ALL SERVICES STARTED!")
print("=" * 80)
print("\n🌐 API Endpoints:")
print("   User Service:         http://localhost:8001/health")
print("   Loan Service:         http://localhost:8002/health")
print("   Payment Service:      http://localhost:8003/health")
print("   Notification Service: http://localhost:8004/health")
print("\n📚 Documentation: See README.md for full API reference")
print("💡 Test: curl http://localhost:8001/health")
print("\n" + "=" * 80)
print("Press Ctrl+C to stop all services")
print("=" * 80 + "\n")

# Keep everything running
try:
    while True:
        # Check if processes are still alive
        for i, proc in enumerate(processes):
            if proc and proc.poll() is not None:
                print(f"⚠️  Process {i} has died")
        time.sleep(1)
except KeyboardInterrupt:
    print("\n\n🛑 Stopping all services...")
    for proc in processes:
        if proc:
            try:
                if sys.platform == 'win32':
                    os.killpg(os.getpgid(proc.pid), 9)
                else:
                    proc.terminate()
            except:
                pass
    print("✅ Services stopped\n")
