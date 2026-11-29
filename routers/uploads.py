from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, UploadFile, File


router = APIRouter(prefix="/api/uploads", tags=["Uploads"])

UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
KIND_FOLDERS = {"product": "products", "avatar": "avatars", "banner": "banners"}


@router.post("/{kind}")
async def upload_image(kind: str, file: UploadFile = File(...)):
    if kind not in KIND_FOLDERS:
        raise HTTPException(status_code=400, detail="Geçersiz görsel türü.")
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Yalnızca JPG, PNG veya WebP dosyaları yüklenebilir.")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Görsel boyutu 5 MB'den küçük olmalıdır.")

    target_folder = UPLOAD_ROOT / KIND_FOLDERS[kind]
    target_folder.mkdir(parents=True, exist_ok=True)
    extension = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }[file.content_type]
    filename = f"{uuid4().hex}{extension}"
    (target_folder / filename).write_bytes(content)

    return {
        "url": f"http://localhost:8000/uploads/{KIND_FOLDERS[kind]}/{filename}",
        "filename": filename,
    }
