from sqlalchemy import Column, Integer, String, Float, Boolean, Date, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base

#sql tablolarını classlara dönüştürüp kullanma, hepsi ayrı bir tabloyu temsil ediyor

class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    phone = Column(String, nullable=True)
    avatar_url = Column(String, nullable=True)
    banner_url = Column(String, nullable=True)
    bio = Column(String, nullable=True)
    store_address = Column(String, nullable=True)
    is_corporate = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    products = relationship("Product", back_populates="owner", cascade="all, delete-orphan")
    purchase_requests = relationship("PurchaseRequest", back_populates="owner", cascade="all, delete-orphan")
    bids = relationship("Bid", back_populates="user", cascade="all, delete-orphan")


class RegistrationConsent(Base):
    __tablename__ = "registration_consents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_type = Column(String, nullable=False)
    document_version = Column(String, nullable=False)
    accepted_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, index=True, nullable=False)
    content = Column(String, nullable=False)
    category = Column(String, index=True, nullable=False)
    start_price = Column(Float, nullable=False)
    condition = Column(String, nullable=True)
    stock_count = Column(Integer, default=1)
    photo_url = Column(String, nullable=True)
    original_model_id = Column(Integer, ForeignKey("product_models.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True)
    start_date = Column(DateTime, default=datetime.utcnow)
    end_date = Column(DateTime, nullable=True)

    owner = relationship("Profile", back_populates="products")
    bids = relationship("Bid", back_populates="product", cascade="all, delete-orphan")
    price_history = relationship("PriceHistory", back_populates="product", cascade="all, delete-orphan")
    original_model = relationship("ProductModel", back_populates="products")


class ProductModel(Base):
    __tablename__ = "product_models"

    id = Column(Integer, primary_key=True, index=True)
    brand = Column(String, nullable=False)
    name = Column(String, nullable=False)
    variant = Column(String, nullable=True)
    mpn = Column(String, nullable=True)
    gtin = Column(String, nullable=True)
    normalized_name = Column(String, nullable=True)
    aliases = Column(String, nullable=True)
    verified = Column(Boolean, default=False, nullable=False)
    category = Column(String, index=True, nullable=False)
    specifications = Column(String, nullable=True)
    image_url = Column(String, nullable=True)

    products = relationship("Product", back_populates="original_model")
    price_history = relationship("PriceHistory", back_populates="model", cascade="all, delete-orphan")


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, index=True, nullable=False)
    content = Column(String, nullable=False)
    category = Column(String, index=True, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    max_budget = Column(Float, nullable=True)
    condition_preference = Column(String, nullable=False, default="any")
    delivery_location = Column(String, nullable=True)
    required_by = Column(Date, nullable=True)
    invoice_required = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    start_date = Column(DateTime, default=datetime.utcnow, nullable=False)

    owner = relationship("Profile", back_populates="purchase_requests")


class PriceHistory(Base):
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, index=True)
    original_model_id = Column(Integer, ForeignKey("product_models.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    sale_price = Column(Float, nullable=False)
    condition = Column(String, nullable=True)
    sold_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    model = relationship("ProductModel", back_populates="price_history")
    product = relationship("Product", back_populates="price_history")


class Bid(Base):
    __tablename__ = "bids"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    amount = Column(Float, nullable=False)
    message = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending", nullable=False)

    product = relationship("Product", back_populates="bids")
    user = relationship("Profile", back_populates="bids")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    request_id = Column(Integer, ForeignKey("purchase_requests.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=True)
    sender_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    content = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    sender = relationship("Profile", foreign_keys=[sender_id])
    receiver = relationship("Profile", foreign_keys=[receiver_id])
    conversation = relationship("Conversation", back_populates="messages")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    reporter_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    target_type = Column(String, nullable=False)
    target_id = Column(Integer, nullable=False)
    reason = Column(String, nullable=False)
    status = Column(String, default="pending", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class StoreRating(Base):
    __tablename__ = "store_ratings"
    __table_args__ = (
        UniqueConstraint("store_id", "rater_id", name="uq_store_rating_rater"),
    )

    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    rater_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class ProfileFollow(Base):
    __tablename__ = "profile_follows"
    __table_args__ = (
        UniqueConstraint("followed_id", "follower_id", name="uq_profile_follow_pair"),
    )

    id = Column(Integer, primary_key=True, index=True)
    followed_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    follower_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ProductFavorite(Base):
    __tablename__ = "product_favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "product_id", name="uq_product_favorite_user_product"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)