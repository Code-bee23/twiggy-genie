from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Dict

from sqlalchemy.orm import Session

from app.core.config import settings
from app.guardrails.allergens import normalize_allergens
from app.models.dish import Dish
from app.models.restaurant import Restaurant


def ensure_dataset_extracted(dataset_dir: Path, zip_path: Path | None = None) -> None:
    """Extract twiggy_genie_v1.zip automatically if JSON files are not yet extracted."""
    restaurants_file = dataset_dir / "restaurants.json"
    dishes_file = dataset_dir / "dishes.json"
    if restaurants_file.exists() and dishes_file.exists():
        return

    candidate_zips = [zip_path] if zip_path else []
    project_root = Path(__file__).resolve().parents[3]
    candidate_zips.extend([
        project_root / "twiggy_genie_v1.zip",
        dataset_dir / "twiggy_genie_v1.zip",
    ])
    # Also support timestamp-prefixed uploads such as 1797832421911-twiggy_genie_v1.zip
    for base in (project_root, dataset_dir):
        if base.exists():
            candidate_zips.extend(sorted(base.glob("*twiggy_genie_v1*.zip")))
    for zp in candidate_zips:
        if zp and zp.exists():
            dataset_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zp, "r") as zf:
                for info in zf.infolist():
                    if not info.is_dir():
                        target = dataset_dir / Path(info.filename).name
                        target.write_bytes(zf.read(info.filename))
            return


def seed_dataset(db: Session, dataset_dir: str | Path | None = None) -> Dict[str, int]:
    """
    Idempotently seed all 120 restaurants and 3,000 dishes from the supplied dataset JSON files.
    Preserves exact IDs (R001-R120, D0001-D3000) and all original fields.
    """
    ds_path = Path(dataset_dir or settings.dataset_dir)
    ensure_dataset_extracted(ds_path)

    restaurants_file = ds_path / "restaurants.json"
    dishes_file = ds_path / "dishes.json"

    if not restaurants_file.exists() or not dishes_file.exists():
        raise FileNotFoundError(
            f"Dataset files not found in {ds_path}. Expected restaurants.json and dishes.json."
        )

    restaurants_data = json.loads(restaurants_file.read_text(encoding="utf-8"))
    dishes_data = json.loads(dishes_file.read_text(encoding="utf-8"))

    existing_r_ids = {row[0] for row in db.query(Restaurant.id).all()}
    r_inserted = 0
    r_updated = 0

    for row in restaurants_data:
        rid = str(row["id"])
        lat = float(row.get("lat", row.get("latitude", 0.0)))
        lng = float(row.get("lng", row.get("longitude", 0.0)))
        if rid in existing_r_ids:
            obj = db.get(Restaurant, rid)
            if obj is not None:
                obj.name = str(row["name"])
                obj.city = str(row["city"])
                obj.cuisine = str(row["cuisine"])
                obj.description = str(row.get("description", ""))
                obj.lat = lat
                obj.lng = lng
                obj.rating = float(row.get("rating", 4.0))
                obj.open_hours = str(row.get("open_hours", "10:00-23:00"))
                obj.is_open = bool(row.get("is_open", True))
                obj.price_band = int(row.get("price_band", 2))
                r_updated += 1
        else:
            db.add(
                Restaurant(
                    id=rid,
                    name=str(row["name"]),
                    city=str(row["city"]),
                    cuisine=str(row["cuisine"]),
                    description=str(row.get("description", "")),
                    lat=lat,
                    lng=lng,
                    rating=float(row.get("rating", 4.0)),
                    open_hours=str(row.get("open_hours", "10:00-23:00")),
                    is_open=bool(row.get("is_open", True)),
                    price_band=int(row.get("price_band", 2)),
                )
            )
            r_inserted += 1

    db.flush()

    existing_d_ids = {row[0] for row in db.query(Dish.id).all()}
    d_inserted = 0
    d_updated = 0

    for row in dishes_data:
        did = str(row["id"])
        allergens_raw = row.get("allergens", [])
        if isinstance(allergens_raw, str):
            allergens_list = [a.strip() for a in allergens_raw.split(";") if a.strip()]
        else:
            allergens_list = list(allergens_raw or [])
        allergens_norm = normalize_allergens(allergens_list)

        if did in existing_d_ids:
            obj = db.get(Dish, did)
            if obj is not None:
                obj.restaurant_id = str(row["restaurant_id"])
                obj.name = str(row["name"])
                obj.veg_type = str(row["veg_type"]).strip().lower()
                obj.jain_friendly = bool(row.get("jain_friendly", False))
                obj.spice_level = int(row.get("spice_level", 0))
                obj.allergens = allergens_norm
                obj.price = float(row["price"])
                obj.prep_minutes = int(row["prep_minutes"])
                obj.rating = float(row.get("rating", 4.0))
                d_updated += 1
        else:
            db.add(
                Dish(
                    id=did,
                    restaurant_id=str(row["restaurant_id"]),
                    name=str(row["name"]),
                    veg_type=str(row["veg_type"]).strip().lower(),
                    jain_friendly=bool(row.get("jain_friendly", False)),
                    spice_level=int(row.get("spice_level", 0)),
                    allergens=allergens_norm,
                    price=float(row["price"]),
                    prep_minutes=int(row["prep_minutes"]),
                    rating=float(row.get("rating", 4.0)),
                )
            )
            d_inserted += 1

    db.commit()
    return {
        "restaurants_inserted": r_inserted,
        "restaurants_updated": r_updated,
        "dishes_inserted": d_inserted,
        "dishes_updated": d_updated,
        "total_restaurants": db.query(Restaurant).count(),
        "total_dishes": db.query(Dish).count(),
    }
