import json
import os
import sqlite3
import tempfile
from datetime import datetime

from agent.rca import rca_engine as rca


def make_connection_factory(db_path):
    def connect():
        conn = sqlite3.connect(db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    return connect


def create_schema(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE incidents (
        id INTEGER PRIMARY KEY,
        incident_key TEXT NOT NULL
    );

    CREATE TABLE recovery_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        incident_id INTEGER NOT NULL,
        action_type TEXT NOT NULL,
        description TEXT NOT NULL,
        risk_level TEXT NOT NULL DEFAULT 'LOW',
        status TEXT NOT NULL DEFAULT 'PENDING_APPROVAL',
        approval_required INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        parameters_json TEXT NOT NULL DEFAULT '{}',
        FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
    );

    CREATE TABLE recovery_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action_id INTEGER NOT NULL,
        incident_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        outcome TEXT NOT NULL,
        message TEXT NOT NULL,
        before_metrics_json TEXT NOT NULL DEFAULT '{}',
        after_metrics_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        FOREIGN KEY (action_id) REFERENCES recovery_actions(id) ON DELETE CASCADE,
        FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
    );

    INSERT INTO incidents (id, incident_key) VALUES (1, 'RESOURCE_RAM');
    """)
    conn.commit()
    conn.close()


def candidate(name="demo.exe", pid=1234, memory_mb=512.5, **overrides):
    record = {
        "name": name,
        "pid": pid,
        "memory_mb": memory_mb,
        "protected": False,
        "high_memory": True,
        "action_allowed": False,
        "termination_allowed": False,
        "automatic_recovery": False,
    }
    record.update(overrides)
    return record


def assert_counts(db_path, expected_actions, expected_logs):
    conn = sqlite3.connect(db_path)
    actions = conn.execute("SELECT COUNT(*) FROM recovery_actions").fetchone()[0]
    logs = conn.execute("SELECT COUNT(*) FROM recovery_logs").fetchone()[0]
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()
    assert actions == expected_actions, (actions, expected_actions)
    assert logs == expected_logs, (logs, expected_logs)
    assert integrity == "ok", integrity


def main():
    with tempfile.TemporaryDirectory(prefix="smartops_rca_test_") as temp_dir:
        db_path = os.path.join(temp_dir, "isolated_rca_test.db")
        create_schema(db_path)

        # Redirect all database writes to this temporary database.
        rca.get_connection = make_connection_factory(db_path)
        rca.current_time = lambda: datetime(2026, 11, 22, 12, 0, 0).isoformat()

        # Test 1: one valid recommendation, one duplicate in same batch,
        # and four unsafe/invalid candidates.
        rca.analyze_processes = lambda: {
            "execution_performed": False,
            "termination_allowed": False,
            "automatic_recovery": False,
            "high_memory_candidates": [
                candidate(),
                candidate(name="DEMO.EXE", pid=4321),
                candidate(name="protected.exe", protected=True),
                candidate(name="actionable.exe", action_allowed=True),
                candidate(name="badpid.exe", pid=0),
                candidate(name="badr am.exe", memory_mb=float("nan")),
            ],
        }

        first = rca.create_ram_recovery_recommendations(1)
        assert first == {
            "status": "SUCCESS",
            "created": 1,
            "skipped": 5,
            "execution_performed": False,
        }, first
        assert_counts(db_path, 1, 1)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        action = conn.execute("SELECT * FROM recovery_actions").fetchone()
        params = json.loads(action["parameters_json"])
        log = conn.execute("SELECT * FROM recovery_logs").fetchone()
        assert action["status"] == "PENDING_APPROVAL"
        assert action["approval_required"] == 1
        assert params["execution_mode"] == "ANALYSIS_ONLY"
        assert params["termination_allowed"] is False
        assert params["automatic_recovery"] is False
        assert log["event_type"] == "RECOMMENDATION_CREATED"
        conn.close()
        print("PASS: valid recommendation + safety/validation skips + audit log")

        # Test 2: rerun same process; duplicate must not be inserted.
        rca.analyze_processes = lambda: {
            "execution_performed": False,
            "termination_allowed": False,
            "automatic_recovery": False,
            "high_memory_candidates": [candidate(name="Demo.exe", pid=9999)],
        }
        second = rca.create_ram_recovery_recommendations(1)
        assert second["created"] == 0 and second["skipped"] == 1, second
        assert_counts(db_path, 1, 1)
        print("PASS: duplicate recommendation prevented")

        # Test 3: invalid incident must fail without writes.
        try:
            rca.create_ram_recovery_recommendations(999)
        except ValueError as exc:
            assert "Incident does not exist" in str(exc)
        else:
            raise AssertionError("Missing incident was not rejected")
        assert_counts(db_path, 1, 1)
        print("PASS: non-existent incident rejected")

        # Test 4: unsafe analyzer-level state must abort before DB writes.
        rca.analyze_processes = lambda: {
            "execution_performed": False,
            "termination_allowed": True,
            "automatic_recovery": False,
            "high_memory_candidates": [candidate(name="unsafe.exe")],
        }
        try:
            rca.create_ram_recovery_recommendations(1)
        except RuntimeError as exc:
            assert "safety state" in str(exc)
        else:
            raise AssertionError("Unsafe analyzer state was not rejected")
        assert_counts(db_path, 1, 1)
        print("PASS: unsafe analyzer state rejected")

        # Test 5: force audit-log failure; action insert must roll back too.
        conn = sqlite3.connect(db_path)
        conn.execute("""
            CREATE TRIGGER force_audit_failure
            BEFORE INSERT ON recovery_logs
            BEGIN
                SELECT RAISE(ABORT, 'forced audit failure');
            END;
        """)
        conn.commit()
        conn.close()

        rca.analyze_processes = lambda: {
            "execution_performed": False,
            "termination_allowed": False,
            "automatic_recovery": False,
            "high_memory_candidates": [candidate(name="rollback.exe", pid=7777)],
        }
        try:
            rca.create_ram_recovery_recommendations(1)
        except sqlite3.IntegrityError as exc:
            assert "forced audit failure" in str(exc)
        else:
            raise AssertionError("Forced audit failure did not occur")
        assert_counts(db_path, 1, 1)
        print("PASS: action insert rolled back when audit log failed")

        print("\nALL ISOLATED RCA RECOMMENDATION TESTS PASSED")
        print("Live SmartOps database was not used.")


if __name__ == "__main__":
    main()
