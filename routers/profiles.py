from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from models import Profile

router = APIRouter(prefix="/profiles", tags=["profiles"])


class ProfileUpdate(BaseModel):
    username: str | None = None
    full_name: str | None = None
    phone: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str


def profile_response(profile: Profile) -> dict:
    return {
        "id": profile.id,
        "username": profile.username,
        "full_name": profile.full_name,
        "email": profile.email,
        "phone": profile.phone,
        "avatar_url": profile.avatar_url,
        "banner_url": profile.banner_url,
        "bio": profile.bio,
        "is_corporate": profile.is_corporate,
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
    }


@router.get("/{user_id}")
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    profile = db.query(Profile).filter(Profile.id == user_id).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kullanıcı profili bulunamadı.",
        )

    return profile_response(profile)

@router.get("")
def get_all_profiles(db: Session = Depends(get_db)):
    return [profile_response(profile) for profile in db.query(Profile).all()]


@router.patch("/{user_id}")
def update_user_profile(
    user_id: int,
    profile_data: ProfileUpdate,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    updates = profile_data.model_dump(exclude_unset=True)
    if any(updates.get(field) is None for field in ("username", "full_name") if field in updates):
        raise HTTPException(status_code=422, detail="Kullanıcı adı ve tam ad boş bırakılamaz.")

    username = updates.get("username")
    if username and db.query(Profile).filter(
        Profile.username == username,
        Profile.id != user_id,
    ).first():
        raise HTTPException(status_code=409, detail="Kullanıcı adı zaten kullanımda.")

    for field, value in updates.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile_response(profile)


@router.patch("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def update_user_password(
    user_id: int,
    password_data: PasswordUpdate,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    profile.password = password_data.new_password
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)