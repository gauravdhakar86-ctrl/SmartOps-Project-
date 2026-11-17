
import json
from agent.process_analyzer import analyze_processes
from backend.database import get_connection, current_time

from agent.rca.evidence_collector import collect_all_evidence
from agent.rca.incident_analyzer import analyze_incident


# ==========================================
# SMARTOPS ROOT CAUSE ANALYSIS ENGINE
# ==========================================

THRESHOLDS = {
    "CPU": {"warning": 80, "critical": 95},
    "RAM": {"warning": 80, "critical": 95},
    "DISK": {"warning": 90, "critical": 98}
}

# Qualitative confidence scores.
# These are NOT calibrated probabilities.
CONFIDENCE_SCORES = {
    "LOW": 0.25,
    "MEDIUM": 0.50,
    "HIGH": 0.75
}


def get_severity(resource, value):

    limits = THRESHOLDS.get(resource)

    if limits is None:
        return None

    if value >= limits["critical"]:
        return "CRITICAL"

    if value >= limits["warning"]:
        return "WARNING"

    return None


def get_confidence_score(confidence):

    confidence = str(confidence).upper()

    return CONFIDENCE_SCORES.get(confidence, 0.25)


# ==========================================
# 1. CREATE OR UPDATE INCIDENT
# ==========================================

def create_or_update_incident(resource, severity, finding):

    incident_key = f"RESOURCE_{resource}"
    timestamp = current_time()

    summary = finding["probable_cause"]

    metadata = {
        "source": "SmartOps RCA Engine",
        "confidence": finding.get("confidence", "LOW"),
        "evidence": finding.get("evidence", [])
    }

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id, status
            FROM incidents
            WHERE incident_key = ?
            LIMIT 1
            """,
            (incident_key,)
        )

        existing = cursor.fetchone()

        if existing:

            incident_id = existing["id"]

            if existing["status"] == "RESOLVED":

                cursor.execute(
                    """
                    UPDATE incidents
                    SET incident_type = ?,
                        severity = ?,
                        status = 'OPEN',
                        summary = ?,
                        first_seen_at = ?,
                        last_seen_at = ?,
                        resolved_at = NULL,
                        metadata_json = ?
                    WHERE id = ?
                    """,
                    (
                        "RESOURCE_THRESHOLD",
                        severity,
                        summary,
                        timestamp,
                        timestamp,
                        json.dumps(metadata),
                        incident_id
                    )
                )

            else:

                cursor.execute(
                    """
                    UPDATE incidents
                    SET severity = ?,
                        summary = ?,
                        last_seen_at = ?,
                        metadata_json = ?
                    WHERE id = ?
                    """,
                    (
                        severity,
                        summary,
                        timestamp,
                        json.dumps(metadata),
                        incident_id
                    )
                )

        else:

            cursor.execute(
                """
                INSERT INTO incidents (
                    incident_key,
                    incident_type,
                    resource,
                    severity,
                    status,
                    summary,
                    first_seen_at,
                    last_seen_at,
                    resolved_at,
                    metadata_json
                )
                VALUES (?, ?, ?, ?, 'OPEN', ?, ?, ?, NULL, ?)
                """,
                (
                    incident_key,
                    "RESOURCE_THRESHOLD",
                    resource,
                    severity,
                    summary,
                    timestamp,
                    timestamp,
                    json.dumps(metadata)
                )
            )

            incident_id = cursor.lastrowid

        connection.commit()

        return incident_id

    finally:
        connection.close()


# ==========================================
# 2. SAVE ROOT CAUSE ANALYSIS
# ==========================================

def save_rca(incident_id, finding):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        confidence_score = get_confidence_score(
            finding.get("confidence", "LOW")
        )

        # Explanation and limitations are separate fields.
        explanation = finding.get("explanation")

        if not explanation:
            explanation = (
                "The analyzer has not provided a separate explanation. "
                "Refer to the probable cause and supporting evidence."
            )

        evidence_data = {
            "evidence": finding.get("evidence", []),
            "recommendations": finding.get("recommendations", []),
            "limitations": finding.get("limitations", []),
            "confidence_label": finding.get("confidence", "LOW"),
            "confidence_score_note": (
                "Qualitative normalized score, not a calibrated probability."
            )
        }

        cursor.execute(
            """
            INSERT INTO root_cause_analysis (
                incident_id,
                probable_cause,
                explanation,
                confidence,
                evidence_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                finding["probable_cause"],
                explanation,
                confidence_score,
                json.dumps(evidence_data),
                current_time()
            )
        )

        rca_id = cursor.lastrowid

        connection.commit()

        return rca_id

    finally:
        connection.close()

# ==========================================
# 3. RAM RECOVERY RECOMMENDATION ENGINE
# ==========================================

def create_ram_recovery_recommendations(incident_id):

    print("\n===== RAM RECOVERY RECOMMENDATION ENGINE =====")

    # Step 1: Analyze running processes
    analysis = analyze_processes()

    candidates = analysis.get(
        "high_memory_candidates", []
    )

    if not candidates:

        print("No high-memory candidates found.")

        return {
            "status": "NO_CANDIDATES",
            "created": 0,
            "skipped": 0
        }

    connection = get_connection()

    created_count = 0
    skipped_count = 0

    try:

        cursor = connection.cursor()

        for process in candidates:

            process_name = process.get("name", "Unknown")
            process_pid = process.get("pid")
            memory_mb = process.get("memory_mb", 0)

            # Safety validation
            if process.get("protected", True):
                print(
                    f"[SKIPPED] Protected process: {process_name}"
                )
                skipped_count += 1
                continue

            if process.get("action_allowed", False):
                print(
                    f"[SKIPPED] Unexpected action permission: {process_name}"
                )
                skipped_count += 1
                continue

            # Step 2: Check existing recommendations
            cursor.execute("""
                SELECT id, status, parameters_json
                FROM recovery_actions
                WHERE incident_id = ?
                AND action_type = 'RAM_RECOMMENDATION'
                AND status IN (
                    'PENDING_APPROVAL',
                    'APPROVED',
                    'COMPLETED'
                )
            """, (incident_id,))

            existing_actions = cursor.fetchall()

            duplicate = False

            for existing in existing_actions:

                try:
                    parameters = json.loads(
                        existing["parameters_json"] or "{}"
                    )
                except (json.JSONDecodeError, TypeError):
                    parameters = {}

                existing_name = str(
                    parameters.get("process_name", "")
                ).lower()

                current_name = process_name.lower()

                # Match by process name to avoid creating
                # duplicate recommendations for the same app.
                if existing_name == current_name:

                    duplicate = True

                    print(
                        f"[DUPLICATE PREVENTED] "
                        f"{process_name} already has "
                        f"action #{existing['id']} "
                        f"({existing['status']})."
                    )

                    break

            if duplicate:

                skipped_count += 1
                continue

            # Step 3: Create recommendation
            description = (
                f"Review {process_name}, PID {process_pid}, "
                f"which is currently using {memory_mb} MB RAM. "
                f"Inspect its workload and memory usage before "
                f"taking any manual action."
            )

            parameters = {
                "process_name": process_name,
                "pid": process_pid,
                "memory_mb": memory_mb,
                "execution_mode": "ANALYSIS_ONLY",
                "termination_allowed": False,
                "automatic_recovery": False
            }

            timestamp = current_time()

            cursor.execute("""
                INSERT INTO recovery_actions (
                    incident_id,
                    action_type,
                    description,
                    risk_level,
                    status,
                    approval_required,
                    created_at,
                    updated_at,
                    parameters_json
                )
                VALUES (
                    ?, 
                    'RAM_RECOMMENDATION',
                    ?,
                    'LOW',
                    'PENDING_APPROVAL',
                    1,
                    ?,
                    ?,
                    ?
                )
            """, (
                incident_id,
                description,
                timestamp,
                timestamp,
                json.dumps(parameters)
            ))

            action_id = cursor.lastrowid

            # Step 4: Save audit log
            cursor.execute("""
                INSERT INTO recovery_logs (
                    action_id,
                    incident_id,
                    event_type,
                    outcome,
                    message,
                    before_metrics_json,
                    after_metrics_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, '{}', '{}', ?)
            """, (
                action_id,
                incident_id,
                "RECOMMENDATION_CREATED",
                "PENDING_APPROVAL",
                f"RAM recommendation created for {process_name}. "
                f"No process was terminated.",
                timestamp
            ))

            created_count += 1

            print(
                f"[RECOMMENDATION CREATED] "
                f"Action ID: {action_id} | "
                f"Process: {process_name} | "
                f"RAM: {memory_mb} MB"
            )

        connection.commit()

        print("\n===== RECOMMENDATION SUMMARY =====")
        print("Created:", created_count)
        print("Skipped:", skipped_count)
        print("Process termination: DISABLED")
        print("Execution performed: NO")

        return {
            "status": "SUCCESS",
            "created": created_count,
            "skipped": skipped_count,
            "execution_performed": False
        }

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()

# ==========================================
# 3. RUN COMPLETE RCA WORKFLOW
# ==========================================

def run_rca_engine():

    print("\n")
    print("=" * 50)
    print("       SMARTOPS ROOT CAUSE ANALYSIS")
    print("=" * 50)

    # Step 1: Collect evidence
    evidence = collect_all_evidence()

    if any(
        status != "SUCCESS"
        for status in evidence["collection_status"].values()
    ):

        print("\nEvidence collection incomplete.")
        print("RCA report will not be saved.")

        return {
            "status": "EVIDENCE_COLLECTION_FAILED",
            "reports": []
        }

    # Step 2: Analyze incident
    analysis = analyze_incident(evidence)

    metrics_data = evidence["server_metrics"]

    metrics = {
        "CPU": metrics_data["cpu"]["usage_percent"],
        "RAM": metrics_data["ram"]["usage_percent"],
        "DISK": metrics_data["disk"]["usage_percent"]
    }

    reports = []

    # Step 3: Save incidents and RCA reports
    for finding in analysis["findings"]:

        resource = finding["resource"]

        severity = get_severity(
            resource,
            metrics[resource]
        )

        if severity is None:
            continue

        incident_id = create_or_update_incident(
            resource,
            severity,
            finding
        )

        rca_id = save_rca(
            incident_id,
            finding
        )

        # Generate RAM recovery recommendations
        # only when a RAM incident is detected.

        recovery_result = None

        if resource == "RAM":

            recovery_result = (
                create_ram_recovery_recommendations(
                    incident_id
                )
            )
        report = {
            "incident_id": incident_id,
            "rca_id": rca_id,
            "resource": resource,
            "severity": severity,
            "recovery_recommendations": recovery_result,
            "probable_cause": finding["probable_cause"],
            "explanation": finding.get("explanation"),
            "confidence": finding.get("confidence", "LOW"),
            "evidence": finding.get("evidence", []),
            "limitations": finding.get("limitations", []),
            "recommendations": finding.get("recommendations", [])
        }

        reports.append(report)

        print("\n===== RCA REPORT SAVED =====")
        print("Incident ID:", incident_id)
        print("RCA ID:", rca_id)
        print("Resource:", resource)
        print("Severity:", severity)
        print("Probable Cause:", finding["probable_cause"])
        print("Confidence:", finding.get("confidence", "LOW"))

    print("\n===== RCA ENGINE SUMMARY =====")
    print("Reports generated:", len(reports))
    print("Database storage: COMPLETED")
    print("Recovery executed: NO")
    print("Process termination: DISABLED")

    return {
        "status": "SUCCESS",
        "reports": reports
    }


# ==========================================
# 4. MANUAL TEST
# ==========================================

if __name__ == "__main__":

    result = run_rca_engine()

    print("\nFinal Status:", result["status"])
