from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/api/purchase-requests", tags=["Purchase Requests"])


class PurchaseRequestCreate(BaseModel):
    user_id: int
    title: str = Field(min_length=3, max_length=160)
    content: str = Field(min_length=1)
    category: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1)
    max_budget: Optional[float] = Field(default=None, gt=0)
    condition_preference: Literal["any", "new", "used"] = "any"
    delivery_location: Optional[str] = None
    required_by: Optional[date] = None
    invoice_required: bool = False


def purchase_request_response(request: models.PurchaseRequest) -> dict:
    return {
        "id": request.id,
        "user_id": request.user_id,
        "title": request.title,
        "content": request.content,
        "category": request.category,
        "quantity": request.quantity,
        "max_budget": request.max_budget,
        "condition_preference": request.condition_preference,
        "delivery_location": request.delivery_location,
        "required_by": request.required_by.isoformat() if request.required_by else None,
        "invoice_required": request.invoice_required,
        "requester_is_corporate": bool(request.owner.is_corporate) if request.owner else False,
        "is_active": request.is_active,
        "start_date": request.start_date.isoformat() if request.start_date else None,
    }


@router.get("")
def get_purchase_requests(
    user_id: Optional[int] = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = db.query(models.PurchaseRequest).join(models.Profile)
    if user_id is not None:
        query = query.filter(models.PurchaseRequest.user_id == user_id)
    else:
        query = query.filter(
            models.PurchaseRequest.is_active.is_(True),
            models.Profile.is_active.is_(True),
        )
    requests = query.order_by(models.PurchaseRequest.id.desc()).all()
    return [purchase_request_response(request) for request in requests]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_purchase_request(
    request_data: PurchaseRequestCreate,
    db: Session = Depends(get_db),
):
    user = db.query(models.Profile).filter(models.Profile.id == request_data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")

    request = models.PurchaseRequest(
        user_id=user.id,
        title=request_data.title.strip(),
        content=request_data.content.strip(),
        category=request_data.category,
        quantity=request_data.quantity,
        max_budget=request_data.max_budget,
        condition_preference=request_data.condition_preference,
        delivery_location=request_data.delivery_location,
        required_by=request_data.required_by,
        invoice_required=request_data.invoice_required if user.is_corporate else False,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return purchase_request_response(request)


@router.patch("/{request_id}/status")
def update_purchase_request_status(
    request_id: int,
    is_active: bool,
    user_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    request = db.query(models.PurchaseRequest).filter(models.PurchaseRequest.id == request_id).first()
    if not request or request.user_id != user_id:
        raise HTTPException(status_code=404, detail="Alım talebi bulunamadı.")
    request.is_active = is_active
    db.commit()
    db.refresh(request)
    return purchase_request_response(request)
