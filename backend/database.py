
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


# =====================================
# DATABASE CONFIGURATION
# =====================================

DATABASE_PATH = Path(__file__).parent / "smartops.db"


def get_connection():

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    # Enable foreign key protection
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def current_time():

    return datetime.now(timezone.utc).isoformat()


# =====================================
# DATABASE INITIALIZATION
# =====================================

def initialize_database():

    connection = get_connection()

    try:

        # Acquire a write reservation before schema migrations.
        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

        # =====================================
        # EXISTING TABLE: SERVER METRICS
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS server_metrics (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                hostname TEXT,

                cpu_usage REAL,

                ram_usage REAL,

                disk_usage REAL,

                recorded_at TEXT
            )
        """)

        # =====================================
        # EXISTING TABLE: ALERTS
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                alert_type TEXT,

                message TEXT,

                severity TEXT,

                created_at TEXT
            )
        """)

        # Read the current alert schema before applying migrations.
        cursor.execute("PRAGMA table_info(alerts)")
        columns = {row["name"] for row in cursor.fetchall()}

        # Safely migrate existing database.
        if "status" not in columns:
            cursor.execute("""
                ALTER TABLE alerts
                ADD COLUMN status TEXT NOT NULL DEFAULT 'RESOLVED'
            """)
            columns.add("status")

        if "resolved_at" not in columns:
            cursor.execute("""
                ALTER TABLE alerts
                ADD COLUMN resolved_at TEXT
            """)
            columns.add("resolved_at")

        # =====================================
        # HOSTNAME-AWARE ALERT MIGRATION
        # =====================================

        if "hostname" not in columns:
            cursor.execute("""
                ALTER TABLE alerts
                ADD COLUMN hostname TEXT NOT NULL DEFAULT 'UNKNOWN'
            """)
            columns.add("hostname")
            print("[MIGRATION] Hostname column added successfully.")

        # =====================================
        # PREVENT DUPLICATE ACTIVE ALERTS
        # PER SERVER
        # =====================================

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_alerts_active_hostname_type
            ON alerts(hostname, alert_type)
            WHERE status = 'ACTIVE'
        """)

        print("[DATABASE] Hostname-aware alert protection enabled.")

        # =====================================
        # PHASE 2: INCIDENT MANAGEMENT
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                incident_key TEXT NOT NULL UNIQUE,

                incident_type TEXT NOT NULL,

                resource TEXT NOT NULL,

                severity TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'OPEN',

                summary TEXT NOT NULL,

                first_seen_at TEXT NOT NULL,

                last_seen_at TEXT NOT NULL,

                resolved_at TEXT,

                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_incidents_status
            ON incidents(status, severity)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_incidents_last_seen
            ON incidents(last_seen_at DESC)
        """)

        # =====================================
        # PHASE 2: ROOT CAUSE ANALYSIS
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS root_cause_analysis (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                incident_id INTEGER NOT NULL,

                probable_cause TEXT NOT NULL,

                explanation TEXT NOT NULL,

                confidence REAL NOT NULL DEFAULT 0,

                evidence_json TEXT NOT NULL DEFAULT '[]',

                created_at TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(id)
                    ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_rca_incident
            ON root_cause_analysis(incident_id, created_at DESC)
        """)

        # =====================================
        # PHASE 2: RECOVERY ACTIONS
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recovery_actions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                incident_id INTEGER NOT NULL,

                action_type TEXT NOT NULL,

                description TEXT NOT NULL,

                risk_level TEXT NOT NULL DEFAULT 'LOW',

                status TEXT NOT NULL DEFAULT 'PENDING_APPROVAL',

                approval_required INTEGER NOT NULL DEFAULT 1,

                approved_by TEXT,

                approved_at TEXT,

                rejected_reason TEXT,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL,

                parameters_json TEXT NOT NULL DEFAULT '{}',

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(id)
                    ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_recovery_actions_incident
            ON recovery_actions(incident_id, created_at DESC)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_recovery_actions_status
            ON recovery_actions(status)
        """)

        # =====================================
        # PHASE 2: RECOVERY AUDIT LOGS
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recovery_logs (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                action_id INTEGER NOT NULL,

                incident_id INTEGER NOT NULL,

                event_type TEXT NOT NULL,

                outcome TEXT NOT NULL,

                message TEXT NOT NULL,

                before_metrics_json TEXT NOT NULL DEFAULT '{}',

                after_metrics_json TEXT NOT NULL DEFAULT '{}',

                created_at TEXT NOT NULL,

                FOREIGN KEY (action_id)
                    REFERENCES recovery_actions(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(id)
                    ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_recovery_logs_action
            ON recovery_logs(action_id, created_at DESC)
        """)


        # =====================================
        # PHASE 3: USER AUTHENTICATION / RBAC
        # =====================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE
                    CHECK (
                        length(trim(username)) BETWEEN 3 AND 50
                        AND username NOT GLOB '*[^A-Za-z0-9_.-]*'
                    ),
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK (role IN ('ADMIN', 'OPERATOR', 'VIEWER')),
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),
                failed_login_attempts INTEGER NOT NULL DEFAULT 0
                    CHECK (failed_login_attempts >= 0),
                locked_until TEXT,
                last_login_at TEXT,
                password_changed_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_users_role_active
            ON users(role, is_active)
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS auth_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                event_type TEXT NOT NULL
                    CHECK (event_type IN (
                        'LOGIN_SUCCESS',
                        'LOGIN_FAILURE',
                        'LOGOUT',
                        'USER_CREATED',
                        'USER_DEACTIVATED',
                        'PASSWORD_CHANGED',
                        'ACCOUNT_LOCKED'
                    )),
                success INTEGER NOT NULL
                    CHECK (success IN (0, 1)),
                source_ip TEXT,
                user_agent TEXT,
                details TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE SET NULL
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_auth_audit_user_time
            ON auth_audit_logs(user_id, created_at DESC)
        """)

        # Save all database changes
        connection.commit()

        print("SmartOps database initialized successfully!")
        print("Persistent alert management enabled!")
        print("Phase 2 incident management enabled!")
        print("Root Cause Analysis tables ready!")
        print("Recovery management tables ready!")

    except Exception as error:

        connection.rollback()

        print("Database initialization failed:", error)

        raise

    finally:

        connection.close()


# =====================================
# SAVE SERVER METRICS
# =====================================

def save_metrics(hostname, cpu, ram, disk):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO server_metrics
            (
                hostname,
                cpu_usage,
                ram_usage,
                disk_usage,
                recorded_at
            )

            VALUES (?, ?, ?, ?, ?)
        """, (
            hostname,
            cpu,
            ram,
            disk,
            current_time()
        ))

        connection.commit()

        print("Server metrics saved successfully!")

    finally:

        connection.close()


# =====================================
# SAVE ALERT WITHOUT DUPLICATES
# =====================================

def save_alert(alert_type, message, severity="WARNING", hostname="UNKNOWN"):
    """
    Save one active alert per hostname and alert type.

    The partial unique index is the final database-level safeguard.
    BEGIN IMMEDIATE serializes SQLite writers during the duplicate check.
    """
    hostname = str(hostname).strip() if hostname is not None else "UNKNOWN"
    hostname = hostname or "UNKNOWN"

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Acquire the SQLite write reservation before checking duplicates.
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT id
            FROM alerts
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
            LIMIT 1
        """, (alert_type, hostname))

        if cursor.fetchone():
            connection.rollback()
            print(
                f"[DUPLICATE PREVENTED] "
                f"{hostname}: {alert_type} alert already exists."
            )
            return False

        cursor.execute("""
            INSERT INTO alerts (
                alert_type,
                message,
                severity,
                created_at,
                status,
                resolved_at,
                hostname
            )
            VALUES (?, ?, ?, ?, 'ACTIVE', NULL, ?)
        """, (
            alert_type,
            message,
            severity,
            current_time(),
            hostname
        ))

        connection.commit()
        print(f"[ALERT SAVED] {hostname}: {alert_type}")
        return True

    except sqlite3.IntegrityError as error:
        connection.rollback()

        # A concurrent request may have inserted the same active alert.
        # Treat that unique-index collision as a prevented duplicate.
        if "idx_alerts_active_hostname_type" in str(error) or "UNIQUE constraint failed: alerts.hostname, alerts.alert_type" in str(error):
            print(
                f"[DUPLICATE PREVENTED] "
                f"{hostname}: {alert_type} alert already exists."
            )
            return False

        raise

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# =====================================
# REFRESH ACTIVE ALERT
# =====================================

def refresh_active_alert(alert_type, hostname, message, new_severity):
    """Refresh an active alert and safely preserve its highest severity."""

    severity_levels = {
        "WARNING": 1,
        "CRITICAL": 2
    }

    if new_severity not in severity_levels:
        raise ValueError("Invalid alert severity.")

    hostname = str(hostname).strip() if hostname is not None else "UNKNOWN"
    hostname = hostname or "UNKNOWN"

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT id, severity
            FROM alerts
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
            ORDER BY id DESC
            LIMIT 1
        """, (alert_type, hostname))

        record = cursor.fetchone()

        if not record:
            connection.rollback()
            return False, False

        current_severity = record["severity"]

        if current_severity not in severity_levels:
            connection.rollback()
            print(
                f"[INVALID SEVERITY] {hostname}: "
                f"Unexpected stored severity: {current_severity!r}"
            )
            return False, False

        upgraded = (
            severity_levels[new_severity] >
            severity_levels[current_severity]
        )

        effective_severity = (
            new_severity if upgraded else current_severity
        )

        cursor.execute("""
            UPDATE alerts
            SET message = ?,
                severity = ?
            WHERE id = ?
              AND status = 'ACTIVE'
        """, (
            message,
            effective_severity,
            record["id"]
        ))

        updated = cursor.rowcount > 0
        connection.commit()

        if updated:
            print(
                f"[ALERT REFRESHED] {hostname}: "
                f"{alert_type}, {effective_severity}"
            )

        return updated, upgraded and updated

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# =====================================
# GET ACTIVE ALERT
# =====================================

def get_active_alert(alert_type, hostname="UNKNOWN"):
    hostname = str(hostname).strip() if hostname is not None else "UNKNOWN"
    hostname = hostname or "UNKNOWN"

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM alerts
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
            ORDER BY id DESC
            LIMIT 1
        """, (alert_type, hostname))

        record = cursor.fetchone()
        return dict(record) if record else None

    finally:
        connection.close()


# =====================================
# UPDATE ALERT SEVERITY
# =====================================

def update_alert_severity(alert_type, hostname, new_severity):
    """Upgrade an active alert without creating a duplicate."""

    severity_levels = {
        "WARNING": 1,
        "CRITICAL": 2
    }

    if new_severity not in severity_levels:
        raise ValueError("Invalid alert severity.")

    hostname = str(hostname).strip() if hostname is not None else "UNKNOWN"
    hostname = hostname or "UNKNOWN"

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Serialize the read-and-update operation.
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT severity
            FROM alerts
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
            ORDER BY id DESC
            LIMIT 1
        """, (alert_type, hostname))

        record = cursor.fetchone()

        if not record:
            connection.rollback()
            return False

        current_severity = record["severity"]

        # Reject unexpected database severity values.
        if current_severity not in severity_levels:
            connection.rollback()
            print(
                f"[INVALID SEVERITY] {hostname}: "
                f"Unexpected stored severity: {current_severity!r}"
            )
            return False

        # Never downgrade an active alert.
        if severity_levels[current_severity] >= severity_levels[new_severity]:
            connection.rollback()
            return False

        cursor.execute("""
            UPDATE alerts
            SET severity = ?
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
        """, (new_severity, alert_type, hostname))

        updated_count = cursor.rowcount
        connection.commit()

        if updated_count > 0:
            print(
                f"[SEVERITY UPGRADED] {hostname}: "
                f"{current_severity} -> {new_severity}"
            )

        return updated_count > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# =====================================
# GET ALL ACTIVE ALERTS
# =====================================

def get_active_alerts():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM alerts
            WHERE status = 'ACTIVE'
            ORDER BY id DESC
        """)

        records = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return records

    finally:

        connection.close()


# =====================================
# RESOLVE ACTIVE ALERT
# =====================================

def resolve_alert(alert_type, hostname="UNKNOWN"):
    hostname = str(hostname).strip() if hostname is not None else "UNKNOWN"
    hostname = hostname or "UNKNOWN"

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE alerts
            SET
                status = 'RESOLVED',
                resolved_at = ?
            WHERE alert_type = ?
              AND hostname = ?
              AND status = 'ACTIVE'
        """, (
            current_time(),
            alert_type,
            hostname
        ))

        resolved_count = cursor.rowcount
        connection.commit()

        if resolved_count > 0:
            print(
                f"[RECOVERED] {hostname}: "
                f"{alert_type} alert resolved."
            )

        return resolved_count

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# =====================================
# GET RECENT MONITORING HISTORY
# =====================================

def get_recent_metrics(limit=10):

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

        return records

    finally:

        connection.close()


# =====================================
# GET RECENT ALERT HISTORY
# =====================================

def get_recent_alerts(limit=20):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM alerts
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        records = [
            dict(row)
            for row in cursor.fetchall()
        ]

        return records

    finally:

        connection.close()


# =====================================
# PHASE 3: AUTHENTICATION DATABASE HELPERS
# =====================================

ALLOWED_USER_ROLES = {"ADMIN", "OPERATOR", "VIEWER"}


def create_user_record(username, password_hash, role="VIEWER"):
    """
    Create a user using an already Argon2-hashed password.
    Plaintext passwords must never be passed to or stored by this function.
    """
    if not isinstance(username, str):
        raise ValueError("Username must be text.")

    username = username.strip()

    if not 3 <= len(username) <= 50:
        raise ValueError("Username must contain 3 to 50 characters.")

    if not all(char.isalnum() or char in "_.-" for char in username):
        raise ValueError("Username may contain only letters, numbers, _, . and -.")

    if not isinstance(password_hash, str) or not password_hash.startswith("$argon2"):
        raise ValueError("A valid Argon2 password hash is required.")

    if role not in ALLOWED_USER_ROLES:
        raise ValueError("Invalid user role.")

    now = current_time()
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        cursor.execute("""
            INSERT INTO users (
                username, password_hash, role, is_active,
                failed_login_attempts, created_at, updated_at
            )
            VALUES (?, ?, ?, 1, 0, ?, ?)
        """, (username, password_hash, role, now, now))

        user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO auth_audit_logs (
                user_id, username, event_type, success, details, created_at
            )
            VALUES (?, ?, 'USER_CREATED', 1, ?, ?)
        """, (user_id, username, "User account created.", now))

        connection.commit()
        return user_id

    except sqlite3.IntegrityError:
        connection.rollback()
        raise ValueError("Username already exists or violates user constraints.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_user_by_username(username):
    """Return a user record by case-insensitive username, or None."""
    if not isinstance(username, str):
        return None

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT *
            FROM users
            WHERE username = ?
            LIMIT 1
        """, (username.strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def get_user_by_id(user_id):
    """Return a user record by ID, or None."""
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        return None

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT *
            FROM users
            WHERE id = ?
            LIMIT 1
        """, (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def update_user_login_success(user_id):
    """Reset failed-login counter and record the successful login time."""
    now = current_time()
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        cursor.execute("""
            UPDATE users
            SET failed_login_attempts = 0,
                locked_until = NULL,
                last_login_at = ?,
                updated_at = ?
            WHERE id = ? AND is_active = 1
        """, (now, now, user_id))
        updated = cursor.rowcount == 1
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def record_user_login_failure(user_id):
    """Increment the failed-login counter for an existing user."""
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        cursor.execute("""
            UPDATE users
            SET failed_login_attempts = failed_login_attempts + 1,
                updated_at = ?
            WHERE id = ?
        """, (current_time(), user_id))
        count = None
        if cursor.rowcount == 1:
            cursor.execute(
                "SELECT failed_login_attempts FROM users WHERE id = ?",
                (user_id,)
            )
            row = cursor.fetchone()
            count = row["failed_login_attempts"] if row else None
        connection.commit()
        return count
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_user_active(user_id, is_active):
    """Enable or disable a user account; does not change the user's role."""
    if isinstance(is_active, bool):
        active_value = int(is_active)
    elif is_active in (0, 1):
        active_value = int(is_active)
    else:
        raise ValueError("is_active must be True, False, 1 or 0.")

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        cursor.execute("""
            UPDATE users
            SET is_active = ?, updated_at = ?
            WHERE id = ?
        """, (active_value, current_time(), user_id))
        updated = cursor.rowcount == 1
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def log_auth_event(
    username,
    event_type,
    success,
    user_id=None,
    source_ip=None,
    user_agent=None,
    details=None
):
    """Write an authentication/security event without storing credentials."""
    allowed_events = {
        "LOGIN_SUCCESS",
        "LOGIN_FAILURE",
        "LOGOUT",
        "USER_CREATED",
        "USER_DEACTIVATED",
        "PASSWORD_CHANGED",
        "ACCOUNT_LOCKED",
    }

    if event_type not in allowed_events:
        raise ValueError("Invalid authentication event type.")

    if not isinstance(username, str) or not username.strip():
        raise ValueError("A username is required for the audit event.")

    if not isinstance(success, bool):
        raise ValueError("success must be a boolean.")

    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO auth_audit_logs (
                user_id, username, event_type, success,
                source_ip, user_agent, details, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            username.strip(),
            event_type,
            int(success),
            source_ip,
            user_agent,
            details,
            current_time(),
        ))
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()




# =====================================
# DATABASE TEST
# =====================================

if __name__ == "__main__":

    initialize_database()

    print("\nDatabase location:")
    print(DATABASE_PATH)

    print("\nExisting active alerts:")

    for alert in get_active_alerts():

        print(alert)

    print("\nPhase 2 tables:")

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """)

        for row in cursor.fetchall():

            print("-", row["name"])

    finally:

        connection.close()



def record_login_failure_with_lockout(user_id, max_attempts=5, lock_minutes=15):
    """Atomically increment failed attempts and apply account lockout."""
    from datetime import timedelta

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            UPDATE users
            SET failed_login_attempts = failed_login_attempts + 1,
                updated_at = ?
            WHERE id = ? AND is_active = 1
        """, (current_time(), user_id))

        if cursor.rowcount != 1:
            connection.commit()
            return None, False

        cursor.execute("""
            SELECT failed_login_attempts
            FROM users
            WHERE id = ?
        """, (user_id,))

        row = cursor.fetchone()
        failed_count = row["failed_login_attempts"]

        locked = failed_count >= max_attempts

        if locked:
            lock_until = (
                datetime.now(timezone.utc) + timedelta(minutes=lock_minutes)
            ).isoformat()

            cursor.execute("""
                UPDATE users
                SET locked_until = ?, updated_at = ?
                WHERE id = ? AND is_active = 1
            """, (lock_until, current_time(), user_id))

        connection.commit()
        return failed_count, locked

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
