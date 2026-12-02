from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from database import get_db
from models import Product, ProductFavorite, Profile, ProfileFollow, StoreRating

router = APIRouter(prefix="/profiles", tags=["profiles"])


class ProfileUpdate(BaseModel):
    username: str | None = None
    full_name: str | None = None
    phone: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    store_address: str | None = Field(default=None, max_length=300)


class StoreRatingCreate(BaseModel):
    rater_id: int
    rating: int = Field(ge=1, le=5)


class ProfileFollowCreate(BaseModel):
    follower_id: int


class ProductFavoritesUpdate(BaseModel):
    product_ids: list[int] = Field(max_length=500)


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
        "store_address": profile.store_address,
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
    if "store_address" in updates and not profile.is_corporate:
        raise HTTPException(status_code=422, detail="Mağaza adresi yalnızca kurumsal hesaplarda kullanılabilir.")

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


def profile_rating_summary(profile_id: int, db: Session, rater_id: int | None = None) -> dict:
    average, count = db.query(
        func.avg(StoreRating.rating),
        func.count(StoreRating.id),
    ).filter(StoreRating.store_id == profile_id).one()
    existing_rating = None
    if rater_id is not None:
        existing_rating = db.query(StoreRating.rating).filter(
            StoreRating.store_id == profile_id,
            StoreRating.rater_id == rater_id,
        ).scalar()

    return {
        "average": round(float(average), 1) if average is not None else 0,
        "count": count,
        "user_rating": existing_rating,
    }


@router.get("/{user_id}/ratings")
def get_profile_ratings(
    user_id: int,
    rater_id: int | None = None,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    return profile_rating_summary(user_id, db, rater_id)


@router.post("/{user_id}/ratings")
def submit_profile_rating(
    user_id: int,
    rating_data: StoreRatingCreate,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Puanlanacak kullanıcı bulunamadı.")

    rater = db.query(Profile).filter(Profile.id == rating_data.rater_id).first()
    if not rater:
        raise HTTPException(status_code=404, detail="Puan veren kullanıcı bulunamadı.")
    if rater.id == profile.id:
        raise HTTPException(status_code=422, detail="Kendi profilini puanlayamazsın.")

    existing_rating = db.query(StoreRating).filter(
        StoreRating.store_id == profile.id,
        StoreRating.rater_id == rater.id,
    ).first()
    if existing_rating:
        existing_rating.rating = rating_data.rating
    else:
        db.add(StoreRating(
            store_id=profile.id,
            rater_id=rater.id,
            rating=rating_data.rating,
        ))

    db.commit()
    return profile_rating_summary(profile.id, db, rater.id)


@router.get("/{user_id}/follow")
def get_profile_follow_status(
    user_id: int,
    follower_id: int | None = None,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    followers_count = db.query(func.count(ProfileFollow.id)).filter(
        ProfileFollow.followed_id == user_id,
    ).scalar()
    is_following = False
    if follower_id is not None:
        is_following = db.query(ProfileFollow.id).filter(
            ProfileFollow.followed_id == user_id,
            ProfileFollow.follower_id == follower_id,
        ).first() is not None

    return {"following": is_following, "followers_count": followers_count}


@router.get("/{user_id}/following")
def get_followed_profiles(user_id: int, db: Session = Depends(get_db)):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    followed_profiles = db.query(Profile).join(
        ProfileFollow,
        ProfileFollow.followed_id == Profile.id,
    ).filter(
        ProfileFollow.follower_id == user_id,
    ).order_by(ProfileFollow.id.desc()).all()

    return [profile_response(followed_profile) for followed_profile in followed_profiles]


@router.get("/{user_id}/favorites")
def get_favorite_products(user_id: int, db: Session = Depends(get_db)):
    if not db.query(Profile.id).filter(Profile.id == user_id).first():
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    product_ids = db.query(ProductFavorite.product_id).join(
        Product,
        Product.id == ProductFavorite.product_id,
    ).filter(
        ProductFavorite.user_id == user_id,
        Product.is_active.is_(True),
    ).order_by(ProductFavorite.created_at.desc(), ProductFavorite.id.desc()).all()
    return {"product_ids": [product_id for (product_id,) in product_ids]}


@router.post("/{user_id}/favorites")
def add_favorite_products(
    user_id: int,
    favorites_data: ProductFavoritesUpdate,
    db: Session = Depends(get_db),
):
    if not db.query(Profile.id).filter(Profile.id == user_id).first():
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")
    if any(product_id < 1 for product_id in favorites_data.product_ids):
        raise HTTPException(status_code=422, detail="Ürün numarası geçersiz.")

    requested_ids = list(dict.fromkeys(favorites_data.product_ids))
    if requested_ids:
        existing_products = {
            product_id
            for (product_id,) in db.query(Product.id).filter(
                Product.id.in_(requested_ids),
                Product.is_active.is_(True),
            ).all()
        }
        ignored_product_ids = [product_id for product_id in requested_ids if product_id not in existing_products]
        existing_favorite_ids = {
            product_id
            for (product_id,) in db.query(ProductFavorite.product_id).filter(
                ProductFavorite.user_id == user_id,
                ProductFavorite.product_id.in_(existing_products),
            ).all()
        } if existing_products else set()

        db.add_all(
            ProductFavorite(user_id=user_id, product_id=product_id)
            for product_id in existing_products - existing_favorite_ids
        )
        db.commit()
    else:
        ignored_product_ids = []

    saved_product_ids = db.query(ProductFavorite.product_id).join(
        Product,
        Product.id == ProductFavorite.product_id,
    ).filter(
        ProductFavorite.user_id == user_id,
        Product.is_active.is_(True),
    ).order_by(ProductFavorite.created_at.desc(), ProductFavorite.id.desc()).all()
    return {
        "product_ids": [product_id for (product_id,) in saved_product_ids],
        "ignored_product_ids": ignored_product_ids,
    }


@router.delete("/{user_id}/favorites/{product_id}")
def remove_favorite_product(user_id: int, product_id: int, db: Session = Depends(get_db)):
    if not db.query(Profile.id).filter(Profile.id == user_id).first():
        raise HTTPException(status_code=404, detail="Kullanıcı profili bulunamadı.")

    db.query(ProductFavorite).filter(
        ProductFavorite.user_id == user_id,
        ProductFavorite.product_id == product_id,
    ).delete(synchronize_session=False)
    db.commit()
    return {"product_id": product_id, "favorite": False}


@router.post("/{user_id}/follow", status_code=status.HTTP_201_CREATED)
def follow_profile(
    user_id: int,
    follow_data: ProfileFollowCreate,
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Takip edilecek profil bulunamadı.")
    if not db.query(Profile).filter(Profile.id == follow_data.follower_id).first():
        raise HTTPException(status_code=404, detail="Takip eden kullanıcı bulunamadı.")
    if user_id == follow_data.follower_id:
        raise HTTPException(status_code=422, detail="Kendi profilini takip edemezsin.")

    follow = db.query(ProfileFollow).filter(
        ProfileFollow.followed_id == user_id,
        ProfileFollow.follower_id == follow_data.follower_id,
    ).first()
    if not follow:
        db.add(ProfileFollow(followed_id=user_id, follower_id=follow_data.follower_id))
        db.commit()

    followers_count = db.query(func.count(ProfileFollow.id)).filter(
        ProfileFollow.followed_id == user_id,
    ).scalar()
    return {"following": True, "followers_count": followers_count}


@router.delete("/{user_id}/follow")
def unfollow_profile(
    user_id: int,
    follower_id: int,
    db: Session = Depends(get_db),
):
    follow = db.query(ProfileFollow).filter(
        ProfileFollow.followed_id == user_id,
        ProfileFollow.follower_id == follower_id,
    ).first()
    if follow:
        db.delete(follow)
        db.commit()

    followers_count = db.query(func.count(ProfileFollow.id)).filter(
        ProfileFollow.followed_id == user_id,
    ).scalar()
    return {"following": False, "followers_count": followers_count}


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