"""Repeatable database seeder for the Twiggy Genie dataset (120 restaurants, 3,000 dishes)."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal, init_db
from app.services.seeder import seed_dataset


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        stats = seed_dataset(db)
        print("Twiggy Genie database seeding complete:")
        for k, v in stats.items():
            print(f"  {k}: {v}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
