
import psutil
import platform
import socket
import json
import math
import os

from datetime import datetime


# =====================================
# METRIC VALIDATION
# =====================================

def validate_percentage(name, value):
    """Validate CPU, RAM and disk usage percentages."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a numeric value.")

    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")

    if not 0 <= value <= 100:
        raise ValueError(f"{name} must be between 0 and 100.")

    return round(float(value), 2)


# =====================================
# SERVER METRICS COLLECTION
# =====================================

def collect_server_metrics():
    """Collect and validate server performance metrics."""

    try:
        # 1. Computer information
        hostname = socket.gethostname()
        operating_system = platform.system()

        if not hostname or not hostname.strip():
            raise ValueError("Server hostname is unavailable.")

        # 2. CPU monitoring
        cpu_usage = validate_percentage(
            "CPU usage",
            psutil.cpu_percent(interval=1)
        )

        # 3. RAM monitoring
        memory = psutil.virtual_memory()

        ram_usage = validate_percentage(
            "RAM usage",
            memory.percent
        )

        # 4. System disk monitoring
        if operating_system == "Windows":
            disk_path = os.environ.get("SystemDrive", "C:") + "\\"
        else:
            disk_path = "/"

        disk = psutil.disk_usage(disk_path)

        disk_usage = validate_percentage(
            "Disk usage",
            disk.percent
        )

        # 5. Server uptime
        boot_time = psutil.boot_time()
        uptime = int(datetime.now().timestamp() - boot_time)

        if uptime < 0:
            raise ValueError("Invalid server uptime.")

        # 6. Store information
        metrics = {
            "hostname": hostname,
            "operating_system": operating_system,
            "timestamp": datetime.now().isoformat(),

            "cpu": {
                "usage_percent": cpu_usage
            },

            "memory": {
                "total_gb": round(memory.total / (1024 ** 3), 2),
                "used_percent": ram_usage,
                "available_gb": round(memory.available / (1024 ** 3), 2)
            },

            "disk": {
                "total_gb": round(disk.total / (1024 ** 3), 2),
                "used_percent": disk_usage,
                "free_gb": round(disk.free / (1024 ** 3), 2)
            },

            "uptime_seconds": uptime
        }

        return metrics

    except (psutil.Error, OSError, ValueError, TypeError):
        raise

    except Exception as error:
        raise RuntimeError(
            "Unexpected server metrics collection failure."
        ) from error


# =====================================
# APPLICATION ENTRY POINT
# =====================================

if __name__ == "__main__":

    try:
        server_data = collect_server_metrics()

        print("\n========== SMARTOPS MONITORING ==========")
        print(json.dumps(server_data, indent=4))
        print("\n========== MONITORING COMPLETED ==========")

    except Exception as error:
        print(f"\n[MONITORING ERROR] {error}")
