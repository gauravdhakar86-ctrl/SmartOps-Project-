

import psutil
from datetime import datetime

CPU_LIMIT = 80
RAM_LIMIT = 80
DISK_LIMIT = 90


def diagnose_server():

    print("\n========== SMARTOPS DIAGNOSTICS ==========")

    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage("C:\\").percent

    problems = []

    # CPU diagnosis
    if cpu > CPU_LIMIT:
        problems.append("High CPU usage detected")

    # RAM diagnosis
    if ram > RAM_LIMIT:
        problems.append("High RAM usage detected")

    # Disk diagnosis
    if disk > DISK_LIMIT:
        problems.append("Low disk storage detected")

    print("\nTime:", datetime.now().strftime("%H:%M:%S"))

    print("\nServer Metrics:")
    print("CPU:", cpu, "%")
    print("RAM:", ram, "%")
    print("Disk:", disk, "%")

    print("\nDiagnostic Results:")

    if problems:

        for problem in problems:
            print("[WARNING]", problem)

        print("\nRecommended Actions:")

        if cpu > CPU_LIMIT:
            print("- Investigate CPU-consuming processes")

        if ram > RAM_LIMIT:
            print("- Review memory-consuming applications")

        if disk > DISK_LIMIT:
            print("- Review unnecessary files and storage")

    else:
        print("[HEALTHY] No threshold violations detected")

    print("\n========== DIAGNOSTICS COMPLETED ==========")


if __name__ == "__main__":
    diagnose_server()
