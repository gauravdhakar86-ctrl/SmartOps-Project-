

import sqlite3
from pathlib import Path
from datetime import datetime


# =====================================
# DATABASE CONFIGURATION
# =====================================

DATABASE_PATH = Path(__file__).parent / "smartops.db"


def get_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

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

        # Monitoring history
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

        # Alerts table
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

        connection.commit()

        print("SmartOps database initialized successfully!")
        print("Persistent alert management enabled!")

    except Exception:

        connection.rollback()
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

        # Check whether an active alert already exists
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

        # Create new alert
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
