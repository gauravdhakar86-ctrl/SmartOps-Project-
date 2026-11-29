import sys
import sqlite3
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import backend.database as db


def main():
    original_path = db.DATABASE_PATH

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            db.DATABASE_PATH = Path(temp_dir) / "test.db"

            connection = db.get_connection()
            connection.execute("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    failed_login_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until TEXT,
                    updated_at TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1
                )
            """)
            connection.execute("INSERT INTO users (id) VALUES (1)")
            connection.execute("INSERT INTO users (id, is_active) VALUES (2, 0)")
            connection.commit()
            connection.close()

            print("TEST 1: First four failures")
            for expected in range(1, 5):
                count, locked = db.record_login_failure_with_lockout(1)
                assert count == expected
                assert locked is False
            print("PASS")

            print("TEST 2: Fifth failure locks account")
            count, locked = db.record_login_failure_with_lockout(1)
            assert count == 5
            assert locked is True

            connection = db.get_connection()
            row = connection.execute(
                "SELECT locked_until FROM users WHERE id = 1"
            ).fetchone()
            connection.close()

            lock_time = datetime.fromisoformat(row["locked_until"])
            assert lock_time.tzinfo is not None
            assert lock_time > datetime.now(timezone.utc)
            print("PASS")

            print("TEST 3: Inactive user is not updated")
            count, locked = db.record_login_failure_with_lockout(2)
            assert count is None
            assert locked is False
            print("PASS")

            print("TEST 4: Concurrent increments")
            connection = db.get_connection()
            connection.execute("""
                UPDATE users
                SET failed_login_attempts = 0, locked_until = NULL
                WHERE id = 1
            """)
            connection.commit()
            connection.close()

            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(
                    lambda _: db.record_login_failure_with_lockout(
                        1, max_attempts=100, lock_minutes=15
                    ),
                    range(20)
                ))

            connection = db.get_connection()
            row = connection.execute(
                "SELECT failed_login_attempts FROM users WHERE id = 1"
            ).fetchone()
            connection.close()

            assert row["failed_login_attempts"] == 20
            assert all(result[0] is not None for result in results)
            print("PASS")

            print("\nALL FOUR ISOLATED TESTS PASSED")

    finally:
        db.DATABASE_PATH = original_path


if __name__ == "__main__":
    main()
