from __future__ import annotations

from typing import Optional

SUPPORTED_DIETS = ("veg", "eggetarian", "jain", "nonveg")


def normalize_diet(raw: str | None) -> str:
    val = (raw or "nonveg").strip().lower()
    if val in ("veg", "vegetarian", "pure veg", "pure_veg"):
        return "veg"
    if val in ("eggetarian", "egg", "ovo", "ovo-vegetarian"):
        return "eggetarian"
    if val in ("jain", "jain_friendly", "jain-friendly"):
        return "jain"
    if val in ("nonveg", "non-veg", "non_veg", "non vegetarian", "all"):
        return "nonveg"
    raise ValueError(f"Unsupported diet '{raw}'. Supported diets: {', '.join(SUPPORTED_DIETS)}")


def check_diet_compatibility(
    user_diet: str,
    dish_veg_type: str,
    dish_jain_friendly: bool,
) -> Optional[str]:
    """
    Returns an error message string if the dish violates the user's diet, or None if allowed.
    """
    diet = normalize_diet(user_diet)
    veg_type = (dish_veg_type or "").strip().lower()

    if diet == "nonveg":
        return None

    if diet == "veg":
        if veg_type != "veg":
            return f"Dietary violation: user diet is 'veg', but dish is '{veg_type}'."
        return None

    if diet == "eggetarian":
        if veg_type not in ("veg", "egg"):
            return f"Dietary violation: user diet is 'eggetarian', but dish is '{veg_type}'."
        return None

    if diet == "jain":
        if veg_type != "veg":
            return f"Dietary violation: user diet is 'jain', but dish is '{veg_type}'."
        if not bool(dish_jain_friendly):
            return "Dietary violation: user diet is 'jain', and this dish is not marked Jain-friendly."
        return None

    return f"Dietary violation: unrecognized diet '{diet}'."
