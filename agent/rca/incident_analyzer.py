

from statistics import mean


# ==========================================
# SMARTOPS RCA - INCIDENT ANALYZER
# ==========================================

THRESHOLDS = {
    "CPU": 80,
    "RAM": 80,
    "DISK": 90
}

PROCESS_MEMORY_THRESHOLD_MB = 500


# ==========================================
# 1. ANALYZE HISTORICAL METRICS
# ==========================================

def analyze_historical_trend(resource, history):

    column_map = {
        "CPU": "cpu_usage",
        "RAM": "ram_usage",
        "DISK": "disk_usage"
    }

    column = column_map[resource]

    values = []

    for record in history:

        value = record.get(column)

        if value is not None:
            values.append(float(value))

    if not values:

        return {
            "resource": resource,
            "samples": 0,
            "average": None,
            "persistent": False,
            "trend": "UNKNOWN",
            "warning_samples": 0,
            "observation": "No historical evidence available."
        }

    average = mean(values)

    warning_count = sum(
        1 for value in values
        if value >= THRESHOLDS[resource]
    )

    persistent = warning_count / len(values) >= 0.70

    # Historical records are newest first.
    newest = values[0]
    oldest = values[-1]

    if newest > oldest + 2:
        trend = "INCREASING"

    elif newest < oldest - 2:
        trend = "DECREASING"

    else:
        trend = "STABLE"

    return {
        "resource": resource,
        "samples": len(values),
        "average": round(average, 2),
        "persistent": persistent,
        "trend": trend,
        "warning_samples": warning_count,
        "observation": (
            f"{warning_count} of {len(values)} historical "
            f"samples crossed the {THRESHOLDS[resource]}% "
            f"warning threshold."
        )
    }


# ==========================================
# 2. ANALYZE PROCESS EVIDENCE
# ==========================================

def analyze_process_evidence(process_evidence):

    processes = process_evidence.get(
        "top_processes", []
    )

    candidates = []

    for process in processes:

        memory = float(
            process.get("memory_mb", 0)
        )

        protected = process.get(
            "protected", False
        )

        if protected:
            continue

        if memory >= PROCESS_MEMORY_THRESHOLD_MB:

            candidates.append({
                "pid": process.get("pid"),
                "name": process.get("name"),
                "memory_mb": memory,
                "observation": (
                    "Process exceeds the configured "
                    "memory review threshold."
                )
            })

    return {
        "total_observed": process_evidence.get(
            "total_processes_observed", 0
        ),
        "high_memory_candidates": candidates,
        "candidate_count": len(candidates)
    }


# ==========================================
# 3. IDENTIFY POSSIBLE ROOT CAUSES
# ==========================================

def identify_possible_causes(
    metrics,
    historical_analysis,
    process_analysis
):

    findings = []

    for resource in ["CPU", "RAM", "DISK"]:

        current_value = metrics.get(resource)

        if current_value is None:
            continue

        current_value = float(current_value)

        if current_value < THRESHOLDS[resource]:
            continue

        history = historical_analysis[resource]

        # ----------------------------------
        # RAM ANALYSIS
        # ----------------------------------

        if resource == "RAM":

            candidates = process_analysis[
                "high_memory_candidates"
            ]

            if candidates:

                candidate_names = [
                    f"{process['name']} "
                    f"(PID {process['pid']}, "
                    f"{process['memory_mb']} MB)"
                    for process in candidates
                ]

                evidence = [
                    f"Current RAM usage: {current_value}%",
                    *[
                        f"Possible contributor: {name}"
                        for name in candidate_names
                    ]
                ]

                if history["persistent"]:
                    evidence.append(history["observation"])

                findings.append({
                    "resource": "RAM",

                    "probable_cause": (
                        "One or more high-memory applications "
                        "may be contributing to RAM pressure."
                    ),

                    "explanation": (
                        f"Current RAM utilization is {current_value}%. "
                        f"{len(candidates)} unprotected process(es) "
                        "exceed the configured memory review threshold. "
                        "These processes are possible contributors, "
                        "but their memory usage alone does not establish "
                        "the cause of system-wide RAM pressure."
                    ),

                    "evidence": evidence,

                    "confidence": "MEDIUM",

                    "limitations": [
                        "Process memory usage alone does not prove causation.",
                        "Process memory growth over time has not been established.",
                        "Other operating-system memory consumers may contribute."
                    ],

                    "recommendations": [
                        "Review the listed applications.",
                        "Inspect their memory usage over time.",
                        "Check application workload and memory trends.",
                        "Do not terminate processes automatically."
                    ]
                })

            elif history["persistent"]:

                findings.append({
                    "resource": "RAM",

                    "probable_cause": (
                        "Persistent system-wide memory pressure."
                    ),

                    "explanation": (
                        f"Current RAM usage is {current_value}%. "
                        "Historical measurements show repeated high "
                        "RAM utilization. This supports persistent "
                        "memory pressure, but does not identify a "
                        "specific responsible application."
                    ),

                    "evidence": [
                        f"Current RAM usage: {current_value}%",
                        history["observation"],
                        f"Historical average: {history['average']}%"
                    ],

                    "confidence": "MEDIUM",

                    "limitations": [
                        "No individual process has been confirmed as the cause.",
                        "Historical samples are limited to the collected records.",
                        "System-wide memory allocation details are not available."
                    ],

                    "recommendations": [
                        "Collect additional process-level evidence.",
                        "Review running applications.",
                        "Continue monitoring RAM usage."
                    ]
                })

            else:

                findings.append({
                    "resource": "RAM",

                    "probable_cause": (
                        "High RAM usage with insufficient "
                        "evidence to identify its cause."
                    ),

                    "explanation": (
                        f"Current RAM usage is {current_value}%, "
                        "but available process and historical evidence "
                        "is insufficient to identify a specific cause."
                    ),

                    "evidence": [
                        f"Current RAM usage: {current_value}%"
                    ],

                    "confidence": "LOW",

                    "limitations": [
                        "Available evidence is insufficient to identify a specific cause."
                    ],

                    "recommendations": [
                        "Collect more historical metrics.",
                        "Review memory-consuming applications.",
                        "Continue monitoring RAM usage."
                    ]
                })

        # ----------------------------------
        # CPU ANALYSIS
        # ----------------------------------

        elif resource == "CPU":

            findings.append({
                "resource": "CPU",

                "probable_cause": (
                    "High CPU utilization detected."
                ),

                "explanation": (
                    f"Current CPU utilization is {current_value}%. "
                    "The threshold has been crossed. Additional "
                    "process-level CPU evidence is required to "
                    "identify the responsible workload."
                ),

                "evidence": [
                    f"Current CPU usage: {current_value}%",
                    history["observation"]
                ],

                "confidence": "LOW",

                "limitations": [
                    "CPU-intensive process evidence is not available.",
                    "The responsible workload has not been identified."
                ],

                "recommendations": [
                    "Inspect CPU-intensive processes.",
                    "Review running workloads.",
                    "Continue monitoring CPU usage."
                ]
            })

        # ----------------------------------
        # DISK ANALYSIS
        # ----------------------------------

        elif resource == "DISK":

            findings.append({
                "resource": "DISK",

                "probable_cause": (
                    "High disk utilization detected."
                ),

                "explanation": (
                    f"Current disk utilization is {current_value}%. "
                    "The configured warning threshold has been crossed. "
                    "File and directory-level investigation is needed "
                    "to identify what is consuming storage."
                ),

                "evidence": [
                    f"Current disk usage: {current_value}%"
                ],

                "confidence": "LOW",

                "limitations": [
                    "File and directory-level evidence has not been collected.",
                    "No specific storage consumer has been identified."
                ],

                "recommendations": [
                    "Inspect large files and directories.",
                    "Review storage usage before cleanup.",
                    "Do not delete files automatically."
                ]
            })

    return findings


# ==========================================
# 4. MAIN INCIDENT ANALYSIS
# ==========================================

def analyze_incident(evidence):

    print("\n========== SMARTOPS INCIDENT ANALYZER ==========")

    metrics_data = evidence.get(
        "server_metrics", {}
    )

    historical_records = evidence.get(
        "historical_metrics", []
    )

    process_evidence = evidence.get(
        "process_evidence", {}
    )

    metrics = {
        "CPU": metrics_data.get(
            "cpu", {}
        ).get("usage_percent"),

        "RAM": metrics_data.get(
            "ram", {}
        ).get("usage_percent"),

        "DISK": metrics_data.get(
            "disk", {}
        ).get("usage_percent")
    }

    historical_analysis = {}

    for resource in ["CPU", "RAM", "DISK"]:

        historical_analysis[resource] = (
            analyze_historical_trend(
                resource,
                historical_records
            )
        )

    process_analysis = analyze_process_evidence(
        process_evidence
    )

    findings = identify_possible_causes(
        metrics,
        historical_analysis,
        process_analysis
    )

    report = {
        "engine": "SmartOps Incident Analyzer",

        "analysis_status": (
            "INCIDENTS_FOUND"
            if findings
            else "NO_THRESHOLD_VIOLATIONS"
        ),

        "metrics": metrics,
        "historical_analysis": historical_analysis,
        "process_analysis": process_analysis,
        "findings": findings,

        "execution_performed": False,
        "recovery_performed": False
    }

    print("\nCurrent Metrics:")

    for resource, value in metrics.items():
        print(f"{resource}: {value}%")

    print("\nHistorical Analysis:")

    for resource, result in historical_analysis.items():

        print(
            resource,
            "| Average:", result["average"],
            "| Trend:", result["trend"],
            "| Persistent:", result["persistent"]
        )

    print("\nPossible Root Causes:")

    if findings:

        for index, finding in enumerate(findings, start=1):

            print(f"\n{index}. {finding['resource']}")
            print("Cause:", finding["probable_cause"])
            print("Explanation:", finding["explanation"])
            print("Confidence:", finding["confidence"])

            print("Evidence:")

            for item in finding["evidence"]:
                print("-", item)

            print("Limitations:")

            for limitation in finding["limitations"]:
                print("-", limitation)

            print("Recommendations:")

            for recommendation in finding["recommendations"]:
                print("-", recommendation)

    else:
        print("No resource threshold violations detected.")

    print("\nNo recovery action executed.")
    print("========== INCIDENT ANALYSIS COMPLETED ==========")

    return report


# ==========================================
# 5. MANUAL TEST
# ==========================================

if __name__ == "__main__":

    from agent.rca.evidence_collector import (
        collect_all_evidence
    )

    print("Starting SmartOps Incident Analysis...")

    collected_evidence = collect_all_evidence()

    result = analyze_incident(
        collected_evidence
    )

    print("\n===== FINAL ANALYSIS SUMMARY =====")
    print("Status:", result["analysis_status"])
    print("Findings:", len(result["findings"]))
    print("Recovery performed:", result["recovery_performed"])

    print("\nIncident Analyzer test completed.")
