from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/api/bids", tags=["Bids"])

#klasik form verilerini alabilelim diye olan modeller
class CreateBidRequest(BaseModel):
    product_id: int
    user_id: int
    amount: float = Field(gt=0)
    message: Optional[str] = None


class AcceptBidRequest(BaseModel):
    seller_id: int

#mezat sayfası için
def bid_response(bid: models.Bid) -> dict:
    return {
        "id": bid.id,
        "product_id": bid.product_id,
        "user_id": bid.user_id,
        "amount": bid.amount,
        "message": bid.message,
        "created_at": bid.created_at.isoformat() if bid.created_at else None,
        "status": bid.status,
    }

#product sayfası için
def product_response(product: models.Product) -> dict:
    return {
        "id": product.id,
        "user_id": product.user_id,
        "title": product.title,
        "content": product.content,
        "category": product.category,
        "start_price": product.start_price,
        "stock_count": product.stock_count,
        "photo_url": product.photo_url,
        "original_model_id": product.original_model_id,
        "seller_is_corporate": bool(product.owner.is_corporate) if product.owner else False,
        "is_active": product.is_active,
        "start_date": product.start_date.isoformat() if product.start_date else None,
    }

#mezata teklif vermek için
@router.post("", status_code=status.HTTP_201_CREATED)
def create_bid(bid_data: CreateBidRequest, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == bid_data.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Ürün bulunamadı.")
    if not product.is_active:
        raise HTTPException(status_code=400, detail="Bu ilan artık tekliflere kapalı.")
    if product.owner and product.owner.is_corporate:
        raise HTTPException(status_code=400, detail="Kurumsal ilanlarda teklif verilemez.")

    user = db.query(models.Profile).filter(models.Profile.id == bid_data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")

    new_bid = models.Bid(
        user_id=bid_data.user_id,
        product_id=bid_data.product_id,
        amount=bid_data.amount,
        message=bid_data.message,
        status="pending",
    )
    db.add(new_bid)
    db.commit()
    db.refresh(new_bid)

    return {
        "message": "Teklif başarıyla oluşturuldu.",
        "bid_id": new_bid.id,
        "amount": new_bid.amount,
    }

#mezata vereilen teklifleri almak için
@router.get("/{product_id}")
def get_bids_by_product(product_id: int, db: Session = Depends(get_db)):
    bids = (
        db.query(models.Bid)
        .filter(models.Bid.product_id == product_id)
        .order_by(models.Bid.created_at.desc())
        .all()
    )
    return [bid_response(bid) for bid in bids]

#bid kabul etmek için kullanıcı id sine bakmak
@router.post("/{bid_id}/accept")
def accept_bid(
    bid_id: int,
    _: AcceptBidRequest,
    db: Session = Depends(get_db),
):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Teklif bulunamadı.")

    product = db.query(models.Product).filter(models.Product.id == bid.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")
    if not product.is_active:
        raise HTTPException(status_code=400, detail="Bu ilan için teklif kabul edilemiyor.")

    bids = db.query(models.Bid).filter(models.Bid.product_id == product.id).all()
    for product_bid in bids:
        product_bid.status = "accepted" if product_bid.id == bid.id else "not_selected"

    product.is_active = False
    if product.original_model_id:
        db.add(models.PriceHistory(
            original_model_id=product.original_model_id,
            product_id=product.id,
            sale_price=bid.amount,
            condition=None,
        ))
    db.commit()
    db.refresh(bid)
    db.refresh(product)
    return {
        "accepted_bid": bid_response(bid),
        "product": product_response(product),
    }
