from __future__ import annotations

import re
from typing import Iterable, List

# Maps plural/synonym forms to the canonical singular allergen keys used in dishes.json.
ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "nuts": "tree_nut",
    "nut": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "paneer": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "soy sauce": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "shellfishes": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
}

CANONICAL_ALLERGENS = ("peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish")


def normalize_allergen(raw: str) -> str:
    cleaned = re.sub(r"[\s\-]+", " ", str(raw or "").strip().lower())
    if not cleaned:
        return ""
    if cleaned in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[cleaned]
    underscored = cleaned.replace(" ", "_")
    if underscored in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[underscored]
    if underscored.endswith("s") and underscored[:-1] in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[underscored[:-1]]
    return underscored


def normalize_allergens(items: Iterable[str] | None) -> List[str]:
    if not items:
        return []
    seen: list[str] = []
    for item in items:
        norm = normalize_allergen(item)
        if norm and norm not in seen:
            seen.append(norm)
    return seen


def find_allergen_conflicts(
    user_allergens: Iterable[str] | None,
    dish_allergens: Iterable[str] | None,
) -> List[str]:
    prohibited = set(normalize_allergens(user_allergens))
    if not prohibited:
        return []
    present = set(normalize_allergens(dish_allergens))
    return sorted(prohibited.intersection(present))
