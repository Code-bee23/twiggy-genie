from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from app.guardrails.allergens import find_allergen_conflicts
from app.guardrails.budget import check_budget, requires_high_value_confirmation
from app.guardrails.diet import check_diet_compatibility
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User


@dataclass
class ValidationResult:
    valid: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    allergen_conflicts: List[str] = field(default_factory=list)
    requires_high_value_confirm: bool = False

    def add_error(self, msg: str) -> None:
        self.valid = False
        self.errors.append(msg)

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)


def validate_dish_for_user(
    user: User,
    dish: Dish,
    restaurant: Restaurant | None = None,
    check_open: bool = True,
) -> ValidationResult:
    result = ValidationResult()

    if check_open and restaurant is not None and not restaurant.is_open:
        result.add_error(
            f"Restaurant '{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders."
        )

    diet_err = check_diet_compatibility(user.diet, dish.veg_type, dish.jain_friendly)
    if diet_err:
        result.add_error(diet_err)

    conflicts = find_allergen_conflicts(user.allergens, dish.allergens)
    if conflicts:
        result.allergen_conflicts = conflicts
        result.add_error(
            f"Allergen violation: '{dish.name}' contains prohibited allergen(s): {', '.join(conflicts)}."
        )

    return result


def validate_order_total(user: User, total: float) -> ValidationResult:
    result = ValidationResult()
    budget_err = check_budget(total, user.budget)
    if budget_err:
        result.add_error(budget_err)

    if requires_high_value_confirmation(total):
        result.requires_high_value_confirm = True
        result.add_warning(
            f"High-value order: total ₹{total:.2f} exceeds ₹2,000. Explicit extra confirmation is required."
        )
    return result
