

import time
from datetime import datetime

from agent.monitor import collect_server_metrics
from agent.process_analyzer import analyze_processes

from backend.database import (
    initialize_database,
    save_metrics,
    save_alert,
    get_active_alert,
    resolve_alert
)


# =====================================
# SMARTOPS CONFIGURATION
# =====================================

CPU_WARNING = 80
RAM_WARNING = 80
DISK_WARNING = 90

CPU_CRITICAL = 95
RAM_CRITICAL = 95
DISK_CRITICAL = 98

MONITOR_INTERVAL = 5


# =====================================
# INTELLIGENT ALERT ENGINE
# =====================================

def check_alert(metric_name, value, warning, critical):

    if value >= critical:
        severity = "CRITICAL"

    elif value >= warning:
        severity = "WARNING"

    else:
        severity = None

    # Resource returned to normal
    if severity is None:

        resolve_alert(metric_name)

        return False

    # Check SQLite for an existing active alert
    existing_alert = get_active_alert(metric_name)

    if existing_alert:

        print(
            f"[ACTIVE] {metric_name} problem continues. "
            f"Alert ID: {existing_alert['id']}"
        )

        return False

    # Create a new persistent alert
    message = (
        f"High {metric_name} usage detected: {value:.1f}%"
    )

    saved = save_alert(
        metric_name,
        message,
        severity
    )

    if saved:

        print(f"[{severity}] {message}")

        return True

    return False


# =====================================
# SMARTOPS MONITORING ENGINE
# =====================================

def run_smartops():

    initialize_database()

    print("\n======================================")
    print("       SMARTOPS INTELLIGENT ENGINE")
    print("======================================")

    print("SQLite connected.")
    print("Persistent alerts enabled.")
    print("Duplicate prevention enabled.")

    try:

        while True:

            # Collect server metrics
            metrics = collect_server_metrics()

            cpu = metrics["cpu"]["usage_percent"]
            ram = metrics["memory"]["used_percent"]
            disk = metrics["disk"]["used_percent"]

            hostname = metrics["hostname"]

            print("\n--------------------------------------")
            print("Time:", datetime.now().strftime("%H:%M:%S"))
            print("Server:", hostname)

            print(f"CPU Usage: {cpu}%")
            print(f"RAM Usage: {ram}%")
            print(f"Disk Usage: {disk}%")

            # Save monitoring data
            save_metrics(
                hostname,
                cpu,
                ram,
                disk
            )

            print("\n===== DIAGNOSTIC ENGINE =====")

            # CPU alert
            check_alert(
                "CPU",
                cpu,
                CPU_WARNING,
                CPU_CRITICAL
            )

            # RAM alert
            new_ram_alert = check_alert(
                "RAM",
                ram,
                RAM_WARNING,
                RAM_CRITICAL
            )

            # Disk alert
            check_alert(
                "DISK",
                disk,
                DISK_WARNING,
                DISK_CRITICAL
            )

            # Analyze processes only when a new RAM alert is created
            if new_ram_alert:

                print("\n[DIAGNOSTIC] Analyzing RAM-consuming processes...")

                analyze_processes()

            print("\n===== MONITORING SUMMARY =====")

            print("Monitoring cycle completed.")
            print("Persistent alert records updated.")

            print(
                f"\nNext monitoring cycle in "
                f"{MONITOR_INTERVAL} seconds..."
            )

            time.sleep(MONITOR_INTERVAL)

    except KeyboardInterrupt:

        print("\n\nSmartOps monitoring stopped safely.")


# =====================================
# APPLICATION ENTRY POINT
# =====================================

if __name__ == "__main__":

    run_smartops()
