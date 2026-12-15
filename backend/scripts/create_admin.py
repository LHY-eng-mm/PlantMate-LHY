"""Create or reset the local PlantMate administrator account.

This file supports both direct execution and module execution:
    python backend/scripts/create_admin.py
    python -m backend.scripts.create_admin
"""

import sys
import argparse
from pathlib import Path

# Direct script execution places backend/scripts on sys.path. Add the project
# root explicitly so the top-level `backend` package can always be imported.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select
from backend.app.core.database import SessionLocal
from backend.app.core.security import hash_password
from backend.app.models import AdminUser


def main():
    parser = argparse.ArgumentParser(description="Create the local PlantMate administrator.")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Reset the existing admin password to PlantMate123!.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        admin = db.scalar(select(AdminUser).where(AdminUser.username == "admin"))
        if admin:
            if args.reset_password:
                admin.password_hash = hash_password("PlantMate123!")
                db.commit()
                print("Administrator password reset: admin / PlantMate123!")
            else:
                print("Administrator already exists: admin (password unchanged)")
            return
        else:
            db.add(AdminUser(username="admin", password_hash=hash_password("PlantMate123!"), display_name="超级管理员"))
        db.commit()
        print("Administrator created: admin / PlantMate123!")
    finally:
        db.close()


if __name__ == "__main__": main()
