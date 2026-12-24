from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from backend.database import Role, SessionLocal, User, init_db  # noqa: E402


def promote_user(db, email: str) -> None:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is None:
        raise ValueError(f"No account exists for {email}. Register or log in once before promotion.")
    role = db.query(Role).filter(Role.name == "Admin").first()
    if role is None:
        raise ValueError("Admin role is missing. Database initialization failed.")
    user.role_id = role.id
    db.commit()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Promote an existing SmogNet account to Admin."
    )
    parser.add_argument("email", nargs="?", help="Email address of the existing account")
    args = parser.parse_args()
    email = (args.email or input("Existing account email: ")).strip().lower()
    if not email:
        print("An email address is required. No changes made.")
        return 1

    confirmation = input(
        f"Promote {email} to Admin in the configured SmogNet database? Type YES: "
    )
    if confirmation != "YES":
        print("No changes made.")
        return 1

    init_db()
    with SessionLocal() as db:
        try:
            promote_user(db, email)
        except ValueError as exc:
            print(exc)
            return 2
        print(f"Promoted {email} to Admin. The change is saved in the database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
