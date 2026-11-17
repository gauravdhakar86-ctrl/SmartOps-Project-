

import psutil
import platform
import socket
import json
from datetime import datetime


def collect_server_metrics():

    # 1. Computer information
    hostname = socket.gethostname()
    operating_system = platform.system()

    # 2. CPU monitoring
    cpu_usage = psutil.cpu_percent(interval=1)

    # 3. RAM monitoring
    memory = psutil.virtual_memory()

    # 4. Disk monitoring
    disk = psutil.disk_usage("C:\\" if operating_system == "Windows" else "/")

    # 5. Server uptime
    boot_time = psutil.boot_time()
    uptime = int(datetime.now().timestamp() - boot_time)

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
            "used_percent": memory.percent,
            "available_gb": round(memory.available / (1024 ** 3), 2)
        },

        "disk": {
            "total_gb": round(disk.total / (1024 ** 3), 2),
            "used_percent": disk.percent,
            "free_gb": round(disk.free / (1024 ** 3), 2)
        },

        "uptime_seconds": uptime
    }

    return metrics


if __name__ == "__main__":

    server_data = collect_server_metrics()

    print("\n========== SMARTOPS MONITORING ==========")

    print(json.dumps(server_data, indent=4))

    print("\n========== MONITORING COMPLETED ==========")
