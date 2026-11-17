
import psutil
import time
from datetime import datetime

# SmartOps Alert Thresholds
CPU_THRESHOLD = 80
RAM_THRESHOLD = 80
DISK_THRESHOLD = 90

def monitor_server():

    print("\n===================================")
    print("       SMARTOPS MONITORING")
    print("===================================")

    try:
        while True:

            # Collect server metrics
            cpu = psutil.cpu_percent(interval=1)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("C:\\").percent

            current_time = datetime.now().strftime("%H:%M:%S")

            print(f"\nTime: {current_time}")
            print(f"CPU Usage: {cpu}%")
            print(f"RAM Usage: {ram}%")
            print(f"Disk Usage: {disk}%")

            # Detect problems
            if cpu > CPU_THRESHOLD:
                print("WARNING: High CPU Usage!")

            if ram > RAM_THRESHOLD:
                print("WARNING: High RAM Usage!")

            if disk > DISK_THRESHOLD:
                print("WARNING: Disk Almost Full!")

            if (
                cpu <= CPU_THRESHOLD
                and ram <= RAM_THRESHOLD
                and disk <= DISK_THRESHOLD
            ):
                print("STATUS: All Systems Normal")

            print("-----------------------------------")

            # Wait before next monitoring cycle
            time.sleep(4)

    except KeyboardInterrupt:
        print("\nSmartOps Monitoring Stopped.")

if __name__ == "__main__":
    monitor_server()
