"""Pricing engine — calculates prices with tiered discounts and volume breaks."""

from __future__ import annotations

from datetime import date
from typing import Any

from models.pricing import Discount, DiscountType, PriceSchedule, PriceTier


class PricingEngine:
    """Calculates effective prices based on schedules, tiers, and discounts."""

    def calculate_unit_price(self, schedule: PriceSchedule, quantity: int) -> float:
        """Calculate the effective unit price for a given quantity.

        If volume tiers are defined, uses the matching tier price.
        Otherwise, returns the base unit price.
        """
        if not schedule.tiers:
            return schedule.base_unit_price

        # Find the matching tier
        matched_tier = self._find_tier(schedule.tiers, quantity)
        if matched_tier is not None:
            return matched_tier.unit_price

        # Default to base price if no tier matches
        return schedule.base_unit_price

    def calculate_total(
        self,
        schedule: PriceSchedule,
        quantity: int,
        apply_discounts: bool = True,
        reference_date: date | None = None,
    ) -> dict[str, Any]:
        """Calculate the total price for a quantity, including discounts.

        Returns a breakdown dict with unit_price, subtotal, discounts, and total.
        """
        ref_date = reference_date or date.today()
        unit_price = self.calculate_unit_price(schedule, quantity)
        subtotal = unit_price * quantity

        discount_details: list[dict[str, Any]] = []
        total_discount = 0.0

        if apply_discounts and schedule.discounts:
            for disc in schedule.discounts:
                if not self._is_discount_valid(disc, ref_date):
                    continue
                amount = self._apply_discount(disc, subtotal, unit_price, quantity)
                if amount > 0:
                    total_discount += amount
                    discount_details.append({
                        "type": disc.discount_type.value,
                        "description": disc.description,
                        "amount": round(amount, 2),
                    })

        total = max(subtotal - total_discount, 0.0)

        return {
            "item_id": schedule.item_id,
            "quantity": quantity,
            "unit_price": round(unit_price, 2),
            "subtotal": round(subtotal, 2),
            "discounts": discount_details,
            "total_discount": round(total_discount, 2),
            "total": round(total, 2),
            "currency": schedule.currency,
        }

    def _find_tier(self, tiers: list[PriceTier], quantity: int) -> PriceTier | None:
        """Find the price tier matching the given quantity."""
        for tier in sorted(tiers, key=lambda t: t.min_quantity):
            max_qty = tier.max_quantity if tier.max_quantity is not None else float("inf")
            if tier.min_quantity <= quantity <= max_qty:
                return tier
        return None

    def _is_discount_valid(self, discount: Discount, reference_date: date) -> bool:
        """Check if a discount is valid on the given date."""
        if discount.valid_from and reference_date < discount.valid_from:
            return False
        if discount.valid_until and reference_date > discount.valid_until:
            return False
        return True

    def _apply_discount(self, discount: Discount, subtotal: float, unit_price: float, quantity: int) -> float:
        """Calculate the discount amount."""
        if discount.discount_type == DiscountType.PERCENTAGE:
            return subtotal * (discount.value / 100.0)
        elif discount.discount_type == DiscountType.FIXED_AMOUNT:
            return discount.value
        elif discount.discount_type == DiscountType.EARLY_PAYMENT:
            return subtotal * (discount.value / 100.0)
        elif discount.discount_type == DiscountType.VOLUME:
            # Volume discount only kicks in above min tier
            return subtotal * (discount.value / 100.0)
        elif discount.discount_type in (DiscountType.LOYALTY, DiscountType.PROMOTIONAL):
            return subtotal * (discount.value / 100.0)
        return 0.0
