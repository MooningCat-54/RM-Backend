from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./ReMarket.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

#eklenip silinen satırlar için hata vermesin diye
def upgrade_existing_schema():
    additions = {
        "profiles": {
            "is_active": "BOOLEAN NOT NULL DEFAULT 1",
            "store_address": "VARCHAR",
        },
        "products": {
            "original_model_id": "INTEGER REFERENCES product_models(id) ON DELETE SET NULL",
            "condition": "VARCHAR",
        },
        "bids": {"status": "VARCHAR NOT NULL DEFAULT 'pending'"},
        "conversations": {"request_id": "INTEGER REFERENCES purchase_requests(id) ON DELETE SET NULL"},
        "messages": {"conversation_id": "INTEGER REFERENCES conversations(id) ON DELETE CASCADE"},
        "product_models": {
            "variant": "TEXT",
            "mpn": "TEXT",
            "gtin": "TEXT",
            "normalized_name": "TEXT",
            "aliases": "TEXT",
            "verified": "BOOLEAN NOT NULL DEFAULT 0",
        },
    }

    with engine.begin() as connection:
        inspector = inspect(connection)
        for table_name, columns in additions.items():
            existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, column_definition in columns.items():
                if column_name not in existing_columns:
                    connection.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
                    )