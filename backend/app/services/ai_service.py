import json
import re
from typing import List, Tuple
from google import genai
from google.genai import types
from app.config import settings
from app.schemas import ExtractedInvoiceDraft, ExtractedItem

SYSTEM_PROMPT = """You are an invoice extraction assistant.
Extract structured invoice data from the conversation history.
Always return valid JSON matching this structure:
{
  "customer_name": string | null,
  "customer_email": string | null,
  "customer_address": string | null,
  "currency": "INR" | "USD" | "EUR" | "GBP",
  "discount": number,
  "payment_terms": string,
  "due_days": integer,
  "items": [{"product_name": string, "description": string | null, "quantity": number, "unit_price": number, "tax_rate": number}],
  "missing_fields": [string],
  "assistant_reply": string
}
If customer_name or items are missing/unclear, include them in missing_fields and ask a concise follow-up question in assistant_reply.
Never calculate grand totals; only extract line items, quantities, unit_prices, tax_rate, and discount.
"""


def _fallback_extract(messages: List[dict]) -> Tuple[ExtractedInvoiceDraft, str]:
    text = " ".join(m["content"] for m in messages if m["role"] == "user")
    currency = "INR" if ("₹" in text or "inr" in text.lower() or "rs" in text.lower()) else "USD"

    customer_match = re.search(r"\bto\s+([A-Z][A-Za-z0-9 &.,'-]{1,60}?)(?=\s+(?:at|for|with|net|\.)|$)", text)
    customer_name = customer_match.group(1).strip() if customer_match else None

    items: List[ExtractedItem] = []
    pattern = re.compile(
        r"(\d+(?:\.\d+)?)\s+(?:custom\s+)?([A-Za-z][A-Za-z0-9\s-]{1,40}?)\s+(?:for|@)\s*[₹$€£]?\s*(\d+(?:\.\d+)?)",
        re.IGNORECASE,
    )
    for match in pattern.finditer(text):
        qty = float(match.group(1))
        name = match.group(2).strip().title()
        price = float(match.group(3))
        items.append(ExtractedItem(product_name=name, quantity=qty, unit_price=price, tax_rate=0.0))

    missing = []
    if not customer_name:
        missing.append("customer_name")
    if not items:
        missing.append("items")

    draft = ExtractedInvoiceDraft(
        customer_name=customer_name,
        currency=currency,
        items=items,
        missing_fields=missing,
    )
    if missing:
        reply = f"I found {len(items)} item(s). Could you confirm: {', '.join(missing)}?"
    else:
        reply = f"Extracted {len(items)} item(s) for {customer_name} ({currency}). Review and click Confirm Invoice Details."
    return draft, reply


def extract_invoice_from_chat(messages: List[dict]) -> Tuple[ExtractedInvoiceDraft, str]:
    if not settings.AI_API_KEY:
        return _fallback_extract(messages)

    client = genai.Client(api_key=settings.AI_API_KEY)
    transcript = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)

    try:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=f"{SYSTEM_PROMPT}\n\nConversation:\n{transcript}",
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        data = json.loads(response.text)
        items = [ExtractedItem(**it) for it in data.get("items", []) if float(it.get("quantity", 0)) > 0]
        draft = ExtractedInvoiceDraft(
            customer_name=data.get("customer_name"),
            customer_email=data.get("customer_email"),
            customer_address=data.get("customer_address"),
            currency=data.get("currency") or "INR",
            discount=float(data.get("discount") or 0.0),
            payment_terms=data.get("payment_terms") or "Net 15",
            due_days=int(data.get("due_days") or 15),
            items=items,
            missing_fields=list(data.get("missing_fields") or []),
        )
        reply = data.get("assistant_reply") or "Draft updated. Please review and confirm."
        return draft, reply
    except Exception:
        return _fallback_extract(messages)