

import json
from datetime import datetime
from pathlib import Path

# SmartOps healing configuration
ALLOWED_SERVICES = ["demo-web-service"]

AUDIT_FILE = Path(__file__).parent / "healing_logs.json"


def save_log(message):

    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "action": message
    }

    logs = []

    if AUDIT_FILE.exists():
        try:
            logs = json.loads(AUDIT_FILE.read_text())
        except json.JSONDecodeError:
            logs = []

    logs.append(log_entry)

    AUDIT_FILE.write_text(json.dumps(logs, indent=4))


def check_service(service_name, service_status):

    print("\n===== SMARTOPS SELF-HEALING =====")

    print("Service:", service_name)
    print("Current Status:", service_status)

    if service_name not in ALLOWED_SERVICES:
        print("SECURITY ALERT: Service not allowed!")
        save_log("Blocked unauthorized healing request")
        return

    if service_status == "stopped":

        print("\n[WARNING] Service failure detected!")

        print("[SIMULATION MODE] Simulating recovery action...")

        # SAFE DEMONSTRATION:
        # Simulate restarting a test service.
        service_status = "running"

        print("[SIMULATION MODE] Restart operation simulated. No actual service was restarted.")

        if service_status == "running":

            print("[SUCCESS] Service recovered!")

            save_log(
                f"{service_name} recovery successful (simulation)"
            )

        else:

            print("[FAILED] Recovery unsuccessful.")

            save_log(
                f"{service_name} recovery failed"
            )

    else:

        print("\n[HEALTHY] Service is running normally.")

        save_log(
            f"{service_name} checked: healthy"
        )

    print("\n===== HEALING COMPLETED =====")


if __name__ == "__main__":

    # Simulate a failed service
    check_service(
        service_name="demo-web-service",
        service_status="stopped"
    )
