from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


# Auth
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    user_id: int
    name: str
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# Templates
class TemplateCreate(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=180)
    address: str
    email: EmailStr
    phone: str
    tax_id: Optional[str] = None
    brand_color: str = "#0f766e"
    font_style: str = "Helvetica"
    bank_details: Optional[str] = None


class TemplateUpdate(BaseModel):
    company_name: Optional[str] = None
    address: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    tax_id: Optional[str] = None
    brand_color: Optional[str] = None
    font_style: Optional[str] = None
    bank_details: Optional[str] = None


class TemplateResponse(BaseModel):
    template_id: int
    user_id: int
    company_name: str
    logo_url: Optional[str]
    address: str
    email: str
    phone: str
    tax_id: Optional[str]
    brand_color: str
    font_style: str
    bank_details: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# Chatbot
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: Optional[str] = None
    template_id: Optional[int] = None


class ExtractedItem(BaseModel):
    product_name: str
    description: Optional[str] = None
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)
    tax_rate: float = Field(default=0.0, ge=0)


class ExtractedInvoiceDraft(BaseModel):
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_address: Optional[str] = None
    currency: str = "INR"
    discount: float = 0.0
    payment_terms: str = "Net 15"
    due_days: int = 15
    items: List[ExtractedItem] = []
    missing_fields: List[str] = []


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    extracted_draft: ExtractedInvoiceDraft
    messages: List[dict]


# Invoices
class InvoiceItemInput(BaseModel):
    product_name: str = Field(..., min_length=1)
    description: Optional[str] = None
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)
    tax_rate: float = Field(default=0.0, ge=0, le=100)


class InvoiceItemResponse(InvoiceItemInput):
    item_id: int
    total_price: float

    class Config:
        from_attributes = True


class InvoiceGenerateRequest(BaseModel):
    template_id: int
    customer_name: str = Field(..., min_length=1)
    customer_email: Optional[str] = None
    customer_address: Optional[str] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    currency: str = "INR"
    discount: float = Field(default=0.0, ge=0)
    payment_terms: str = "Net 15"
    status: str = "draft"
    items: List[InvoiceItemInput] = Field(..., min_length=1)


class InvoiceUpdateRequest(BaseModel):
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_address: Optional[str] = None
    due_date: Optional[date] = None
    currency: Optional[str] = None
    discount: Optional[float] = Field(default=None, ge=0)
    payment_terms: Optional[str] = None
    status: Optional[str] = None
    items: Optional[List[InvoiceItemInput]] = None


class InvoiceResponse(BaseModel):
    invoice_id: int
    template_id: int
    invoice_number: str
    customer_name: str
    customer_email: Optional[str]
    customer_address: Optional[str]
    invoice_date: date
    due_date: Optional[date]
    currency: str
    discount: float
    subtotal: float
    tax_amount: float
    grand_total: float
    payment_terms: str
    status: str
    created_at: datetime
    items: List[InvoiceItemResponse]

    class Config:
        from_attributes = True