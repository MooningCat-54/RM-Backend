from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/api", tags=["Auth"])

#register olurken kullanılan form için model
class UserRegister(BaseModel):
    name: str
    email: str
    password: str
    is_corporate: bool = False
    privacy_notice_acknowledged: bool
    marketing_consent: bool = False

#login olurken kullanılan model
class UserLogin(BaseModel):
    email: str
    password: str

#çalışmayan ama veriyi almak için kullanılan model
class PasswordResetRequest(BaseModel):
    email: str

#kayıt oluşturma apisi
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(user_data: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.query(models.Profile).filter(
        or_(
            models.Profile.email == user_data.email,
            models.Profile.username == user_data.name,
        )
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="E-posta veya kullanıcı adı zaten kullanımda.",
        )

    if not user_data.privacy_notice_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kayıt bilgilendirmesini onaylamalısın.",
        )

    new_user = models.Profile(
        username=user_data.name,
        full_name=user_data.name,
        email=user_data.email,
        is_corporate=user_data.is_corporate,
        password=user_data.password,
    )
    db.add(new_user)
    db.flush()
    db.add(models.RegistrationConsent(
        user_id=new_user.id,
        consent_type="privacy_notice_acknowledged",
        document_version="registration-notice-draft-1",
    ))
    if user_data.marketing_consent:
        db.add(models.RegistrationConsent(
            user_id=new_user.id,
            consent_type="marketing_email",
            document_version="marketing-consent-1",
        ))
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Kayıt başarılı!",
        "user_id": new_user.id,
        "name": new_user.full_name,
        "email": new_user.email,
        "is_corporate": new_user.is_corporate,
    }

#login için
@router.post("/login")
def login_user(credentials: UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.Profile).filter(
        models.Profile.email == credentials.email,
        models.Profile.password == credentials.password,
    ).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta veya şifre hatalı!",
        )

    return {
        "message": "Giriş başarılı!",
        "user_id": user.id,
        "name": user.full_name,
        "email": user.email,
        "is_corporate": user.is_corporate,
    }

#şuan olmayan ve çalışmayan api
@router.post("/password-reset")
def request_password_reset(_: PasswordResetRequest):
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=":D bide şifre sıfırlamaylamı uğraşıcam.",
    )
