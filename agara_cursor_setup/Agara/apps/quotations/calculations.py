from decimal import Decimal, ROUND_HALF_UP


def calculate_line_amount(*, quantity, rate):
    return (Decimal(quantity) * Decimal(rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_version_totals(*, line_amounts, discount, tax_rate):
    subtotal = sum(line_amounts, Decimal("0.00"))
    discount = Decimal(discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax_rate = Decimal(tax_rate)

    taxable_base = subtotal - discount
    if taxable_base < Decimal("0.00"):
        taxable_base = Decimal("0.00")

    tax_amount = (taxable_base * tax_rate / Decimal("100")).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    grand_total = (subtotal - discount + tax_amount).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    if grand_total < Decimal("0.00"):
        grand_total = Decimal("0.00")

    return {
        "subtotal": subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "tax_amount": tax_amount,
        "grand_total": grand_total,
    }
