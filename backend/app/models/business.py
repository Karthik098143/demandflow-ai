from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="analyst", index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    conversations = relationship("ChatbotConversation", back_populates="user", cascade="all, delete-orphan")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(150), nullable=False)
    contact_name = Column(String(120), nullable=False)
    email = Column(String(160), nullable=False)
    phone = Column(String(40), nullable=False)
    lead_time_days = Column(Integer, nullable=False, default=5)
    reliability_score = Column(Float, nullable=False, default=95.0)
    location = Column(String(150), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    products = relationship("Product", back_populates="supplier")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    sku = Column(String(50), nullable=False, index=True)
    name = Column(String(160), nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)
    unit = Column(String(40), nullable=False, default="bag")
    unit_cost = Column(Float, nullable=False)
    selling_price = Column(Float, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    image_url = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    supplier = relationship("Supplier", back_populates="products")
    inventory = relationship("Inventory", back_populates="product", uselist=False, cascade="all, delete-orphan")
    sale_items = relationship("SaleItem", back_populates="product")
    forecasts = relationship("DemandForecast", back_populates="product", cascade="all, delete-orphan")
    restock_recommendations = relationship("RestockRecommendation", back_populates="product", cascade="all, delete-orphan")


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), unique=True, nullable=False)
    current_stock = Column(Integer, nullable=False, default=0, index=True)
    reorder_threshold = Column(Integer, nullable=False, default=50)
    max_stock = Column(Integer, nullable=False, default=500)
    warehouse_location = Column(String(80), nullable=False, default="Main Warehouse")
    last_restocked_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    product = relationship("Product", back_populates="inventory")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    invoice_number = Column(String(64), unique=True, nullable=False)
    customer_name = Column(String(150), nullable=False, index=True)
    customer_segment = Column(String(60), nullable=False, default="Wholesale Retailer")
    sale_date = Column(Date, nullable=False, index=True, default=date.today)
    total_amount = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=False)
    payment_status = Column(String(32), nullable=False, default="paid")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    items = relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    unit_cost = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)

    sale = relationship("Sale", back_populates="items")
    product = relationship("Product", back_populates="sale_items")


class DemandForecast(Base):
    __tablename__ = "demand_forecasts"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    forecast_date = Column(Date, nullable=False)
    horizon_days = Column(Integer, nullable=False)
    predicted_quantity = Column(Float, nullable=False)
    confidence_lower = Column(Float, nullable=False)
    confidence_upper = Column(Float, nullable=False)
    model_name = Column(String(80), nullable=False)
    trend_direction = Column(String(32), nullable=False, default="stable")
    generated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        Index("idx_forecasts_product_date", "product_id", "forecast_date"),
    )

    product = relationship("Product", back_populates="forecasts")


class RestockRecommendation(Base):
    __tablename__ = "restock_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    current_stock = Column(Integer, nullable=False)
    predicted_demand_30d = Column(Float, nullable=False)
    recommended_qty = Column(Integer, nullable=False)
    estimated_cost = Column(Float, nullable=False)
    priority = Column(String(24), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="pending")
    reason = Column(String(500), nullable=False)
    generated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    product = relationship("Product", back_populates="restock_recommendations")
