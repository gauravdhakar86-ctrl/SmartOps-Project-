

import json
from agent.service_recovery import get_service_details
from datetime import datetime
from pydantic import BaseModel, Field
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.database import (
    initialize_database,
    get_connection
)

from agent.process_analyzer import analyze_processes
from agent.intelligence_engine import run_intelligence


# =====================================
# SMARTOPS APPLICATION
# =====================================

app = FastAPI(
    title="SmartOps API",
    description="Intelligent Server Monitoring and Self-Healing Platform",
    version="1.3.0"
)


# =====================================
# CORS CONFIGURATION
# =====================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# =====================================
# HELPER FUNCTIONS
# =====================================

def parse_json_field(value, default=None):

    if default is None:
        default = {}

    if not value:
        return default

    try:
        return json.loads(value)

    except (json.JSONDecodeError, TypeError):
        return default


def serialize_incident(record):

    incident = dict(record)

    incident["metadata"] = parse_json_field(
        incident.get("metadata_json")
    )

    return incident


def serialize_rca(record):

    report = dict(record)

    report["evidence"] = parse_json_field(
        report.get("evidence_json")
    )

    return report


# =====================================
# DATABASE INITIALIZATION
# =====================================

@app.on_event("startup")
def startup():

    initialize_database()

    print("SmartOps database connected successfully!")
    print("SmartOps Intelligence Engine enabled!")
    print("SmartOps RCA API enabled!")


# =====================================
# 1. HOME API
# =====================================

@app.get("/")
def home():

    return {
        "project": "SmartOps",
        "message": "Welcome to SmartOps API",
        "status": "online",
        "version": "1.3.0"
    }


# =====================================
# 2. HEALTH API
# =====================================

@app.get("/health")
def health():

    connection = None

    try:

        connection = get_connection()
        connection.execute("SELECT 1")

        return {
            "status": "healthy",
            "service": "SmartOps Backend",
            "database": "connected",
            "intelligence_engine": "enabled",
            "rca_api": "enabled"
        }

    except Exception as error:

        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {str(error)}"
        )

    finally:

        if connection:
            connection.close()


# =====================================
# 3. LATEST SERVER METRICS
# =====================================

@app.get("/metrics")
def get_latest_metrics():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM server_metrics
            ORDER BY id DESC
            LIMIT 1
        """)

        record = cursor.fetchone()

        if record is None:

            return {
                "status": "waiting",
                "message": "No monitoring data available"
            }

        return dict(record)

    finally:

        connection.close()


# =====================================
# 4. MONITORING HISTORY
# =====================================

@app.get("/history")
def get_history(
    limit: int = Query(default=20, ge=1, le=500)
):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM server_metrics
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        records = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return {
            "total_records": len(records),
            "history": records
        }

    finally:

        connection.close()


# =====================================
# 5. SERVER ALERTS
# =====================================

@app.get("/alerts")
def get_alerts(
    limit: int = Query(default=20, ge=1, le=500),
    status: str = Query(default="ACTIVE")
):

    allowed_statuses = [
        "ACTIVE",
        "RESOLVED",
        "ALL"
    ]

    status = status.upper()

    if status not in allowed_statuses:

        raise HTTPException(
            status_code=400,
            detail="Status must be ACTIVE, RESOLVED, or ALL"
        )

    connection = get_connection()

    try:

        cursor = connection.cursor()

        if status == "ALL":

            cursor.execute("""
                SELECT *
                FROM alerts
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))

        else:

            cursor.execute("""
                SELECT *
                FROM alerts
                WHERE status = ?
                ORDER BY id DESC
                LIMIT ?
            """, (status, limit))

        records = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return {
            "total_alerts": len(records),
            "status_filter": status,
            "alerts": records
        }

    finally:

        connection.close()


# =====================================
# 6. SPECIFIC MONITORING RECORD
# =====================================

@app.get("/history/{record_id}")
def get_record(record_id: int):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM server_metrics
            WHERE id = ?
        """, (record_id,))

        record = cursor.fetchone()

        if record is None:

            raise HTTPException(
                status_code=404,
                detail="Monitoring record not found"
            )

        return dict(record)

    finally:

        connection.close()


# =====================================
# 7. API INFORMATION
# =====================================

@app.get("/api/info")
def api_info():

    return {
        "project": "SmartOps",
        "version": "1.3.0",
        "framework": "FastAPI",
        "database": "SQLite",
        "features": [
            "Server Monitoring",
            "CPU Monitoring",
            "RAM Monitoring",
            "Disk Monitoring",
            "Historical Metrics",
            "Alert Management",
            "Process Analysis",
            "RAM Recovery Recommendations",
            "Intelligent Resource Diagnosis",
            "Automated Recovery Recommendations",
            "Root Cause Analysis",
            "Incident Management",
            "RCA Report History"
        ]
    }


# =====================================
# 8. RAM RECOVERY ANALYSIS
# =====================================

@app.get("/recovery/analyze")
def recovery_analysis():

    try:

        result = analyze_processes()

        return {
            "status": "success",
            "message": "RAM analysis completed",
            "total_processes": result["total_processes"],
            "high_memory_candidates": result[
                "high_memory_candidates"
            ],
            "top_processes": result["top_processes"],
            "execution_performed": False,
            "note": "Analysis only. No process was terminated."
        }

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Recovery analysis failed: {str(error)}"
        )


# =====================================
# 9. SMARTOPS INTELLIGENCE ANALYSIS
# =====================================

@app.get("/intelligence/analyze")
def intelligence_analysis():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT cpu_usage, ram_usage, disk_usage
            FROM server_metrics
            ORDER BY id DESC
            LIMIT 1
        """)

        record = cursor.fetchone()

        if record is None:

            raise HTTPException(
                status_code=404,
                detail="No monitoring data available. Start monitoring first."
            )

        result = run_intelligence(
            cpu=float(record["cpu_usage"]),
            ram=float(record["ram_usage"]),
            disk=float(record["disk_usage"])
        )

        return {
            "status": "success",
            "message": "SmartOps intelligence analysis completed",
            "analysis": result
        }

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Intelligence analysis failed: {str(error)}"
        )

    finally:

        connection.close()


# =====================================
# 10. GET ALL INCIDENTS
# =====================================

@app.get("/incidents")
def get_incidents(
    limit: int = Query(default=50, ge=1, le=500),
    status: str = Query(default="ALL")
):

    allowed_statuses = ["OPEN", "RESOLVED", "ALL"]
    status = status.upper()

    if status not in allowed_statuses:

        raise HTTPException(
            status_code=400,
            detail="Status must be OPEN, RESOLVED, or ALL"
        )

    connection = get_connection()

    try:

        cursor = connection.cursor()

        if status == "ALL":

            cursor.execute("""
                SELECT *
                FROM incidents
                ORDER BY last_seen_at DESC
                LIMIT ?
            """, (limit,))

        else:

            cursor.execute("""
                SELECT *
                FROM incidents
                WHERE status = ?
                ORDER BY last_seen_at DESC
                LIMIT ?
            """, (status, limit))

        records = [
            serialize_incident(row)
            for row in cursor.fetchall()
        ]

        return {
            "total_incidents": len(records),
            "status_filter": status,
            "incidents": records
        }

    finally:

        connection.close()


# =====================================
# 11. GET SPECIFIC INCIDENT
# =====================================

@app.get("/incidents/{incident_id}")
def get_incident(incident_id: int):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM incidents
            WHERE id = ?
        """, (incident_id,))

        record = cursor.fetchone()

        if record is None:

            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        return {
            "status": "success",
            "incident": serialize_incident(record)
        }

    finally:

        connection.close()


# =====================================
# 12. GET RCA REPORTS FOR AN INCIDENT
# =====================================

@app.get("/incidents/{incident_id}/rca")
def get_incident_rca(
    incident_id: int,
    limit: int = Query(default=50, ge=1, le=500)
):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT id
            FROM incidents
            WHERE id = ?
        """, (incident_id,))

        incident = cursor.fetchone()

        if incident is None:

            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        cursor.execute("""
            SELECT *
            FROM root_cause_analysis
            WHERE incident_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (incident_id, limit))

        records = [
            serialize_rca(row)
            for row in cursor.fetchall()
        ]

        return {
            "incident_id": incident_id,
            "total_reports": len(records),
            "reports": records
        }

    finally:

        connection.close()


# =====================================
# 13. GET RECENT RCA REPORTS
# =====================================

@app.get("/rca/reports")
def get_rca_reports(
    limit: int = Query(default=50, ge=1, le=500),
    incident_id: int = Query(default=None, ge=1)
):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        if incident_id is not None:

            cursor.execute("""
                SELECT
                    r.*,
                    i.incident_key,
                    i.incident_type,
                    i.resource,
                    i.severity,
                    i.status AS incident_status,
                    i.summary AS incident_summary
                FROM root_cause_analysis r
                INNER JOIN incidents i
                    ON r.incident_id = i.id
                WHERE r.incident_id = ?
                ORDER BY r.id DESC
                LIMIT ?
            """, (incident_id, limit))

        else:

            cursor.execute("""
                SELECT
                    r.*,
                    i.incident_key,
                    i.incident_type,
                    i.resource,
                    i.severity,
                    i.status AS incident_status,
                    i.summary AS incident_summary
                FROM root_cause_analysis r
                INNER JOIN incidents i
                    ON r.incident_id = i.id
                ORDER BY r.id DESC
                LIMIT ?
            """, (limit,))

        records = [
            serialize_rca(row)
            for row in cursor.fetchall()
        ]

        return {
            "total_reports": len(records),
            "reports": records
        }

    finally:

        connection.close()

# =====================================================
# PHASE 3: RECOVERY APPROVAL WORKFLOW
# =====================================================

# Only these action types are accepted.
ALLOWED_RECOVERY_ACTIONS = {
    "SERVICE_RESTART",
    "DISK_CLEANUP",
    "RAM_RECOMMENDATION"
}


class RecoveryActionRequest(BaseModel):
    incident_id: int
    action_type: str
    description: str
    risk_level: str = "LOW"
    parameters: dict = Field(default_factory=dict)


class RecoveryApprovalRequest(BaseModel):
    approved_by: str


class RecoveryRejectionRequest(BaseModel):
    rejected_reason: str


def recovery_log(
    cursor,
    action_id,
    incident_id,
    event_type,
    outcome,
    message
):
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
        event_type,
        outcome,
        message,
        datetime.now().isoformat()
    ))


# =====================================================
# 14. CREATE RECOVERY ACTION
# =====================================================

@app.post("/recovery/actions")
def create_recovery_action(request: RecoveryActionRequest):

    action_type = request.action_type.upper()
    risk_level = request.risk_level.upper()

    if action_type not in ALLOWED_RECOVERY_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported recovery action type"
        )

    if risk_level not in ["LOW", "MEDIUM", "HIGH"]:
        raise HTTPException(
            status_code=400,
            detail="Risk level must be LOW, MEDIUM, or HIGH"
        )

    if not request.description.strip():
        raise HTTPException(
            status_code=400,
            detail="Description cannot be empty"
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT id FROM incidents WHERE id = ?",
            (request.incident_id,)
        )

        incident = cursor.fetchone()

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        now = datetime.now().isoformat()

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
            VALUES (?, ?, ?, ?, 'PENDING_APPROVAL', 1, ?, ?, ?)
        """, (
            request.incident_id,
            action_type,
            request.description.strip(),
            risk_level,
            now,
            now,
            json.dumps(request.parameters)
        ))

        action_id = cursor.lastrowid

        recovery_log(
            cursor,
            action_id,
            request.incident_id,
            "ACTION_CREATED",
            "PENDING_APPROVAL",
            "Recovery action created. Approval is required."
        )

        connection.commit()

        return {
            "status": "success",
            "message": "Recovery action submitted for approval",
            "action_id": action_id,
            "action_status": "PENDING_APPROVAL",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Could not create recovery action: {str(error)}"
        )

    finally:
        connection.close()


# =====================================================
# 15. GET RECOVERY ACTIONS
# =====================================================

@app.get("/recovery/actions")
def get_recovery_actions(
    limit: int = Query(default=50, ge=1, le=500),
    status: str = Query(default="ALL")
):

    allowed_statuses = [
        "ALL",
        "PENDING_APPROVAL",
        "APPROVED",
        "REJECTED",
        "COMPLETED",
        "FAILED"
    ]

    status = status.upper()

    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid recovery action status"
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if status == "ALL":
            cursor.execute("""
                SELECT *
                FROM recovery_actions
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))
        else:
            cursor.execute("""
                SELECT *
                FROM recovery_actions
                WHERE status = ?
                ORDER BY id DESC
                LIMIT ?
            """, (status, limit))

        actions = []

        for row in cursor.fetchall():
            action = dict(row)

            try:
                action["parameters"] = json.loads(
                    action.get("parameters_json") or "{}"
                )
            except (json.JSONDecodeError, TypeError):
                action["parameters"] = {}

            actions.append(action)

        return {
            "total_actions": len(actions),
            "status_filter": status,
            "actions": actions
        }

    finally:
        connection.close()


# =====================================================
# 16. APPROVE RECOVERY ACTION
# =====================================================

@app.post("/recovery/actions/{action_id}/approve")
def approve_recovery_action(
    action_id: int,
    request: RecoveryApprovalRequest
):

    if not request.approved_by.strip():
        raise HTTPException(
            status_code=400,
            detail="Approver name cannot be empty"
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            UPDATE recovery_actions
            SET
                status = 'APPROVED',
                approved_by = ?,
                approved_at = ?,
                updated_at = ?
            WHERE id = ?
            AND status = 'PENDING_APPROVAL'
            AND approval_required = 1
        """, (
            request.approved_by.strip(),
            now,
            now,
            action_id
        ))

        if cursor.rowcount == 0:

            cursor.execute("""
                SELECT status
                FROM recovery_actions
                WHERE id = ?
            """, (action_id,))

            existing = cursor.fetchone()

            if existing is None:
                raise HTTPException(
                    status_code=404,
                    detail="Recovery action not found"
                )

            raise HTTPException(
                status_code=409,
                detail=f"Action cannot be approved. Current status: {existing['status']}"
            )

        cursor.execute("""
            SELECT incident_id
            FROM recovery_actions
            WHERE id = ?
        """, (action_id,))

        action = cursor.fetchone()

        recovery_log(
            cursor,
            action_id,
            action["incident_id"],
            "APPROVAL",
            "APPROVED",
            f"Recovery action approved by {request.approved_by.strip()}."
        )

        connection.commit()

        return {
            "status": "success",
            "action_id": action_id,
            "action_status": "APPROVED",
            "message": "Approval recorded. No recovery action has been executed.",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Approval failed: {str(error)}"
        )

    finally:
        connection.close()


# =====================================================
# 17. REJECT RECOVERY ACTION
# =====================================================

@app.post("/recovery/actions/{action_id}/reject")
def reject_recovery_action(
    action_id: int,
    request: RecoveryRejectionRequest
):

    if not request.rejected_reason.strip():
        raise HTTPException(
            status_code=400,
            detail="Rejection reason cannot be empty"
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            UPDATE recovery_actions
            SET
                status = 'REJECTED',
                rejected_reason = ?,
                updated_at = ?
            WHERE id = ?
            AND status = 'PENDING_APPROVAL'
        """, (
            request.rejected_reason.strip(),
            now,
            action_id
        ))

        if cursor.rowcount == 0:

            cursor.execute("""
                SELECT status
                FROM recovery_actions
                WHERE id = ?
            """, (action_id,))

            existing = cursor.fetchone()

            if existing is None:
                raise HTTPException(
                    status_code=404,
                    detail="Recovery action not found"
                )

            raise HTTPException(
                status_code=409,
                detail=f"Action cannot be rejected. Current status: {existing['status']}"
            )

        cursor.execute("""
            SELECT incident_id
            FROM recovery_actions
            WHERE id = ?
        """, (action_id,))

        action = cursor.fetchone()

        recovery_log(
            cursor,
            action_id,
            action["incident_id"],
            "REJECTION",
            "REJECTED",
            request.rejected_reason.strip()
        )

        connection.commit()

        return {
            "status": "success",
            "action_id": action_id,
            "action_status": "REJECTED",
            "message": "Recovery action rejected. Nothing was executed.",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Rejection failed: {str(error)}"
        )

    finally:
        connection.close()


# =====================================================
# 18. GET RECOVERY AUDIT LOGS
# =====================================================

@app.get("/recovery/logs")
def get_recovery_logs(
    limit: int = Query(default=100, ge=1, le=500),
    action_id: int = Query(default=None, ge=1)
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if action_id is not None:

            cursor.execute("""
                SELECT *
                FROM recovery_logs
                WHERE action_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (action_id, limit))

        else:

            cursor.execute("""
                SELECT *
                FROM recovery_logs
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))

        logs = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return {
            "total_logs": len(logs),
            "logs": logs
        }

    finally:
        connection.close()


# =====================================
# APPLICATION READY
# =====================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "backend.api:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )

@app.get("/recovery/services/{service_name}")
def analyze_service_for_recovery(service_name: str):
    """
    Analyze a Windows service before considering recovery.
    This endpoint only reads service information.
    It never restarts or stops a service.
    """
    result = get_service_details(service_name)

    if result.get("status") == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=result.get("message"))

    if result.get("status") == "ERROR":
        raise HTTPException(status_code=500, detail=result.get("message"))

    return result
