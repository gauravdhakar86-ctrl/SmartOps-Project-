
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.database import initialize_database, get_connection
from agent.process_analyzer import analyze_processes


# =====================================
# SMARTOPS APPLICATION
# =====================================

app = FastAPI(
    title="SmartOps API",
    description="Intelligent Server Monitoring and Self-Healing Platform",
    version="1.1.0"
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
# DATABASE INITIALIZATION
# =====================================

@app.on_event("startup")
def startup():
    initialize_database()
    print("SmartOps database connected successfully!")


# =====================================
# 1. HOME API
# =====================================

@app.get("/")
def home():
    return {
        "project": "SmartOps",
        "message": "Welcome to SmartOps API",
        "status": "online",
        "version": "1.1.0"
    }


# =====================================
# 2. HEALTH API
# =====================================

@app.get("/health")
def health():

    try:
        connection = get_connection()
        connection.execute("SELECT 1")
        connection.close()

        return {
            "status": "healthy",
            "service": "SmartOps Backend",
            "database": "connected"
        }

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {str(error)}"
        )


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

    allowed_statuses = ["ACTIVE", "RESOLVED", "ALL"]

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
        "version": "1.1.0",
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
            "RAM Recovery Recommendations"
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
