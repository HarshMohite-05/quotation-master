from decimal import Decimal
import pytest

from services.calculations import (
    amount_in_words_inr,
    calculate_line_item,
    calculate_quotation_totals,
    format_inr,
    to_decimal,
)


def test_to_decimal():
    assert to_decimal("1,25,000.50") == Decimal("125000.50")
    assert to_decimal("₹ 5,000") == Decimal("5000.00")
    assert to_decimal("") == Decimal("0.00")
    assert to_decimal(None) == Decimal("0.00")
    assert to_decimal(1500) == Decimal("1500.00")


def test_calculate_line_item():
    # 2 units @ 10,000 each with 10% discount and 18% GST
    res = calculate_line_item(quantity=2, rate=10000, discount_percent=10, tax_percent=18)
    assert res["gross_amount"] == Decimal("20000.00")
    assert res["discount_amount"] == Decimal("2000.00")
    assert res["taxable_amount"] == Decimal("18000.00")
    assert res["tax_amount"] == Decimal("3240.00")
    assert res["total_amount"] == Decimal("21240.00")


def test_calculate_quotation_totals():
    items = [
        {"quantity": 1, "rate": 500000, "discount_percent": 0, "tax_percent": 18},
        {"quantity": 2, "rate": 50000, "discount_percent": 5, "tax_percent": 18},
    ]
    # Item 1: taxable 500,000, tax 90,000
    # Item 2: gross 100,000 - 5% disc = 95,000, tax 17,100
    # Total taxable: 595,000
    # Total tax: 107,100
    totals = calculate_quotation_totals(items, overall_discount=10000, additional_charges=5000)
    assert totals["subtotal"] == Decimal("595000.00")
    assert totals["taxable_amount"] == Decimal("585000.00")
    assert totals["tax_amount"] == Decimal("107100.00")
    assert totals["additional_charges"] == Decimal("5000.00")
    # Grand total: 585000 + 107100 + 5000 = 697,100.00
    assert totals["grand_total"] == Decimal("697100.00")
    assert "Six Lakh Ninety Seven Thousand One Hundred" in totals["grand_total_in_words"]


def test_format_inr():
    assert format_inr(1250000) == "₹ 12,50,000.00"
    assert format_inr(1000) == "₹ 1,000.00"
    assert format_inr(99) == "₹ 99.00"
    assert format_inr(10543210.50) == "₹ 1,05,43,210.50"


def test_amount_in_words_inr():
    assert amount_in_words_inr(0) == "Rupees Zero Only"
    assert amount_in_words_inr(1250000) == "Rupees Twelve Lakh Fifty Thousand Only"
    assert amount_in_words_inr(10000000) == "Rupees One Crore Only"
    assert amount_in_words_inr(25000050) == "Rupees Two Crore Fifty Lakh Fifty Only"
    assert amount_in_words_inr(150.75) == "Rupees One Hundred Fifty and Seventy Five Paise Only"


def test_non_finite_amounts_do_not_crash_draft_calculations():
    from services.calculations import to_decimal, format_inr, amount_in_words_inr
    for value in ["NaN", "Infinity", "-Infinity", float("nan"), float("inf")]:
        assert to_decimal(value) == 0
        assert format_inr(value) == "₹ 0.00"
        assert amount_in_words_inr(value) == "Rupees Zero Only"
