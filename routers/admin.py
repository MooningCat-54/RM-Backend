from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/api/admin", tags=["Admin"])

#herhangi bir yetkilendirme eklenmedi
class UserStatusUpdate(BaseModel):
    is_active: bool


class ReportStatusUpdate(BaseModel):
    status: Literal["pending", "reviewed", "dismissed"]


class ProductStatusUpdate(BaseModel):
    is_active: bool


def admin_user_response(user: models.Profile) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "email": user.email,
        "is_corporate": user.is_corporate,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def report_response(report: models.Report) -> dict:
    return {
        "id": report.id,
        "reporter_id": report.reporter_id,
        "target_type": report.target_type,
        "target_id": report.target_id,
        "reason": report.reason,
        "status": report.status,
        "created_at": report.created_at.isoformat() if report.created_at else None,
    }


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
        "is_active": product.is_active,
        "start_date": product.start_date.isoformat() if product.start_date else None,
    }


#id ye göre profilleri sıralama
@router.get("/users")
def get_admin_users(db: Session = Depends(get_db)):
    users = db.query(models.Profile).order_by(models.Profile.id.asc()).all()
    return [admin_user_response(user) for user in users]

#önden gelen userı idsine göre getirir
@router.patch("/users/{user_id}")
def update_admin_user(
    user_id: int,
    data: UserStatusUpdate,
    db: Session = Depends(get_db),
):
    user = db.query(models.Profile).filter(models.Profile.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")

    user.is_active = data.is_active
    db.commit()
    db.refresh(user)
    return admin_user_response(user)

#veri tabanından rapor getiricek ama şuan raporlama endpointi yok
@router.get("/reports")
def get_admin_reports(db: Session = Depends(get_db)):
    reports = db.query(models.Report).order_by(models.Report.created_at.desc()).all()
    return [report_response(report) for report in reports]

#id ye bakarak rapor getiriyor ama yok
@router.patch("/reports/{report_id}")
def update_admin_report(
    report_id: int,
    data: ReportStatusUpdate,
    db: Session = Depends(get_db),
):
    report = db.query(models.Report).filter(models.Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Rapor bulunamadı.")

    report.status = data.status
    db.commit()
    db.refresh(report)
    return report_response(report)

#id ye bakarak product getiriyor
@router.patch("/products/{product_id}")
def update_admin_product(
    product_id: int,
    data: ProductStatusUpdate,
    db: Session = Depends(get_db),
):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="İlan bulunamadı.")

    product.is_active = data.is_active
    db.commit()
    db.refresh(product)
    return product_response(product)
