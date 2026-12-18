import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.database import get_db
from app.models import ChatSession, User
from app.schemas import ChatRequest, ChatResponse, ExtractedInvoiceDraft
from app.services.ai_service import extract_invoice_from_chat

router = APIRouter(prefix="/chat", tags=["AI Chatbot"])


@router.post("", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = None
    if payload.session_id:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.session_id == payload.session_id, ChatSession.user_id == current_user.user_id)
            .first()
        )
    if not session:
        session = ChatSession(
            session_id=uuid.uuid4().hex,
            user_id=current_user.user_id,
            template_id=payload.template_id,
            messages=[],
        )
        db.add(session)

    messages = list(session.messages or [])
    messages.append({"role": "user", "content": payload.message})

    draft, reply = extract_invoice_from_chat(messages)
    messages.append({"role": "assistant", "content": reply})

    session.messages = messages
    session.extracted_draft = draft.model_dump()
    if payload.template_id:
        session.template_id = payload.template_id
    db.commit()
    db.refresh(session)

    return ChatResponse(
        session_id=session.session_id,
        reply=reply,
        extracted_draft=draft,
        messages=messages,
    )


@router.get("/{session_id}", response_model=ChatResponse)
def get_chat_history(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.session_id == session_id, ChatSession.user_id == current_user.user_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")

    draft = ExtractedInvoiceDraft(**(session.extracted_draft or {}))
    last_reply = next(
        (m["content"] for m in reversed(session.messages or []) if m["role"] == "assistant"),
        "Session loaded.",
    )
    return ChatResponse(
        session_id=session.session_id,
        reply=last_reply,
        extracted_draft=draft,
        messages=session.messages or [],
    )


@router.post("/{session_id}/confirm")
def confirm_chat_draft(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.session_id == session_id, ChatSession.user_id == current_user.user_id)
        .first()
    )
    if not session or not session.extracted_draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    session.confirmed = 1
    db.commit()
    return {"message": "Draft confirmed", "session_id": session_id, "draft": session.extracted_draft}