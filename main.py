

import time
import math
from datetime import datetime

from agent.monitor import collect_server_metrics
from agent.process_analyzer import analyze_processes

from backend.database import (
    initialize_database,
    save_metrics,
    save_alert,
    get_active_alert,
    refresh_active_alert,
    resolve_alert,
)

from backend.logging_config import get_logger


# =====================================
# LOGGING
# =====================================

logger = get_logger("smartops.monitor")


# =====================================
# SMARTOPS CONFIGURATION
# =====================================

CPU_WARNING = 80
RAM_WARNING = 80
DISK_WARNING = 90

CPU_CRITICAL = 95
RAM_CRITICAL = 95
DISK_CRITICAL = 98

MONITOR_INTERVAL = 5


# =====================================
# METRIC VALIDATION
# =====================================

def validate_percentage(name, value):
    """Validate metric values between 0 and 100."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a numeric value.")

    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")

    if not 0 <= value <= 100:
        raise ValueError(f"{name} must be between 0 and 100.")

    return float(value)


def validate_server_metrics(metrics):
    """Independently validate metrics received from the monitoring agent."""

    if not isinstance(metrics, dict):
        raise ValueError("Metrics must be a dictionary.")

    hostname = metrics.get("hostname")

    if not isinstance(hostname, str) or not hostname.strip():
        raise ValueError("Invalid or missing server hostname.")

    validated = {}

    metric_sections = {
        "cpu": "usage_percent",
        "memory": "used_percent",
        "disk": "used_percent",
    }

    for section, key in metric_sections.items():

        section_data = metrics.get(section)

        if not isinstance(section_data, dict):
            raise ValueError(
                f"Invalid or missing metrics section: {section}"
            )

        value = section_data.get(key)

        validated[section] = validate_percentage(
            section.upper(),
            value,
        )

    return {
        "hostname": hostname.strip(),
        "cpu": validated["cpu"],
        "ram": validated["memory"],
        "disk": validated["disk"],
    }


# =====================================
# INTELLIGENT ALERT ENGINE
# =====================================

def check_alert(metric_name, value, warning, critical, hostname="UNKNOWN"):
    """Create, escalate, check, or resolve an alert for one server."""

    value = validate_percentage(metric_name, value)

    if value >= critical:
        severity = "CRITICAL"

    elif value >= warning:
        severity = "WARNING"

    else:
        severity = None

    # Resolve recovered alerts.
    if severity is None:
        resolved = resolve_alert(metric_name, hostname)

        if resolved:
            logger.info(
                "%s alert resolved for %s",
                metric_name,
                hostname,
            )

        return False

    # Check existing alert.
    existing_alert = get_active_alert(metric_name, hostname)

    if existing_alert:

        message = (
            f"High {metric_name} usage detected: {value:.1f}%"
        )

        updated, upgraded = refresh_active_alert(
            metric_name,
            hostname,
            message,
            severity,
        )

        if upgraded:
            log_message = (
                f"{hostname}: {metric_name} severity upgraded "
                f"to {severity}"
            )

            print(f"[SEVERITY UPGRADED] {log_message}")
            logger.warning(log_message)

            return True

        if updated:
            print(
                f"[ACTIVE] {hostname}: {metric_name} problem continues. "
                f"Latest value: {value:.1f}%. "
                f"Alert ID: {existing_alert['id']}"
            )

        return False

    # Create new alert.
    message = f"High {metric_name} usage detected: {value:.1f}%"

    saved = save_alert(
        metric_name,
        message,
        severity,
        hostname,
    )

    if saved:

        print(f"[{severity}] {hostname}: {message}")

        logger.warning(
            "%s alert created for %s: %s",
            severity,
            hostname,
            message,
        )

        return True

    return False


# =====================================
# SAFE METRIC ALERT EXECUTION
# =====================================

def safely_check_metric(metric_name, value, warning, critical, hostname):
    """
    Return:
        True  = New alert or severity upgrade
        False = Normal processing
        None  = Alert processing failure
    """

    try:

        return check_alert(
            metric_name,
            value,
            warning,
            critical,
            hostname,
        )

    except Exception:

        logger.exception(
            "Alert processing failed for metric %s on server %s",
            metric_name,
            hostname,
        )

        return None


# =====================================
# SMARTOPS MONITORING ENGINE
# =====================================

def run_smartops():

    # Database initialization is mandatory.
    try:

        initialize_database()

        logger.info(
            "SmartOps database initialized successfully."
        )

    except Exception:

        logger.exception(
            "SmartOps database initialization failed."
        )

        raise SystemExit(
            "SmartOps startup aborted: database initialization failed."
        )

    print("\n======================================")
    print("       SMARTOPS INTELLIGENT ENGINE")
    print("======================================")

    print("SQLite connected.")
    print("Persistent alerts enabled.")
    print("Hostname-aware duplicate prevention enabled.")
    print("Centralized logging enabled.")
    print("Metric validation enabled.")
    print("Monitoring error recovery enabled.")

    logger.info("SmartOps monitoring engine started.")

    try:

        while True:

            try:

                # ---------------------------------
                # COLLECT SERVER METRICS
                # ---------------------------------

                metrics = collect_server_metrics()

                # Independent validation before database
                # storage or alert processing.
                validated = validate_server_metrics(metrics)

                hostname = validated["hostname"]
                cpu = validated["cpu"]
                ram = validated["ram"]
                disk = validated["disk"]

                print("\n--------------------------------------")
                print("Time:", datetime.now().strftime("%H:%M:%S"))
                print("Server:", hostname)
                print(f"CPU Usage: {cpu}%")
                print(f"RAM Usage: {ram}%")
                print(f"Disk Usage: {disk}%")

                logger.info(
                    "Metrics collected for %s | CPU: %s%% | RAM: %s%% | DISK: %s%%",
                    hostname,
                    cpu,
                    ram,
                    disk,
                )

                # ---------------------------------
                # SAVE MONITORING DATA
                # ---------------------------------

                metrics_saved = True

                try:

                    save_metrics(
                        hostname,
                        cpu,
                        ram,
                        disk,
                    )

                except Exception:

                    metrics_saved = False

                    logger.exception(
                        "Failed to save metrics for server %s",
                        hostname,
                    )

                    print(
                        "[WARNING] Metrics could not be saved."
                    )

                # ---------------------------------
                # DIAGNOSTIC ENGINE
                # ---------------------------------

                print("\n===== DIAGNOSTIC ENGINE =====")

                # CPU alert
                safely_check_metric(
                    "CPU",
                    cpu,
                    CPU_WARNING,
                    CPU_CRITICAL,
                    hostname,
                )

                # RAM alert
                new_ram_alert = safely_check_metric(
                    "RAM",
                    ram,
                    RAM_WARNING,
                    RAM_CRITICAL,
                    hostname,
                )

                if new_ram_alert is None:

                    logger.warning(
                        "RAM alert status unavailable for %s.",
                        hostname,
                    )

                # Disk alert
                safely_check_metric(
                    "DISK",
                    disk,
                    DISK_WARNING,
                    DISK_CRITICAL,
                    hostname,
                )

                # ---------------------------------
                # PROCESS ANALYSIS
                # ---------------------------------

                # Analyze only when:
                # 1. New RAM alert is created.
                # 2. RAM severity is upgraded.
                # 3. RAM alert processing fails AND RAM is high.

                should_analyze_ram = (
                    new_ram_alert is True
                    or (
                        new_ram_alert is None
                        and ram >= RAM_WARNING
                    )
                )

                if should_analyze_ram:

                    print(
                        "\n[DIAGNOSTIC] Analyzing RAM-consuming processes..."
                    )

                    try:

                        analyze_processes()

                        logger.info(
                            "RAM process analysis completed for %s",
                            hostname,
                        )

                    except Exception:

                        logger.exception(
                            "RAM process analysis failed for %s",
                            hostname,
                        )

                        print(
                            "[WARNING] Process analysis failed. "
                            "Monitoring will continue."
                        )

                # ---------------------------------
                # MONITORING SUMMARY
                # ---------------------------------

                print("\n===== MONITORING SUMMARY =====")

                print("Monitoring cycle completed.")

                if metrics_saved:

                    print("Metrics successfully saved.")

                else:

                    print("Metrics persistence failed.")

                print(
                    f"\nNext monitoring cycle in "
                    f"{MONITOR_INTERVAL} seconds..."
                )

                logger.info(
                    "Monitoring cycle completed for %s | Metrics saved: %s",
                    hostname,
                    metrics_saved,
                )

            except KeyboardInterrupt:

                raise

            except Exception:

                logger.exception(
                    "Unexpected monitoring cycle failure. "
                    "The next cycle will be attempted."
                )

                print(
                    "\n[MONITORING ERROR] An unexpected error occurred. "
                    "Check logs/smartops.log."
                )

            # Wait before next monitoring cycle.
            time.sleep(MONITOR_INTERVAL)

    except KeyboardInterrupt:

        print("\n\nSmartOps monitoring stopped safely.")

        logger.info(
            "SmartOps monitoring stopped by user."
        )


# =====================================
# APPLICATION ENTRY POINT
# =====================================

if __name__ == "__main__":

    run_smartops()
