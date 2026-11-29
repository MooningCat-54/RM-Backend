from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
import re
import unicodedata

from database import get_db
import models


router = APIRouter(prefix="/api/catalog", tags=["Catalog"])


class CatalogModelCreate(BaseModel):
    name: str
    category: str
    brand: str | None = None
    variant: str | None = None
    mpn: str | None = None
    gtin: str | None = None
    aliases: str | None = None
    specifications: str | None = None

#ön yüzde görülücek olan kategoriler ve onlara ait önceden yazdığım json verisi
SEED_MODELS = [
    ("Apple", "iPhone 15", "phone", '{"storage":"128 GB","screen":"6.1 inç"}'),
    ("Apple", "iPhone 15 Pro", "phone", '{"storage":"128 GB","screen":"6.1 inç"}'),
    ("Samsung", "Galaxy S24", "phone", '{"storage":"256 GB","screen":"6.2 inç"}'),
    ("Apple", "MacBook Air M2", "laptop", '{"processor":"Apple M2","storage":"256 GB"}'),
    ("Lenovo", "ThinkPad T14", "laptop", '{"processor":"Intel","screen":"14 inç"}'),
    ("NVIDIA", "GeForce RTX 4070", "gpu", '{"memory":"12 GB"}'),
    ("NVIDIA", "GeForce RTX 4070 Super", "gpu", '{"memory":"12 GB"}'),
    ("AMD", "Ryzen 7 7800X3D", "cpu", '{"socket":"AM5"}'),
    ("Sony", "PlayStation 5", "game-console", '{"storage":"825 GB"}'),
    ("Microsoft", "Xbox Series X", "game-console", '{"storage":"1 TB"}'),
]

#kategori varsa doğrulanmış eğer devam et yoksa yenisini ekle
def ensure_catalog_seed(db: Session) -> None:
    for brand, name, category, specifications in SEED_MODELS:
        existing = (
            db.query(models.ProductModel)
            .filter(
                models.ProductModel.category == category,
                models.ProductModel.brand.ilike(brand),
                models.ProductModel.name.ilike(name),
            )
            .first()
        )
        if existing:
            existing.normalized_name = normalize_model_name(f"{brand} {name}")
            existing.verified = True
            existing.specifications = existing.specifications or specifications
        else:
            db.add(models.ProductModel(
                brand=brand,
                name=name,
                category=category,
                specifications=specifications,
                normalized_name=normalize_model_name(f"{brand} {name}"),
                verified=True,
            ))
    db.commit()

#model ismini traşlama
def normalize_model_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    normalized = "".join(character for character in normalized if not unicodedata.combining(character))
    normalized = normalized.lower().replace("-", " ").replace("_", " ")
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized

#modelleri getirme
@router.get("/models")
def get_catalog_models(
    category: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    ensure_catalog_seed(db)
    query = db.query(models.ProductModel)
    if category:
        query = query.filter(models.ProductModel.category == category)
    if q:
        search = f"%{q.strip()}%"
        query = query.filter(
            (models.ProductModel.brand.ilike(search))
            | (models.ProductModel.name.ilike(search))
            | (models.ProductModel.variant.ilike(search))
            | (models.ProductModel.mpn.ilike(search))
            | (models.ProductModel.normalized_name.ilike(f"%{normalize_model_name(q)}%"))
            | (models.ProductModel.aliases.ilike(search))
        )
    models_list = query.order_by(models.ProductModel.brand.asc(), models.ProductModel.name.asc()).all()
    return [
        {
            "id": item.id,
            "brand": item.brand,
            "name": item.name,
            "variant": item.variant,
            "mpn": item.mpn,
            "gtin": item.gtin,
            "aliases": item.aliases,
            "verified": bool(item.verified),
            "category": item.category,
            "specifications": item.specifications,
        }
        for item in models_list
    ]

#yeni model ekleme
@router.post("/models")
def create_catalog_model(data: CatalogModelCreate, db: Session = Depends(get_db)):
    name = data.name.strip()
    category = data.category.strip()
    if not name or not category:
        raise HTTPException(status_code=422, detail="Model adı ve kategori zorunludur.")

    existing = (
        db.query(models.ProductModel)
        .filter(
            models.ProductModel.category == category,
            models.ProductModel.name.ilike(name),
        )
        .first()
    )
    if existing:
        return {
            "id": existing.id,
            "brand": existing.brand,
            "name": existing.name,
            "variant": existing.variant,
            "mpn": existing.mpn,
            "gtin": existing.gtin,
            "aliases": existing.aliases,
            "verified": bool(existing.verified),
            "category": existing.category,
            "specifications": existing.specifications,
        }

    brand = (data.brand or "Bilinmeyen marka").strip()
    model = models.ProductModel(
        brand=brand,
        name=name,
        variant=data.variant,
        mpn=data.mpn,
        gtin=data.gtin,
        normalized_name=normalize_model_name(f"{brand} {name} {data.variant or ''}"),
        aliases=data.aliases,
        verified=False,
        category=category,
        specifications=data.specifications,
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return {
        "id": model.id,
        "brand": model.brand,
        "name": model.name,
        "variant": model.variant,
        "mpn": model.mpn,
        "gtin": model.gtin,
        "aliases": model.aliases,
        "verified": bool(model.verified),
        "category": model.category,
        "specifications": model.specifications,
    }
