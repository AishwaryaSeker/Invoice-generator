from datetime import date, timedelta
from typing import List, Tuple
from sqlalchemy.orm import Session
from app.models import Invoice
from app.schemas import InvoiceItemInput


def generate_unique_invoice_number(db: Session) -> str:
    year = date.today().year
    prefix = f"INV-{year}-"
    existing = (
        db.query(Invoice.invoice_number)
        .filter(Invoice.invoice_number.like(f"{prefix}%"))
        .order_by(Invoice.invoice_id.desc())
        .first()
    )
    next_seq = 1
    if existing and existing[0]:
        try:
            next_seq = int(existing[0].split("-")[-1]) + 1
        except ValueError:
            next_seq = db.query(Invoice).count() + 1
    return f"{prefix}{next_seq:03d}"


def calculate_invoice_totals(
    items: List[InvoiceItemInput], discount: float = 0.0
) -> Tuple[float, float, float, List[Tuple[InvoiceItemInput, float]]]:
    subtotal = 0.0
    total_tax = 0.0
    computed_items: List[Tuple[InvoiceItemInput, float]] = []

    for item in items:
        line_base = round(float(item.quantity) * float(item.unit_price), 2)
        line_tax = round(line_base * (float(item.tax_rate) / 100.0), 2)
        line_total = round(line_base + line_tax, 2)
        subtotal = round(subtotal + line_base, 2)
        total_tax = round(total_tax + line_tax, 2)
        computed_items.append((item, line_total))

    safe_discount = max(0.0, min(round(float(discount), 2), subtotal + total_tax))
    grand_total = round(max(0.0, subtotal + total_tax - safe_discount), 2)
    return subtotal, total_tax, grand_total, computed_items


def default_due_date(invoice_date: date, days: int = 15) -> date:
    return invoice_date + timedelta(days=max(0, days))