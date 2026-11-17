from backend.database import get_connection
from datetime import datetime

connection = get_connection()

cursor = connection.cursor()
cursor.execute("""
    UPDATE alerts
    SET status = 'RESOLVED',
        resolved_at = ?
    WHERE status = 'ACTIVE'
""", (datetime.now().isoformat(),))

connection.commit()

print("Old alerts resolved:", cursor.rowcount)

connection.close()
