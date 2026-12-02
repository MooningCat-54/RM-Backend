from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Literal, Optional
from database import get_db
import models
from models import ProductFavorite

router = APIRouter(prefix="/api/products", tags=["Products"])


class ProductCreate(BaseModel):
    user_id: int
    title: str
    content: str
    category: str
    start_price: float = Field(gt=0)
    condition: Optional[Literal["new", "used_good", "used_fair"]] = None
    stock_count: int = Field(default=1, ge=1)
    photo_url: Optional[str] = None
    original_model_id: Optional[int] = None


class ProductUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    start_price: Optional[float] = Field(default=None, gt=0)
    condition: Optional[Literal["new", "used_good", "used_fair"]] = None
    stock_count: Optional[int] = Field(default=None, ge=1)
    photo_url: Optional[str] = None
    is_active: Optional[bool] = None
    original_model_id: Optional[int] = None


def product_response(product: models.Product) -> dict:
    return {
        "id": product.id,
        "user_id": product.user_id,
        "title": product.title,
        "content": product.content,
        "category": product.category,
        "start_price": product.start_price,
        "condition": product.condition,
        "stock_count": product.stock_count,
        "photo_url": product.photo_url,
        "original_model_id": product.original_model_id,
        "seller_is_corporate": bool(product.owner.is_corporate) if product.owner else False,
        "is_active": product.is_active,
        "start_date": product.start_date.isoformat() if product.start_date else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_product(product_data: ProductCreate, db: Session = Depends(get_db)):
    user = db.query(models.Profile).filter(models.Profile.id == product_data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if product_data.original_model_id:
        model = db.query(models.ProductModel).filter(models.ProductModel.id == product_data.original_model_id).first()
        if not model:
            raise HTTPException(status_code=404, detail="Orijinal ürün modeli bulunamadı.")
        if model.category != product_data.category:
            raise HTTPException(status_code=422, detail="Orijinal model ilan kategorisiyle uyuşmuyor.")

    new_product = models.Product(
        user_id=product_data.user_id,
        title=product_data.title,
        content=product_data.content,
        category=product_data.category,
        start_price=product_data.start_price,
        condition=product_data.condition,
        stock_count=product_data.stock_count,
        photo_url=product_data.photo_url,
        original_model_id=product_data.original_model_id,
    )

    db.add(new_product)
    db.commit()
    db.refresh(new_product)

    return {
        "message": "Ürün ilanı başarıyla oluşturuldu.",
        "product_id": new_product.id,
        "title": new_product.title,
    }


@router.get("")
def get_products(db: Session = Depends(get_db)):
    products = (
        db.query(models.Product)
        .filter(models.Product.is_active.is_(True))
        .order_by(models.Product.id.desc())
        .all()
    )
    return [product_response(product) for product in products]


@router.get("/{product_id}/price-history")
def get_price_history(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")
    if not product.original_model_id:
        return {"model": None, "points": []}

    model = db.query(models.ProductModel).filter(models.ProductModel.id == product.original_model_id).first()
    history = (
        db.query(models.PriceHistory)
        .filter(models.PriceHistory.original_model_id == product.original_model_id)
        .order_by(models.PriceHistory.sold_at.asc())
        .all()
    )
    return {
        "model": {
            "id": model.id,
            "brand": model.brand,
            "name": model.name,
            "category": model.category,
        } if model else None,
        "points": [
            {
                "id": item.id,
                "sale_price": item.sale_price,
                "condition": item.condition,
                "sold_at": item.sold_at.isoformat() if item.sold_at else None,
            }
            for item in history
        ],
    }


@router.patch("/{product_id}")
def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db),
):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")

    updates = product_data.model_dump(exclude_unset=True)
    required_fields = {"title", "content", "category", "start_price", "stock_count"}
    if any(field in updates and updates[field] is None for field in required_fields):
        raise HTTPException(status_code=422, detail="İlan alanları boş bırakılamaz.")

    if "original_model_id" in updates and updates["original_model_id"] is not None:
        model = db.query(models.ProductModel).filter(models.ProductModel.id == updates["original_model_id"]).first()
        if not model:
            raise HTTPException(status_code=404, detail="Orijinal ürün modeli bulunamadı.")
        target_category = updates.get("category", product.category)
        if model.category != target_category:
            raise HTTPException(status_code=422, detail="Orijinal model ilan kategorisiyle uyuşmuyor.")

    for field, value in updates.items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)
    return product_response(product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")

    db.query(ProductFavorite).filter(ProductFavorite.product_id == product_id).delete(synchronize_session=False)
    db.delete(product)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)