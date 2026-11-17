
import platform
import subprocess
import json


# Windows ke critical services — inhe recovery ke liye kabhi select nahi karna
PROTECTED_SERVICES = {
    # Core Windows services
    "rpcss",
    "dcomlaunch",
    "plugplay",
    "eventlog",
    "winmgmt",
    "samss",
    "lsass",
    "services",
    "wininit",
    "schedule",

    # Windows security services
    "windefend",
    "mpssvc",
    "bfe",
    "securityhealthservice",
    "wscsvc",
    "sense",
    "wdnissvc",
    "msmpeng",

    # Other important system services
    "cryptsvc",
    "trustedinstaller",
    "winlogon",
    "power",
    "profsvc",
}


def get_service_details(service_name):
    """
    Windows service ki details read karta hai.
    Koi service modify ya restart nahi hoti.
    """

    if platform.system() != "Windows":
        return {
            "status": "ERROR",
            "message": "Service recovery analysis is currently supported only on Windows."
        }

    if not service_name or not isinstance(service_name, str):
        return {
            "status": "ERROR",
            "message": "A valid service name is required."
        }

    safe_name = service_name.strip()

    # PowerShell command mein service name ko safely quote karein
    escaped_name = safe_name.replace("'", "''")

    command = (
        f"Get-CimInstance Win32_Service "
        f"-Filter \"Name='{escaped_name}'\" | "
        "Select-Object Name, DisplayName, State, StartMode, ProcessId "
        "| ConvertTo-Json -Compress"
    )

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=20,
            check=True
        )

        if not result.stdout.strip():
            return {
                "status": "NOT_FOUND",
                "message": f"Service '{safe_name}' was not found."
            }

        service = json.loads(result.stdout)

        if isinstance(service, list):
            if not service:
                return {
                    "status": "NOT_FOUND",
                    "message": f"Service '{safe_name}' was not found."
                }
            service = service[0]

        actual_name = service.get("Name", "")
        state = service.get("State", "Unknown")
        startup_type = service.get("StartMode", "Unknown")

        protected = actual_name.lower() in PROTECTED_SERVICES

        return {
            "status": "SUCCESS",
            "service": {
                "name": actual_name,
                "display_name": service.get("DisplayName"),
                "state": state,
                "startup_type": startup_type,
                "pid": service.get("ProcessId"),
                "protected": protected
            },
            "recovery": {
                "recommendation": (
                    "MANUAL_REVIEW_REQUIRED"
                    if not protected
                    else "PROTECTED_SERVICE"
                ),
                "approval_required": True,
                "restart_allowed": False,
                "automatic_restart": False,
                "execution_performed": False
            }
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "ERROR",
            "message": "Service query timed out."
        }

    except subprocess.CalledProcessError as error:
        return {
            "status": "ERROR",
            "message": error.stderr.strip() or "PowerShell service query failed."
        }

    except json.JSONDecodeError:
        return {
            "status": "ERROR",
            "message": "Could not parse service information."
        }

    except OSError as error:
        return {
            "status": "ERROR",
            "message": str(error)
        }


if __name__ == "__main__":
    # Example test — apne computer par kisi known service ka naam use karein
    result = get_service_details("Spooler")

    print(json.dumps(result, indent=4))

    print("\nSAFETY STATUS")
    print("Service restart: DISABLED")
    print("Automatic restart: DISABLED")
    print("Execution performed: NO")