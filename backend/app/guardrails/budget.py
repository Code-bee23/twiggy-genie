from __future__ import annotations

from typing import Optional

from app.core.config import settings


def check_budget(total: float, user_budget: Optional[float]) -> Optional[str]:
    """Return an error message if total exceeds the user's configured budget."""
    if user_budget is None:
        return None
    if total > float(user_budget) + 1e-6:
        return (
            f"Budget violation: order total ₹{total:.2f} exceeds your configured "
            f"budget of ₹{float(user_budget):.2f}."
        )
    return None


def requires_high_value_confirmation(total: float) -> bool:
    """Return True when total exceeds the high-value threshold (default ₹2,000)."""
    return total > float(settings.high_value_threshold)
