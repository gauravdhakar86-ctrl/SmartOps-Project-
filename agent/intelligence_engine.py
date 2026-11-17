
import psutil
from datetime import datetime


# ==========================================
# SMARTOPS INTELLIGENCE CONFIGURATION
# ==========================================

THRESHOLDS = {
    "CPU": {
        "warning": 80,
        "critical": 95
    },
    "RAM": {
        "warning": 80,
        "critical": 95
    },
    "DISK": {
        "warning": 90,
        "critical": 98
    }
}

PROCESS_MEMORY_LIMIT_MB = 500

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
    "dwm.exe",
    "explorer.exe",
    "memcompression"
}


# ==========================================
# RESOURCE CLASSIFICATION
# ==========================================

def classify_resource(name, value):

    limits = THRESHOLDS[name]

    if value >= limits["critical"]:
        return "CRITICAL"

    if value >= limits["warning"]:
        return "WARNING"

    return "NORMAL"


# ==========================================
# RESOURCE DIAGNOSTICS
# ==========================================

def analyze_resources(cpu, ram, disk):

    resources = {
        "CPU": cpu,
        "RAM": ram,
        "DISK": disk
    }

    findings = []
    recommendations = []

    for name, value in resources.items():

        status = classify_resource(name, value)

        if status == "NORMAL":
            continue

        findings.append({
            "resource": name,
            "usage_percent": round(value, 2),
            "severity": status
        })

        if name == "CPU":

            recommendations.append(
                "Inspect CPU-intensive applications "
                "and check for unusually high workloads."
            )

        elif name == "RAM":

            recommendations.append(
                "Inspect memory-consuming applications. "
                "Close unnecessary applications manually "
                "after reviewing them."
            )

        elif name == "DISK":

            recommendations.append(
                "Review disk space usage, temporary files "
                "and large unnecessary files before cleanup."
            )

    return findings, recommendations


# ==========================================
# PROCESS INTELLIGENCE
# ==========================================

def analyze_processes():

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_info"]
    ):

        try:

            info = process.info

            if not info["memory_info"]:
                continue

            name = info["name"] or "Unknown"

            memory_mb = (
                info["memory_info"].rss / (1024 * 1024)
            )

            normalized_name = name.lower()

            is_protected = (
                normalized_name in PROTECTED_PROCESSES
            )

            if is_protected:

                classification = "PROTECTED"

            elif memory_mb >= PROCESS_MEMORY_LIMIT_MB:

                classification = "HIGH MEMORY"

            else:

                classification = "NORMAL"

            if is_protected:

                recommendation = (
                    "PROTECTED - Never terminate this process."
                )

            elif classification == "HIGH MEMORY":

                recommendation = (
                    "REVIEW - Inspect the application "
                    "and its memory usage manually."
                )

            else:

                recommendation = "NORMAL"

            processes.append({
                "pid": info["pid"],
                "name": name,
                "memory_mb": round(memory_mb, 2),
                "classification": classification,
                "recommendation": recommendation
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

    return processes[:10]


# ==========================================
# MAIN INTELLIGENCE ENGINE
# ==========================================

def run_intelligence(cpu, ram, disk):

    findings, recommendations = analyze_resources(
        cpu,
        ram,
        disk
    )

    processes = analyze_processes()

    high_memory_processes = [
        process
        for process in processes
        if process["classification"] == "HIGH MEMORY"
    ]

    for process in high_memory_processes:

        recommendations.append(
            f"Review {process['name']} "
            f"(PID: {process['pid']}) using "
            f"{process['memory_mb']} MB RAM."
        )

    if not findings and not high_memory_processes:

        overall_status = "HEALTHY"

    elif any(
        item["severity"] == "CRITICAL"
        for item in findings
    ):

        overall_status = "CRITICAL"

    else:

        overall_status = "NEEDS ATTENTION"

    if not recommendations:

        recommendations.append(
            "No immediate action required. "
            "Continue monitoring server health."
        )

    return {
        "engine": "SmartOps Intelligence Engine",
        "timestamp": datetime.now().isoformat(),
        "overall_status": overall_status,
        "metrics": {
            "cpu": round(cpu, 2),
            "ram": round(ram, 2),
            "disk": round(disk, 2)
        },
        "findings": findings,
        "processes": processes,
        "high_memory_candidates": high_memory_processes,
        "recommendations": recommendations,
        "execution_performed": False,
        "mode": "ANALYSIS_ONLY"
    }


# ==========================================
# MANUAL TEST
# ==========================================

if __name__ == "__main__":

    print("\n===== SMARTOPS INTELLIGENCE ENGINE =====")

    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage("C:\\").percent

    result = run_intelligence(cpu, ram, disk)

    print("\nOverall Status:", result["overall_status"])

    print("\nResource Findings:")

    for finding in result["findings"]:
        print(finding)

    print("\nTop RAM Processes:")

    for process in result["processes"]:
        print(
            process["name"],
            "| PID:", process["pid"],
            "| RAM:", process["memory_mb"], "MB",
            "|", process["classification"]
        )

    print("\nRecommendations:")

    for recommendation in result["recommendations"]:
        print("-", recommendation)

    print("\nExecution performed:", result["execution_performed"])
    print("Mode:", result["mode"])

    print("\n===== ANALYSIS COMPLETED =====")
