"""Tests for the pricing engine."""

from datetime import date

import pytest

from engine.pricing_engine import PricingEngine
from models.pricing import Discount, DiscountType, PriceSchedule, PriceTier


@pytest.fixture
def engine():
    return PricingEngine()


@pytest.fixture
def basic_schedule():
    return PriceSchedule(
        contract_id="CTR-TEST",
        item_id="ITEM-001",
        item_description="Widget",
        base_unit_price=10.00,
        currency="USD",
    )


@pytest.fixture
def tiered_schedule():
    return PriceSchedule(
        contract_id="CTR-TEST",
        item_id="ITEM-002",
        item_description="Bulk Widget",
        base_unit_price=10.00,
        tiers=[
            PriceTier(min_quantity=1, max_quantity=99, unit_price=10.00),
            PriceTier(min_quantity=100, max_quantity=499, unit_price=8.50),
            PriceTier(min_quantity=500, max_quantity=None, unit_price=7.00),
        ],
    )


@pytest.fixture
def discounted_schedule():
    return PriceSchedule(
        contract_id="CTR-TEST",
        item_id="ITEM-003",
        base_unit_price=20.00,
        discounts=[
            Discount(
                discount_type=DiscountType.PERCENTAGE,
                value=10.0,
                description="10% volume discount",
            ),
        ],
    )


class TestBasicPricing:
    def test_basic_unit_price(self, engine, basic_schedule):
        price = engine.calculate_unit_price(basic_schedule, quantity=5)
        assert price == 10.00

    def test_basic_total(self, engine, basic_schedule):
        result = engine.calculate_total(basic_schedule, quantity=5)
        assert result["unit_price"] == 10.00
        assert result["subtotal"] == 50.00
        assert result["total"] == 50.00
        assert result["currency"] == "USD"


class TestTieredPricing:
    def test_first_tier(self, engine, tiered_schedule):
        price = engine.calculate_unit_price(tiered_schedule, quantity=50)
        assert price == 10.00

    def test_second_tier(self, engine, tiered_schedule):
        price = engine.calculate_unit_price(tiered_schedule, quantity=200)
        assert price == 8.50

    def test_third_tier(self, engine, tiered_schedule):
        price = engine.calculate_unit_price(tiered_schedule, quantity=1000)
        assert price == 7.00

    def test_tiered_total(self, engine, tiered_schedule):
        result = engine.calculate_total(tiered_schedule, quantity=200)
        assert result["unit_price"] == 8.50
        assert result["subtotal"] == 1700.00
        assert result["total"] == 1700.00


class TestDiscounts:
    def test_percentage_discount(self, engine, discounted_schedule):
        result = engine.calculate_total(discounted_schedule, quantity=10)
        assert result["subtotal"] == 200.00
        assert result["total_discount"] == 20.00
        assert result["total"] == 180.00
        assert len(result["discounts"]) == 1

    def test_no_discount_when_disabled(self, engine, discounted_schedule):
        result = engine.calculate_total(discounted_schedule, quantity=10, apply_discounts=False)
        assert result["total_discount"] == 0.0
        assert result["total"] == 200.00

    def test_date_expired_discount(self, engine):
        schedule = PriceSchedule(
            contract_id="CTR-TEST",
            item_id="ITEM-004",
            base_unit_price=100.00,
            discounts=[
                Discount(
                    discount_type=DiscountType.PROMOTIONAL,
                    value=20.0,
                    description="Expired promo",
                    valid_until=date(2020, 1, 1),
                ),
            ],
        )
        result = engine.calculate_total(schedule, quantity=1)
        assert result["total_discount"] == 0.0
        assert result["total"] == 100.00
