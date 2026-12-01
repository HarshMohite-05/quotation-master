from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Sequence


def to_decimal(val: Any) -> Decimal:
    """Safely converts input to Decimal with 2 decimal places precision."""
    if val is None or val == "":
        return Decimal("0.00")
    cleaned = str(val).replace(",", "").replace("₹", "").replace("INR", "").strip()
    try:
        number = Decimal(cleaned)
        if not number.is_finite():
            return Decimal("0.00")
        return number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")



def calculate_line_item(
    quantity: Any,
    rate: Any,
    discount_percent: Any = "0.00",
    tax_percent: Any = "0.00",
) -> dict[str, Decimal]:
    """Calculates single line item financial values."""
    qty = to_decimal(quantity)
    rt = to_decimal(rate)
    disc_pct = to_decimal(discount_percent)
    tx_pct = to_decimal(tax_percent)

    gross = (qty * rt).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    discount_amount = ((gross * disc_pct) / Decimal("100.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    net_taxable = (gross - discount_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax_amount = ((net_taxable * tx_pct) / Decimal("100.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    total_line = (net_taxable + tax_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "quantity": qty,
        "rate": rt,
        "gross_amount": gross,
        "discount_percent": disc_pct,
        "discount_amount": discount_amount,
        "taxable_amount": net_taxable,
        "tax_percent": tx_pct,
        "tax_amount": tax_amount,
        "total_amount": total_line,
    }


def calculate_quotation_totals(
    items: Sequence[dict[str, Any]],
    overall_discount: Any = "0.00",
    additional_charges: Any = "0.00",
    default_tax_rate: Any = "0.00",
) -> dict[str, Any]:
    """Calculates overall quotation financial summary."""
    subtotal = Decimal("0.00")
    total_tax = Decimal("0.00")
    line_discounts = Decimal("0.00")

    calculated_items = []
    for item in items:
        qty = item.get("quantity", 1)
        rate = item.get("rate", 0)
        disc_pct = item.get("discount_percent", 0)
        tax_pct = item.get("tax_percent", default_tax_rate)

        res = calculate_line_item(qty, rate, disc_pct, tax_pct)
        subtotal += res["taxable_amount"]
        total_tax += res["tax_amount"]
        line_discounts += res["discount_amount"]

        calculated_items.append({**item, **res, "amount": str(res["taxable_amount"])})

    ov_disc = to_decimal(overall_discount)
    add_chg = to_decimal(additional_charges)

    taxable_after_ov_disc = max(Decimal("0.00"), subtotal - ov_disc)
    grand_pre_round = taxable_after_ov_disc + total_tax + add_chg

    grand_total_rounded = grand_pre_round.quantize(Decimal("1.00"), rounding=ROUND_HALF_UP)
    round_off = (grand_total_rounded - grand_pre_round).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return {
        "items": calculated_items,
        "subtotal": subtotal.quantize(Decimal("0.01")),
        "line_discounts": line_discounts.quantize(Decimal("0.01")),
        "overall_discount": ov_disc.quantize(Decimal("0.01")),
        "taxable_amount": taxable_after_ov_disc.quantize(Decimal("0.01")),
        "tax_amount": total_tax.quantize(Decimal("0.01")),
        "additional_charges": add_chg.quantize(Decimal("0.01")),
        "round_off": round_off,
        "grand_total": grand_total_rounded.quantize(Decimal("0.01")),
        "grand_total_in_words": amount_in_words_inr(grand_total_rounded),
        "formatted_grand_total": format_inr(grand_total_rounded),
    }


def format_inr(amount: Any, include_symbol: bool = True) -> str:
    """Formats a number in Indian currency style (e.g., ₹ 12,50,000.00)."""
    d = to_decimal(amount)
    is_neg = d < 0
    d_abs = abs(d)

    parts = f"{d_abs:.2f}".split(".")
    integer_part = parts[0]
    decimal_part = parts[1]

    if len(integer_part) <= 3:
        formatted_int = integer_part
    else:
        last3 = integer_part[-3:]
        rest = integer_part[:-3]
        chunks = []
        while len(rest) > 2:
            chunks.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            chunks.insert(0, rest)
        formatted_int = ",".join(chunks) + "," + last3

    res = f"{formatted_int}.{decimal_part}"
    if is_neg:
        res = f"-{res}"
    return f"₹ {res}" if include_symbol else res


def _two_digits_to_words(n: int) -> str:
    ones = [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ]
    tens = [
        "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
    ]
    if n < 20:
        return ones[n]
    else:
        t = tens[n // 10]
        o = ones[n % 10]
        return f"{t} {o}".strip() if o else t


def _three_digits_to_words(n: int) -> str:
    h = n // 100
    r = n % 100
    words = []
    if h > 0:
        words.append(f"{_two_digits_to_words(h)} Hundred")
    if r > 0:
        words.append(_two_digits_to_words(r))
    return " ".join(words)


def amount_in_words_inr(amount: Any) -> str:
    """Converts an amount into words using the Indian numbering system.

    Example: 1250000.00 -> 'Rupees Twelve Lakh Fifty Thousand Only'
    """
    d = to_decimal(amount)
    if d == 0:
        return "Rupees Zero Only"

    is_negative = d < 0
    total_paise = int((abs(d) * 100).to_integral_value(rounding=ROUND_HALF_UP))
    rupees = total_paise // 100
    paise = total_paise % 100

    parts = []

    # Indian system: Crores (10,000,000), Lakhs (100,000), Thousands (1,000), Hundreds (100)
    crores = rupees // 10000000
    rupees %= 10000000

    lakhs = rupees // 100000
    rupees %= 100000

    thousands = rupees // 1000
    rupees %= 1000

    if crores > 0:
        parts.append(f"{amount_in_words_inr(crores).replace('Rupees ', '').replace(' Only', '')} Crore")

    if lakhs > 0:
        parts.append(f"{_two_digits_to_words(lakhs)} Lakh")

    if thousands > 0:
        parts.append(f"{_two_digits_to_words(thousands)} Thousand")

    if rupees > 0:
        parts.append(_three_digits_to_words(rupees))

    rupee_text = " ".join(parts).strip()
    if not rupee_text:
        rupee_text = "Zero"

    res = f"Rupees {rupee_text}"

    if paise > 0:
        paise_text = _two_digits_to_words(paise)
        res += f" and {paise_text} Paise"

    res += " Only"
    if is_negative:
        res = f"Minus {res}"

    return res
