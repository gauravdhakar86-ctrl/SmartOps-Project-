
import psutil

# Processes that SmartOps must never recommend for termination.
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
}

# Applications above this RAM usage will be flagged.
HIGH_MEMORY_THRESHOLD_MB = 500


def analyze_processes():

    print("\n===== SMARTOPS PROCESS ANALYZER =====")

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
            memory_mb = memory.rss / (1024 * 1024)

            protected = name.lower() in PROTECTED_PROCESSES

            process_data = {
                "pid": info["pid"],
                "name": name,
                "memory_mb": round(memory_mb, 2),
                "protected": protected,
                "high_memory": (
                    memory_mb >= HIGH_MEMORY_THRESHOLD_MB
                ),
                "recommendation": (
                    "PROTECTED - Do not terminate"
                    if protected
                    else (
                        "REVIEW - High memory usage"
                        if memory_mb >= HIGH_MEMORY_THRESHOLD_MB
                        else "NORMAL"
                    )
                )
            }

            processes.append(process_data)

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):
            continue

    # Highest RAM usage first.
    processes.sort(
        key=lambda x: x["memory_mb"],
        reverse=True
    )

    print("\nTop 10 RAM Consuming Processes:\n")

    for index, process in enumerate(processes[:10], start=1):

        print(
            f"{index}. {process['name']} | "
            f"PID: {process['pid']} | "
            f"RAM: {process['memory_mb']:.2f} MB | "
            f"{process['recommendation']}"
        )

    # Generate safe recommendations.
    candidates = [
        process for process in processes
        if process["high_memory"] and not process["protected"]
    ]

    print("\n===== RECOVERY ANALYSIS =====")

    if candidates:
        print("High memory applications found:")

        for process in candidates:
            print(
                f"- {process['name']} "
                f"(PID: {process['pid']}, "
                f"RAM: {process['memory_mb']:.2f} MB)"
            )

    else:
        print("No unprotected high-memory applications found.")

    print("\nNo processes were terminated.")
    print("===== ANALYSIS COMPLETED =====")

    return {
        "total_processes": len(processes),
        "top_processes": processes[:10],
        "high_memory_candidates": candidates
    }


if __name__ == "__main__":
    analyze_processes()
