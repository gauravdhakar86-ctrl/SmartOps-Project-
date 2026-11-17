
import os
import psutil

# =====================================================
# SMARTOPS PROCESS ANALYZER
# Safe RAM Analysis - No Process Termination
# =====================================================


# Processes SmartOps must never recommend for termination.
PROTECTED_PROCESSES = {
    # Core Windows processes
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

    # Windows security and system processes
    "secure system",
    "fontdrvhost.exe",
    "sihost.exe",
    "taskhostw.exe",
    "runtimebroker.exe",
    "audiodg.exe",
    "spoolsv.exe",
    "conhost.exe",
    "dllhost.exe",
    "ctfmon.exe",

    # SmartOps and Python processes
    "python.exe",
    "pythonw.exe",
    "uvicorn.exe",
}


# Applications above this RAM usage will be flagged.
HIGH_MEMORY_THRESHOLD_MB = 500

# Number of processes shown in the top-process list.
TOP_PROCESS_LIMIT = 10


# =====================================================
# NORMALIZE PROCESS NAME
# =====================================================

def normalize_process_name(name):

    if not name:
        return "unknown"

    return os.path.basename(name).strip().lower()


# =====================================================
# CHECK PROTECTED PROCESS
# =====================================================

def is_protected_process(name):

    normalized_name = normalize_process_name(name)

    return normalized_name in PROTECTED_PROCESSES


# =====================================================
# ANALYZE RUNNING PROCESSES
# =====================================================

def analyze_processes():

    print("\n===== SMARTOPS PROCESS ANALYZER =====")

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_info"]
    ):

        try:

            info = process.info

            pid = info.get("pid")
            name = info.get("name") or "Unknown"
            memory = info.get("memory_info")

            if memory is None:
                continue

            memory_mb = memory.rss / (1024 * 1024)

            protected = is_protected_process(name)

            high_memory = (
                memory_mb >= HIGH_MEMORY_THRESHOLD_MB
            )

            # Process classification
            if protected:

                recommendation = "PROTECTED - Do not terminate"

                classification = "PROTECTED"

            elif high_memory:

                recommendation = "REVIEW - High memory usage"

                classification = "HIGH_MEMORY"

            else:

                recommendation = "NORMAL"

                classification = "NORMAL"

            process_data = {

                "pid": pid,

                "name": name,

                "memory_mb": round(memory_mb, 2),

                "protected": protected,

                "high_memory": high_memory,

                "classification": classification,

                "recommendation": recommendation,

                # Safety controls
                "action_allowed": False,

                "termination_allowed": False,

                "automatic_recovery": False

            }

            processes.append(process_data)

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess,
            OSError
        ):

            continue

    # =================================================
    # SORT BY MEMORY USAGE
    # =================================================

    processes.sort(
        key=lambda process: process["memory_mb"],
        reverse=True
    )

    top_processes = processes[:TOP_PROCESS_LIMIT]

    print("\n===== TOP RAM CONSUMING PROCESSES =====\n")

    for index, process in enumerate(top_processes, start=1):

        print(
            f"{index}. {process['name']} | "
            f"PID: {process['pid']} | "
            f"RAM: {process['memory_mb']:.2f} MB | "
            f"{process['recommendation']}"
        )

    # =================================================
    # HIGH MEMORY CANDIDATES
    # =================================================

    candidates = [

        process for process in processes

        if (
            process["high_memory"]
            and not process["protected"]
        )

    ]

    print("\n===== RAM RECOVERY ANALYSIS =====")

    if candidates:

        print("\nHigh memory applications found:\n")

        for process in candidates:

            print(
                f"- {process['name']} "
                f"(PID: {process['pid']}, "
                f"RAM: {process['memory_mb']:.2f} MB)"
            )

            print("  Recommendation: Review application usage.")

    else:

        print(
            "\nNo unprotected high-memory applications found."
        )

    # =================================================
    # SAFETY SUMMARY
    # =================================================

    protected_count = sum(
        1 for process in processes
        if process["protected"]
    )

    print("\n===== SMARTOPS SAFETY STATUS =====")

    print(f"Total processes: {len(processes)}")

    print(f"Protected processes: {protected_count}")

    print(f"High-memory candidates: {len(candidates)}")

    print("Process termination: DISABLED")

    print("Automatic recovery: DISABLED")

    print("Execution performed: NO")

    print("\n===== ANALYSIS COMPLETED =====")

    return {

        "total_processes": len(processes),

        "top_processes": top_processes,

        "high_memory_candidates": candidates,

        "protected_processes": protected_count,

        "high_memory_threshold_mb": HIGH_MEMORY_THRESHOLD_MB,

        "execution_performed": False,

        "termination_allowed": False,

        "automatic_recovery": False

    }


# =====================================================
# DIRECT TEST
# =====================================================

if __name__ == "__main__":

    result = analyze_processes()

    print("\n===== FINAL RESULT =====")

    print("Total processes:", result["total_processes"])

    print(
        "High memory candidates:",
        len(result["high_memory_candidates"])
    )

    print(
        "Execution performed:",
        result["execution_performed"]
    )