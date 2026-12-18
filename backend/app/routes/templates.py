import uuid
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import CompanyTemplate, User
from app.schemas import TemplateCreate, TemplateResponse, TemplateUpdate

router = APIRouter(prefix="/templates", tags=["Company Templates"])
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def _get_owned_template(template_id: int, user_id: int, db: Session) -> CompanyTemplate:
    tpl = (
        db.query(CompanyTemplate)
        .filter(CompanyTemplate.template_id == template_id, CompanyTemplate.user_id == user_id)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    return tpl


@router.post("", response_model=TemplateResponse, status_code=201)
def create_template(
    payload: TemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = CompanyTemplate(user_id=current_user.user_id, **payload.model_dump())
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl


@router.get("", response_model=List[TemplateResponse])
def list_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(CompanyTemplate)
        .filter(CompanyTemplate.user_id == current_user.user_id)
        .order_by(CompanyTemplate.created_at.desc())
        .all()
    )


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _get_owned_template(template_id, current_user.user_id, db)


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: int,
    payload: TemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = _get_owned_template(template_id, current_user.user_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tpl, field, value)
    db.commit()
    db.refresh(tpl)
    return tpl


@router.delete("/{template_id}")
def delete_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = _get_owned_template(template_id, current_user.user_id, db)
    db.delete(tpl)
    db.commit()
    return {"message": "Template deleted"}


@router.post("/{template_id}/logo", response_model=TemplateResponse)
async def upload_logo(
    template_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = _get_owned_template(template_id, current_user.user_id, db)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, or WEBP logos are allowed")

    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Logo must be under 2MB")

    filename = f"tpl_{template_id}_{uuid.uuid4().hex[:10]}{ext}"
    save_path = settings.UPLOAD_DIR / filename
    save_path.write_bytes(content)

    tpl.logo_url = f"/uploads/logos/{filename}"
    db.commit()
    db.refresh(tpl)
    return tpl