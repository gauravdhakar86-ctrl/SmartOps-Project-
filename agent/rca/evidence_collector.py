

import psutil
import platform
from datetime import datetime

from backend.database import get_connection


# ==========================================
# SMARTOPS RCA - EVIDENCE COLLECTOR
# ==========================================

PROTECTED_PROCESSES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
    "memcompression",
    "python.exe",
    "pythonw.exe",
    "fontdrvhost.exe"
}

HIGH_MEMORY_THRESHOLD_MB = 500


# ==========================================
# 1. COLLECT CURRENT SERVER METRICS
# ==========================================

def collect_current_metrics():

    cpu = psutil.cpu_percent(interval=1)

    memory = psutil.virtual_memory()

    disk = psutil.disk_usage("C:\\")

    return {
        "hostname": platform.node(),
        "timestamp": datetime.now().isoformat(),
        "cpu": {
            "usage_percent": round(cpu, 2)
        },
        "ram": {
            "usage_percent": round(memory.percent, 2),
            "total_gb": round(
                memory.total / (1024 ** 3), 2
            ),
            "available_gb": round(
                memory.available / (1024 ** 3), 2
            ),
            "used_gb": round(
                memory.used / (1024 ** 3), 2
            )
        },
        "disk": {
            "usage_percent": round(disk.percent, 2),
            "total_gb": round(
                disk.total / (1024 ** 3), 2
            ),
            "free_gb": round(
                disk.free / (1024 ** 3), 2
            ),
            "used_gb": round(
                disk.used / (1024 ** 3), 2
            )
        }
    }


# ==========================================
# 2. COLLECT PROCESS EVIDENCE
# ==========================================

def collect_process_evidence():

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_info"]
    ):

        try:

            info = process.info

            memory = info["memory_info"]

            if not memory:
                continue

            name = info["name"] or "Unknown"

            memory_mb = round(
                memory.rss / (1024 * 1024), 2
            )

            protected = (
                name.lower() in PROTECTED_PROCESSES
            )

            high_memory = (
                memory_mb >= HIGH_MEMORY_THRESHOLD_MB
            )

            if protected:
                classification = "PROTECTED"

            elif high_memory:
                classification = "HIGH MEMORY"

            else:
                classification = "NORMAL"

            processes.append({
                "pid": info["pid"],
                "name": name,
                "memory_mb": memory_mb,
                "protected": protected,
                "high_memory": high_memory,
                "classification": classification
            })

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):
            continue

    processes.sort(
        key=lambda item: item["memory_mb"],
        reverse=True
    )

    top_processes = processes[:10]

    candidates = [
        process
        for process in top_processes
        if process["high_memory"]
        and not process["protected"]
    ]

    return {
        "total_processes_observed": len(processes),
        "top_processes": top_processes,
        "high_memory_candidates": candidates,
        "protected_processes": [
            process
            for process in top_processes
            if process["protected"]
        ]
    }


# ==========================================
# 3. COLLECT HISTORICAL METRICS
# ==========================================

def collect_historical_metrics(limit=10):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                hostname,
                cpu_usage,
                ram_usage,
                disk_usage,
                recorded_at
            FROM server_metrics
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )

        records = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return records

    finally:
        connection.close()


# ==========================================
# 4. GENERATE COMPLETE EVIDENCE
# ==========================================

def collect_all_evidence():

    print("\n========== SMARTOPS EVIDENCE COLLECTION ==========")

    evidence = {
        "collected_at": datetime.now().isoformat(),
        "server_metrics": {},
        "process_evidence": {},
        "historical_metrics": [],
        "collection_status": {}
    }

    # Current metrics
    try:

        evidence["server_metrics"] = (
            collect_current_metrics()
        )

        evidence["collection_status"]["metrics"] = "SUCCESS"

    except Exception as error:

        evidence["collection_status"]["metrics"] = (
            f"FAILED: {str(error)}"
        )

    # Process information
    try:

        evidence["process_evidence"] = (
            collect_process_evidence()
        )

        evidence["collection_status"]["processes"] = "SUCCESS"

    except Exception as error:

        evidence["collection_status"]["processes"] = (
            f"FAILED: {str(error)}"
        )

    # Historical information
    try:

        evidence["historical_metrics"] = (
            collect_historical_metrics()
        )

        evidence["collection_status"]["history"] = "SUCCESS"

    except Exception as error:

        evidence["collection_status"]["history"] = (
            f"FAILED: {str(error)}"
        )

    print("\nEvidence collection status:")

    for name, status in evidence["collection_status"].items():
        print(f"{name}: {status}")

    print("\nEvidence collection completed.")

    return evidence


# ==========================================
# 5. MANUAL TEST
# ==========================================

if __name__ == "__main__":

    result = collect_all_evidence()

    print("\n===== CURRENT SERVER METRICS =====")
    print(result["server_metrics"])

    print("\n===== TOP RAM PROCESSES =====")

    for process in result.get(
        "process_evidence", {}
    ).get("top_processes", []):

        print(
            process["name"],
            "| PID:", process["pid"],
            "| RAM:", process["memory_mb"], "MB",
            "|", process["classification"]
        )

    print("\n===== HIGH MEMORY CANDIDATES =====")

    for process in result.get(
        "process_evidence", {}
    ).get("high_memory_candidates", []):

        print(
            process["name"],
            "|", process["memory_mb"], "MB"
        )

    print("\n===== HISTORICAL METRICS =====")

    for record in result["historical_metrics"]:
        print(record)

    print("\n===== EVIDENCE COLLECTION FINISHED =====")
    print("No process was terminated.")
    print("No recovery action was executed.")
