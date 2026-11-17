
import platform
import subprocess
import json


# =====================================================
# SMARTOPS WINDOWS SERVICE ANALYZER
# Discovery Only - No Service Restart
# =====================================================

def analyze_services():

    print("\n===== SMARTOPS SERVICE ANALYZER =====")

    if platform.system() != "Windows":

        return {
            "status": "UNSUPPORTED",
            "message": "Windows service analysis requires Windows.",
            "services": [],
            "execution_performed": False
        }

    try:

        # PowerShell command to discover services
        command = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            """
            Get-CimInstance Win32_Service |
            Select-Object Name, DisplayName, State,
            StartMode, ProcessId |
            ConvertTo-Json -Compress
            """
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=30,
            check=True
        )

        if not result.stdout.strip():

            return {
                "status": "SUCCESS",
                "total_services": 0,
                "services": [],
                "execution_performed": False
            }

        raw_services = json.loads(result.stdout)

        # PowerShell returns an object instead of
        # a list when only one service is found.
        if isinstance(raw_services, dict):
            raw_services = [raw_services]

        services = []

        for item in raw_services:

            state = str(
                item.get("State", "Unknown")
            ).upper()

            service = {

                "name": item.get("Name"),

                "display_name": item.get("DisplayName"),

                "status": state,

                "startup_type": item.get("StartMode"),

                "pid": item.get("ProcessId"),

                "healthy": state == "RUNNING",

                "restart_allowed": False,

                "automatic_restart": False

            }

            services.append(service)

        # Running services first
        services.sort(
            key=lambda service: (
                service["status"] != "RUNNING",
                service["name"] or ""
            )
        )

        running_count = sum(
            service["status"] == "RUNNING"
            for service in services
        )

        stopped_count = sum(
            service["status"] == "STOPPED"
            for service in services
        )

        print("\nTotal services:", len(services))

        print("Running services:", running_count)

        print("Stopped services:", stopped_count)

        print("\nTop 15 services:\n")

        for index, service in enumerate(
            services[:15], start=1
        ):

            print(
                f"{index}. {service['display_name']} | "
                f"Status: {service['status']} | "
                f"Startup: {service['startup_type']}"
            )

        print("\n===== SAFETY STATUS =====")

        print("Service restart: DISABLED")

        print("Automatic restart: DISABLED")

        print("Execution performed: NO")

        return {

            "status": "SUCCESS",

            "total_services": len(services),

            "running_services": running_count,

            "stopped_services": stopped_count,

            "services": services,

            "execution_performed": False

        }

    except subprocess.TimeoutExpired:

        return {
            "status": "ERROR",
            "message": "Service discovery timed out.",
            "services": [],
            "execution_performed": False
        }

    except subprocess.CalledProcessError as error:

        return {
            "status": "ERROR",
            "message": error.stderr or str(error),
            "services": [],
            "execution_performed": False
        }

    except (json.JSONDecodeError, OSError) as error:

        return {
            "status": "ERROR",
            "message": str(error),
            "services": [],
            "execution_performed": False
        }


# =====================================================
# MANUAL TEST
# =====================================================

if __name__ == "__main__":

    result = analyze_services()

    print("\n===== FINAL RESULT =====")

    print("Status:", result["status"])

    print(
        "Total Services:",
        result.get("total_services", 0)
    )

    print(
        "Execution Performed:",
        result["execution_performed"]
    )