from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import engine, Base, upgrade_existing_schema
from routers import admin, auth, bids, catalog, conversations, products, profiles, purchase_requests, uploads

Base.metadata.create_all(bind=engine)
upgrade_existing_schema()

app = FastAPI(title="ReMarket API")

#herhangi bir domainden istek alabilecek şekilde hiçbir güvenlik yapılmadı
#tüm get post put delete gibi bütün istekleri kabul ediyor
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(purchase_requests.router)
app.include_router(profiles.router)
app.include_router(bids.router)
app.include_router(conversations.router)
app.include_router(admin.router)
app.include_router(uploads.router)
app.include_router(catalog.router)


#dosyalar için GET isteğiyle dosyaya doğrudan erişebilir hiçbir güvenlik endpointine bağlı değil dümdüz ne varsa çekiyor
UPLOAD_ROOT = Path(__file__).resolve().parent / "uploads"
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_ROOT), name="uploads")