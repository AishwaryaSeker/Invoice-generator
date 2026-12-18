from io import BytesIO
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from app.config import settings
from app.models import Invoice, CompanyTemplate


CURRENCY_SYMBOLS = {"INR": "INR ", "USD": "$", "EUR": "EUR ", "GBP": "GBP "}


def build_invoice_pdf(invoice: Invoice, template: CompanyTemplate) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    brand_hex = template.brand_color if (template.brand_color or "").startswith("#") else "#0f766e"
    brand_color = colors.HexColor(brand_hex)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=brand_color,
        spaceAfter=4,
    )
    normal = ParagraphStyle("NormalClean", parent=styles["Normal"], fontSize=9.5, leading=13)
    muted = ParagraphStyle("Muted", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"))

    story = []

    # Header Row (Logo + Company Info + Invoice Meta)
    left_blocks = []
    if template.logo_url:
        logo_path = settings.UPLOAD_DIR.parent.parent / template.logo_url.lstrip("/")
        if logo_path.exists():
            try:
                img = Image(str(logo_path), width=32 * mm, height=18 * mm, kind="proportional")
                left_blocks.append(img)
            except Exception:
                pass
    left_blocks.append(Paragraph(f"<b>{template.company_name}</b>", styles["Heading3"]))
    left_blocks.append(Paragraph(template.address.replace("\n", "<br/>"), muted))
    left_blocks.append(Paragraph(f"{template.email} | {template.phone}", muted))
    if template.tax_id:
        left_blocks.append(Paragraph(f"Tax ID: {template.tax_id}", muted))

    meta_text = (
        f"<b>INVOICE</b><br/>"
        f"No: {invoice.invoice_number}<br/>"
        f"Date: {invoice.invoice_date}<br/>"
        f"Due: {invoice.due_date or '-'}<br/>"
        f"Status: {invoice.status.upper()}"
    )
    header_table = Table(
        [[left_blocks, Paragraph(meta_text, ParagraphStyle("RightMeta", parent=normal, alignment=2))]],
        colWidths=[105 * mm, 69 * mm],
    )
    header_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(header_table)
    story.append(Spacer(1, 8 * mm))

    # Bill To
    bill_to = f"<b>Bill To:</b> {invoice.customer_name}"
    if invoice.customer_email:
        bill_to += f"<br/>{invoice.customer_email}"
    if invoice.customer_address:
        bill_to += f"<br/>{invoice.customer_address.replace(chr(10), '<br/>')}"
    story.append(Paragraph(bill_to, normal))
    story.append(Spacer(1, 6 * mm))

    # Line Items Table
    sym = CURRENCY_SYMBOLS.get(invoice.currency, f"{invoice.currency} ")
    rows = [["Item", "Qty", "Unit Price", "Tax %", "Total"]]
    for item in invoice.items:
        rows.append([
            item.product_name,
            f"{item.quantity:g}",
            f"{sym}{item.unit_price:,.2f}",
            f"{item.tax_rate:g}%",
            f"{sym}{item.total_price:,.2f}",
        ])

    items_table = Table(rows, colWidths=[78 * mm, 18 * mm, 28 * mm, 18 * mm, 32 * mm])
    items_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), brand_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ALIGN", (0, 0), (0, -1), "LEFT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(items_table)
    story.append(Spacer(1, 6 * mm))

    # Totals Box
    totals_data = [
        ["Subtotal", f"{sym}{invoice.subtotal:,.2f}"],
        ["Tax", f"{sym}{invoice.tax_amount:,.2f}"],
        ["Discount", f"-{sym}{invoice.discount:,.2f}"],
        ["Grand Total", f"{sym}{invoice.grand_total:,.2f}"],
    ]
    totals_table = Table(totals_data, colWidths=[132 * mm, 42 * mm])
    totals_table.setStyle(
        TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, -1), (-1, -1), brand_color),
            ("LINEABOVE", (0, -1), (-1, -1), 1.2, brand_color),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(totals_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph(f"<b>Payment Terms:</b> {invoice.payment_terms}", muted))
    if template.bank_details:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(f"<b>Bank Details:</b> {template.bank_details.replace(chr(10), '<br/>')}", muted))

    doc.build(story)
    return buffer.getvalue()