

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict, field_validator
from fastapi import FastAPI, Query, HTTPException, Path, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from pwdlib import PasswordHash
from agent.service_recovery import get_service_details
from fastapi.middleware.cors import CORSMiddleware

from backend.database import (
    initialize_database,
    get_connection,
    get_user_by_username,
    get_user_by_id,
    update_user_login_success,
    record_login_failure_with_lockout,
    log_auth_event
)

import psutil

from agent.process_analyzer import (
    analyze_processes,
    is_protected_process,
    normalize_process_name,
)
from agent.intelligence_engine import run_intelligence


logger = logging.getLogger(__name__)


# =====================================
# PHASE 3: AUTHENTICATION / RBAC
# =====================================

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "smartops"
JWT_AUDIENCE = "smartops-api"
ACCESS_TOKEN_MINUTES = 30
MAX_FAILED_LOGINS = 5
ACCOUNT_LOCK_MINUTES = 15

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("SmartOps-dummy-password-never-used")
bearer_scheme = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=1, max_length=256)


def get_jwt_secret() -> str:
    secret = os.getenv("SMARTOPS_JWT_SECRET")
    if not secret or len(secret.encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="Authentication is not configured. Set SMARTOPS_JWT_SECRET.")
    return secret


def create_access_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["username"], "uid": user["id"], "role": user["role"],
        "type": "access", "iss": JWT_ISSUER, "aud": JWT_AUDIENCE,
        "iat": now, "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(
            credentials.credentials, get_jwt_secret(),
            algorithms=[JWT_ALGORITHM], audience=JWT_AUDIENCE, issuer=JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "uid", "role", "type"]}
        )
        if payload.get("type") != "access":
            raise jwt.InvalidTokenError("Invalid token type")
        user = get_user_by_id(payload.get("uid"))
        if (not user or not user.get("is_active")
                or user.get("username") != payload.get("sub")
                or user.get("role") != payload.get("role")):
            raise HTTPException(status_code=401, detail="Account inactive or token invalid",
                                headers={"WWW-Authenticate": "Bearer"})
        return user
    except HTTPException:
        raise
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Access token expired",
                            headers={"WWW-Authenticate": "Bearer"})
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid access token",
                            headers={"WWW-Authenticate": "Bearer"})


def require_roles(*allowed_roles):
    def role_dependency(current_user=Depends(get_current_user)):
        if current_user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return role_dependency


def request_metadata(request: Request):
    return {
        "source_ip": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent", "")[:500] or None
    }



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
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"]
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
# PHASE 3: LOGIN AND CURRENT USER
# =====================================

@app.post("/auth/login")
def login(request: Request, credentials: LoginRequest):
    username = credentials.username.strip()
    metadata = request_metadata(request)
    user = get_user_by_username(username)

    if user is None:
        try:
            password_hasher.verify(credentials.password, DUMMY_PASSWORD_HASH)
        except Exception:
            pass
        log_auth_event(username=username, event_type="LOGIN_FAILURE", success=False,
                       source_ip=metadata["source_ip"], user_agent=metadata["user_agent"],
                       details="Invalid credentials.")
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if not user.get("is_active"):
        log_auth_event(username=username, user_id=user["id"], event_type="LOGIN_FAILURE",
                       success=False, source_ip=metadata["source_ip"],
                       user_agent=metadata["user_agent"], details="Inactive account attempt.")
        raise HTTPException(status_code=401, detail="Invalid username or password")

    locked_until = user.get("locked_until")
    if locked_until:
        try:
            locked_until_dt = datetime.fromisoformat(locked_until)
            if locked_until_dt.tzinfo is None:
                locked_until_dt = locked_until_dt.astimezone()
            if locked_until_dt > datetime.now(timezone.utc):
                log_auth_event(username=username, user_id=user["id"],
                               event_type="LOGIN_FAILURE", success=False,
                               source_ip=metadata["source_ip"], user_agent=metadata["user_agent"],
                               details="Temporarily locked account attempt.")
                raise HTTPException(status_code=423, detail="Account temporarily locked")
        except ValueError:
            logger.warning("Invalid locked_until for user ID %s", user["id"])

    try:
        valid = password_hasher.verify(credentials.password, user["password_hash"])
    except Exception:
        logger.exception("Password hash verification failed for user ID %s", user["id"])
        valid = False

    if not valid:
        failed_count, account_locked = record_login_failure_with_lockout(
            user["id"],
            max_attempts=MAX_FAILED_LOGINS,
            lock_minutes=ACCOUNT_LOCK_MINUTES
        )

        event_type = "LOGIN_FAILURE"
        details = "Invalid credentials."

        if account_locked:
            event_type = "ACCOUNT_LOCKED"
            details = "Locked after repeated failed logins."
        log_auth_event(username=username, user_id=user["id"], event_type=event_type,
                       success=False, source_ip=metadata["source_ip"],
                       user_agent=metadata["user_agent"], details=details)
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if not update_user_login_success(user["id"]):
        raise HTTPException(status_code=401, detail="Account is inactive")

    log_auth_event(username=username, user_id=user["id"], event_type="LOGIN_SUCCESS",
                   success=True, source_ip=metadata["source_ip"],
                   user_agent=metadata["user_agent"], details="Login successful.")
    user = get_user_by_id(user["id"])
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_MINUTES * 60,
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]}
    }


@app.get("/auth/me", dependencies=[Depends(get_current_user)])
def authenticated_user(current_user=Depends(get_current_user)):
    return {
        "id": current_user["id"], "username": current_user["username"],
        "role": current_user["role"], "is_active": bool(current_user["is_active"])
    }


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

    except Exception:
        logger.exception("Health check database connection failed")
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )

    finally:

        if connection:
            connection.close()


# =====================================
# 3. LATEST SERVER METRICS
# =====================================

@app.get("/metrics", dependencies=[Depends(get_current_user)])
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

@app.get("/history", dependencies=[Depends(get_current_user)])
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

@app.get("/alerts", dependencies=[Depends(get_current_user)])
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

@app.get("/history/{record_id}", dependencies=[Depends(get_current_user)])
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

@app.get("/recovery/analyze", dependencies=[Depends(get_current_user)])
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

    except Exception:
        logger.exception("Recovery analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Recovery analysis could not be completed"
        )


# =====================================
# 9. SMARTOPS INTELLIGENCE ANALYSIS
# =====================================

@app.get("/intelligence/analyze", dependencies=[Depends(get_current_user)])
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

    except Exception:
        logger.exception("Intelligence analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Intelligence analysis could not be completed"
        )

    finally:

        connection.close()


# =====================================
# 10. GET ALL INCIDENTS
# =====================================

@app.get("/incidents", dependencies=[Depends(get_current_user)])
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

@app.get("/incidents/{incident_id}", dependencies=[Depends(get_current_user)])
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

@app.get("/incidents/{incident_id}/rca", dependencies=[Depends(get_current_user)])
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

@app.get("/rca/reports", dependencies=[Depends(get_current_user)])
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
# PHASE 3: SECURE, ANALYSIS-ONLY RECOVERY WORKFLOW
# =====================================================

# Only RAM recommendations are supported. Actual recovery execution
# is intentionally not implemented by this API.
ALLOWED_RECOVERY_ACTIONS = {"RAM_RECOMMENDATION"}


class RecoveryActionParameters(BaseModel):
    """Strict parameters for a non-executable RAM recommendation."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    process_name: str = Field(min_length=1, max_length=255)
    pid: int = Field(gt=0, strict=True)
    memory_mb: float = Field(gt=0, allow_inf_nan=False)

    execution_mode: Literal["ANALYSIS_ONLY"] = "ANALYSIS_ONLY"
    termination_allowed: Literal[False] = False
    automatic_recovery: Literal[False] = False

    @field_validator("process_name")
    @classmethod
    def validate_process_name(cls, value: str) -> str:
        if value.strip().casefold() in {
            "unknown", "none", "null", "string", "example", "process"
        }:
            raise ValueError("A real process name is required; placeholder values are not allowed")
        if is_protected_process(value):
            raise ValueError("Protected processes cannot be submitted for recovery")
        return value


    @field_validator("memory_mb", mode="before")
    @classmethod
    def validate_memory_value(cls, value):
        # Reject booleans and numeric strings rather than coercing them.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("memory_mb must be a numeric value")
        return value


class RecoveryActionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    incident_id: int = Field(gt=0, strict=True)
    action_type: Literal["RAM_RECOMMENDATION"]
    description: str = Field(min_length=10, max_length=1000)
    risk_level: Literal["LOW"] = "LOW"

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if value.casefold() in {"string", "test", "example", "description"}:
            raise ValueError("A meaningful recovery recommendation description is required")
        return value
    parameters: RecoveryActionParameters


class RecoveryApprovalRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    # This is currently a user-supplied label, NOT an authenticated identity.
    approved_by: str = Field(min_length=1, max_length=100)


class RecoveryRejectionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    rejected_reason: str = Field(min_length=1, max_length=1000)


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

@app.post("/recovery/actions", dependencies=[Depends(require_roles("ADMIN", "OPERATOR"))])
def create_recovery_action(request: RecoveryActionRequest):
    """Create a pending, analysis-only RAM recommendation."""

    action_type = request.action_type
    if action_type not in ALLOWED_RECOVERY_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported recovery action type"
        )

    parameters = request.parameters.model_dump(mode="json")

    # Verify the submitted PID against the process currently running on this host.
    # The API records a recommendation only; it never terminates or modifies a process.
    try:
        process = psutil.Process(parameters["pid"])
        with process.oneshot():
            if not process.is_running():
                raise HTTPException(status_code=409, detail="The submitted process is no longer running")

            actual_name = process.name()
            actual_memory_mb = process.memory_info().rss / (1024 * 1024)

        submitted_name = normalize_process_name(parameters["process_name"])
        verified_name = normalize_process_name(actual_name)

        if submitted_name != verified_name:
            raise HTTPException(
                status_code=409,
                detail="The submitted process name does not match the process running at that PID",
            )

        if is_protected_process(actual_name):
            raise HTTPException(
                status_code=403,
                detail="Protected processes cannot receive recovery recommendations",
            )

        if actual_memory_mb <= 0:
            raise HTTPException(
                status_code=409,
                detail="The process memory usage could not be verified",
            )

        # Trust server-observed process details, not client-supplied RAM values.
        parameters["process_name"] = actual_name
        parameters["memory_mb"] = round(actual_memory_mb, 2)

    except psutil.NoSuchProcess:
        raise HTTPException(status_code=404, detail="The submitted process PID does not exist")
    except psutil.AccessDenied:
        raise HTTPException(status_code=403, detail="Permission denied while verifying the submitted process")
    except psutil.ZombieProcess:
        raise HTTPException(status_code=409, detail="Zombie processes cannot receive recovery recommendations")

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Acquire the write reservation before checking and inserting.
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT id, resource, status
            FROM incidents
            WHERE id = ?
        """, (request.incident_id,))

        incident = cursor.fetchone()

        if incident is None:
            raise HTTPException(
                status_code=404,
                detail="Incident not found"
            )

        if str(incident["resource"]).upper() != "RAM":
            raise HTTPException(
                status_code=409,
                detail="RAM recommendations can only be linked to RAM incidents"
            )

        if str(incident["status"]).upper() != "OPEN":
            raise HTTPException(
                status_code=409,
                detail="Recovery recommendations require an open incident"
            )

        # Prevent duplicate recommendations for the same process and incident.
        cursor.execute("""
            SELECT id, status, parameters_json
            FROM recovery_actions
            WHERE incident_id = ?
              AND action_type = 'RAM_RECOMMENDATION'
              AND status IN ('PENDING_APPROVAL', 'APPROVED', 'COMPLETED')
        """, (request.incident_id,))

        for existing_action in cursor.fetchall():
            try:
                existing_parameters = json.loads(
                    existing_action["parameters_json"] or "{}"
                )
            except (json.JSONDecodeError, TypeError):
                existing_parameters = {}

            if not isinstance(existing_parameters, dict):
                existing_parameters = {}

            existing_name = existing_parameters.get("process_name", "")
            if (
                isinstance(existing_name, str)
                and existing_name.strip().casefold()
                == parameters["process_name"].casefold()
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "A recommendation for this process already exists "
                        f"(action ID {existing_action['id']}, "
                        f"status {existing_action['status']})"
                    )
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
            VALUES (?, ?, ?, 'LOW', 'PENDING_APPROVAL', 1, ?, ?, ?)
        """, (
            request.incident_id,
            action_type,
            request.description,
            now,
            now,
            json.dumps(parameters, allow_nan=False)
        ))

        action_id = cursor.lastrowid

        recovery_log(
            cursor,
            action_id,
            request.incident_id,
            "ACTION_CREATED",
            "PENDING_APPROVAL",
            "Analysis-only RAM recommendation created. No recovery was executed."
        )

        connection.commit()

        return {
            "status": "success",
            "message": "Analysis-only recommendation submitted for approval",
            "action_id": action_id,
            "action_status": "PENDING_APPROVAL",
            "execution_mode": "ANALYSIS_ONLY",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        logger.exception("Could not create recovery recommendation")
        raise HTTPException(
            status_code=500,
            detail="Could not create recovery recommendation"
        )

    finally:
        connection.close()


# =====================================================
# 15. GET RECOVERY ACTIONS
# =====================================================

@app.get("/recovery/actions", dependencies=[Depends(get_current_user)])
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
                parsed_parameters = json.loads(
                    action.get("parameters_json") or "{}"
                )
                action["parameters"] = (
                    parsed_parameters if isinstance(parsed_parameters, dict) else {}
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

@app.post("/recovery/actions/{action_id}/approve", dependencies=[Depends(require_roles("ADMIN"))])
def approve_recovery_action(
    action_id: int = Path(gt=0),
    current_user=Depends(require_roles("ADMIN"))
):
    """Record approval by the authenticated ADMIN only; never execute recovery."""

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
              AND action_type = 'RAM_RECOMMENDATION'
              AND status = 'PENDING_APPROVAL'
              AND approval_required = 1
        """, (
            current_user["username"],
            now,
            now,
            action_id
        ))

        if cursor.rowcount == 0:
            cursor.execute("""
                SELECT status, action_type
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
                detail=(
                    "Action cannot be approved. "
                    f"Current status: {existing['status']}"
                )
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
            (
                f"Approval recorded for authenticated ADMIN "
                f"'{current_user['username']}'. Identity verified by JWT. "
                f"No recovery action was executed."
            )
        )

        connection.commit()

        return {
            "status": "success",
            "action_id": action_id,
            "action_status": "APPROVED",
            "message": "Approval recorded for the authenticated ADMIN user; no recovery was executed.",
            "execution_mode": "ANALYSIS_ONLY",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        logger.exception("Recovery approval update failed")
        raise HTTPException(
            status_code=500,
            detail="Recovery approval could not be recorded"
        )

    finally:
        connection.close()


# =====================================================
# 17. REJECT RECOVERY ACTION
# =====================================================

@app.post("/recovery/actions/{action_id}/reject", dependencies=[Depends(require_roles("ADMIN"))])
def reject_recovery_action(
    action_id: int = Path(gt=0),
    request: RecoveryRejectionRequest = ...,
    current_user=Depends(require_roles("ADMIN"))
):
    """Record rejection only. No recovery operation is performed."""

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
              AND action_type = 'RAM_RECOMMENDATION'
              AND status = 'PENDING_APPROVAL'
              AND approval_required = 1
        """, (
            request.rejected_reason,
            now,
            action_id
        ))

        if cursor.rowcount == 0:
            cursor.execute("""
                SELECT status, action_type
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
                detail=(
                    "Action cannot be rejected. "
                    f"Current status: {existing['status']}"
                )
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
            request.rejected_reason
        )

        connection.commit()

        return {
            "status": "success",
            "action_id": action_id,
            "action_status": "REJECTED",
            "message": "Recommendation rejected. No recovery was executed.",
            "execution_performed": False
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception:
        connection.rollback()
        logger.exception("Recovery rejection update failed")
        raise HTTPException(
            status_code=500,
            detail="Recovery rejection could not be recorded"
        )

    finally:
        connection.close()


# =====================================================
# 18. GET RECOVERY AUDIT LOGS
# =====================================================

@app.get("/recovery/logs", dependencies=[Depends(get_current_user)])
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


# =====================================================
# READ-ONLY WINDOWS SERVICE ANALYSIS
# =====================================================

@app.get("/recovery/services/{service_name}", dependencies=[Depends(get_current_user)])
def analyze_service_for_recovery(
    service_name: str = Path(min_length=1, max_length=256)
):
    """
    Read-only Windows service analysis.
    This endpoint never starts, stops, or restarts a service.
    """

    result = get_service_details(service_name)

    if result.get("status") == "NOT_FOUND":
        raise HTTPException(
            status_code=404,
            detail="Windows service not found"
        )

    if result.get("status") == "ERROR":
        logger.error("Read-only service analysis failed for requested service")
        raise HTTPException(
            status_code=500,
            detail="Windows service analysis could not be completed"
        )

    return result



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
