import getpass
import sqlite3
from pwdlib import PasswordHash

from backend.database import (
    create_user_record,
    get_connection,
    get_user_by_username,
)

password_hasher = PasswordHash.recommended()


def main():
    print("SmartOps - Initial ADMIN Setup")

    connection = get_connection()
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'ADMIN'"
        ).fetchone()[0]
    finally:
        connection.close()

    if count:
        print("ADMIN already exists. Setup stopped.")
        return

    username = input("Enter ADMIN username: ").strip()

    if not 3 <= len(username) <= 50:
        print("Username must be 3-50 characters.")
        return

    if not all(c.isalnum() or c in "_.-" for c in username):
        print("Invalid username characters.")
        return

    if get_user_by_username(username):
        print("Username already exists.")
        return

    password = getpass.getpass("Enter ADMIN password: ")
    confirm = getpass.getpass("Confirm ADMIN password: ")

    if len(password) < 12:
        print("Password must be at least 12 characters.")
        return

    if password != confirm:
        print("Passwords do not match.")
        return

    password_hash = password_hasher.hash(password)

    try:
        user_id = create_user_record(
            username,
            password_hash,
            role="ADMIN"
        )
        print("ADMIN CREATED SUCCESSFULLY")
        print("User ID:", user_id)
        print("Username:", username)
        print("Role: ADMIN")

    except (ValueError, sqlite3.IntegrityError) as error:
        print("ADMIN creation failed:", error)

    finally:
        password = None
        confirm = None
        password_hash = None


if __name__ == "__main__":
    main()
