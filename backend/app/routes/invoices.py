from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.database import get_db
from app.models import CompanyTemplate, Invoice, InvoiceItem, User
from app.schemas import InvoiceGenerateRequest, InvoiceResponse, InvoiceUpdateRequest
from app.services.invoice_service import (
    calculate_invoice_totals,
    default_due_date,
    generate_unique_invoice_number,
)
from app.services.pdf_service import build_invoice_pdf

router = APIRouter(prefix="/invoices", tags=["Invoices"])


def _get_owned_invoice(invoice_id: int, user_id: int, db: Session) -> Invoice:
    inv = db.query(Invoice).filter(Invoice.invoice_id == invoice_id, Invoice.user_id == user_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return inv


@router.post("/generate", status_code=201)
def generate_invoice(
    payload: InvoiceGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = (
        db.query(CompanyTemplate)
        .filter(CompanyTemplate.template_id == payload.template_id, CompanyTemplate.user_id == current_user.user_id)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="Company template not found")

    inv_date = payload.invoice_date or date.today()
    due_dt = payload.due_date or default_due_date(inv_date, 15)
    subtotal, tax_amount, grand_total, computed_items = calculate_invoice_totals(payload.items, payload.discount)
    invoice_number = generate_unique_invoice_number(db)

    invoice = Invoice(
        user_id=current_user.user_id,
        template_id=tpl.template_id,
        invoice_number=invoice_number,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email,
        customer_address=payload.customer_address,
        invoice_date=inv_date,
        due_date=due_dt,
        currency=payload.currency.upper(),
        discount=payload.discount,
        subtotal=subtotal,
        tax_amount=tax_amount,
        grand_total=grand_total,
        payment_terms=payload.payment_terms,
        status=payload.status,
    )
    db.add(invoice)
    db.flush()

    for item_in, line_total in computed_items:
        db.add(
            InvoiceItem(
                invoice_id=invoice.invoice_id,
                product_name=item_in.product_name.strip(),
                description=item_in.description,
                quantity=item_in.quantity,
                unit_price=item_in.unit_price,
                tax_rate=item_in.tax_rate,
                total_price=line_total,
            )
        )

    db.commit()
    db.refresh(invoice)

    return {
        "message": "Invoice generated successfully",
        "invoice_id": invoice.invoice_id,
        "invoice_number": invoice.invoice_number,
        "subtotal": invoice.subtotal,
        "tax_amount": invoice.tax_amount,
        "discount": invoice.discount,
        "grand_total": invoice.grand_total,
        "status": invoice.status,
        "invoice": InvoiceResponse.model_validate(invoice),
    }


@router.get("", response_model=List[InvoiceResponse])
def list_invoices(
    search: Optional[str] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Invoice).filter(Invoice.user_id == current_user.user_id)
    if search:
        q = q.filter(Invoice.invoice_number.ilike(f"%{search.strip()}%"))
    if start_date:
        q = q.filter(Invoice.invoice_date >= start_date)
    if end_date:
        q = q.filter(Invoice.invoice_date <= end_date)
    return q.order_by(Invoice.created_at.desc()).all()


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _get_owned_invoice(invoice_id, current_user.user_id, db)


@router.put("/{invoice_id}", response_model=InvoiceResponse)
def update_invoice(
    invoice_id: int,
    payload: InvoiceUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = _get_owned_invoice(invoice_id, current_user.user_id, db)
    data = payload.model_dump(exclude_unset=True)

    for field in ["customer_name", "customer_email", "customer_address", "due_date", "currency", "payment_terms", "status"]:
        if field in data:
            setattr(invoice, field, data[field])

    if payload.items is not None:
        discount = data.get("discount", invoice.discount)
        subtotal, tax_amount, grand_total, computed_items = calculate_invoice_totals(payload.items, discount)
        invoice.discount = discount
        invoice.subtotal = subtotal
        invoice.tax_amount = tax_amount
        invoice.grand_total = grand_total

        invoice.items.clear()
        for item_in, line_total in computed_items:
            invoice.items.append(
                InvoiceItem(
                    product_name=item_in.product_name.strip(),
                    description=item_in.description,
                    quantity=item_in.quantity,
                    unit_price=item_in.unit_price,
                    tax_rate=item_in.tax_rate,
                    total_price=line_total,
                )
            )
    elif "discount" in data:
        from app.schemas import InvoiceItemInput
        items_input = [
            InvoiceItemInput(
                product_name=i.product_name,
                description=i.description,
                quantity=i.quantity,
                unit_price=i.unit_price,
                tax_rate=i.tax_rate,
            )
            for i in invoice.items
        ]
        subtotal, tax_amount, grand_total, _ = calculate_invoice_totals(items_input, data["discount"])
        invoice.discount = data["discount"]
        invoice.subtotal = subtotal
        invoice.tax_amount = tax_amount
        invoice.grand_total = grand_total

    db.commit()
    db.refresh(invoice)
    return invoice


@router.delete("/{invoice_id}")
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = _get_owned_invoice(invoice_id, current_user.user_id, db)
    if invoice.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft invoices can be deleted")
    db.delete(invoice)
    db.commit()
    return {"message": "Draft invoice deleted"}


@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = _get_owned_invoice(invoice_id, current_user.user_id, db)
    template = db.query(CompanyTemplate).filter(CompanyTemplate.template_id == invoice.template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    pdf_bytes = build_invoice_pdf(invoice, template)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{invoice.invoice_number}.pdf"'},
    )