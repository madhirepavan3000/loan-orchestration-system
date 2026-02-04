"""
Makefile-style commands for development.
Run with: python scripts/dev.py <command>
"""

import subprocess
import sys
import os

def run_command(cmd):
    """Run shell command."""
    print(f"$ {cmd}")
    return subprocess.run(cmd, shell=True)

def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/dev.py <command>")
        print("\nAvailable commands:")
        print("  docker-up       - Start all services with Docker Compose")
        print("  docker-down     - Stop all services")
        print("  docker-logs     - View Docker logs")
        print("  db-init         - Initialize database")
        print("  test            - Run tests")
        print("  lint            - Run linting")
        return

    command = sys.argv[1]

    if command == "docker-up":
        run_command("docker-compose -f infra/docker-compose.yml up -d")
    
    elif command == "docker-down":
        run_command("docker-compose -f infra/docker-compose.yml down")
    
    elif command == "docker-logs":
        run_command("docker-compose -f infra/docker-compose.yml logs -f")
    
    elif command == "db-init":
        run_command("python infra/postgres/init.py")
    
    elif command == "test":
        run_command("pytest tests/")
    
    elif command == "lint":
        run_command("pylint services/*/main.py")
    
    else:
        print(f"Unknown command: {command}")

if __name__ == "__main__":
    main()
