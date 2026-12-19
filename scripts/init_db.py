"""Initialize database schema and idempotently seed demo data.

Usage:
  Local SQLite:   python scripts/init_db.py
  Neon Postgres:  DATABASE_URL="postgresql://..." python scripts/init_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db
from app.seed import seed_all


def main() -> None:
    app = create_app()
    with app.app_context():
        db.create_all()
        seed_all()
        db_uri = app.config["SQLALCHEMY_DATABASE_URI"]
        masked = db_uri.split("@")[-1] if "@" in db_uri else db_uri
        print(f"OK: schema created and demo data seeded on {masked}")


if __name__ == "__main__":
    main()
