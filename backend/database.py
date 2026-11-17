
import sqlite3
from pathlib import Path
from datetime import datetime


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

    return datetime.now().isoformat()


# =====================================
# DATABASE INITIALIZATION
# =====================================

def initialize_database():

    connection = get_connection()

    try:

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

        # Check existing alert columns
        cursor.execute("PRAGMA table_info(alerts)")

        columns = [
            row["name"]
            for row in cursor.fetchall()
        ]

        # Safely migrate existing database
        if "status" not in columns:

            cursor.execute("""
                ALTER TABLE alerts
                ADD COLUMN status TEXT NOT NULL DEFAULT 'RESOLVED'
            """)

        if "resolved_at" not in columns:

            cursor.execute("""
                ALTER TABLE alerts
                ADD COLUMN resolved_at TEXT
            """)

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

def save_alert(alert_type, message, severity="WARNING"):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT id
            FROM alerts
            WHERE alert_type = ?
            AND status = 'ACTIVE'
            LIMIT 1
        """, (alert_type,))

        existing_alert = cursor.fetchone()

        if existing_alert:

            print(
                f"[DUPLICATE PREVENTED] "
                f"{alert_type} alert already exists."
            )

            return False

        cursor.execute("""
            INSERT INTO alerts
            (
                alert_type,
                message,
                severity,
                created_at,
                status,
                resolved_at
            )

            VALUES (?, ?, ?, ?, 'ACTIVE', NULL)
        """, (
            alert_type,
            message,
            severity,
            current_time()
        ))

        connection.commit()

        print("New alert saved successfully!")

        return True

    finally:

        connection.close()


# =====================================
# GET ACTIVE ALERT
# =====================================

def get_active_alert(alert_type):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM alerts
            WHERE alert_type = ?
            AND status = 'ACTIVE'
            ORDER BY id DESC
            LIMIT 1
        """, (alert_type,))

        record = cursor.fetchone()

        return dict(record) if record else None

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

def resolve_alert(alert_type):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            UPDATE alerts

            SET
                status = 'RESOLVED',
                resolved_at = ?

            WHERE alert_type = ?
            AND status = 'ACTIVE'
        """, (
            current_time(),
            alert_type
        ))

        resolved_count = cursor.rowcount

        connection.commit()

        if resolved_count > 0:

            print(
                f"[RECOVERED] {alert_type} alert resolved."
            )

        return resolved_count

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
