from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    email: str = Field(..., min_length=5, max_length=160)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProductInventoryOut(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    unit: str
    unit_cost: float
    selling_price: float
    supplier_id: int
    supplier_name: str
    current_stock: int
    reorder_threshold: int
    max_stock: int
    stock_status: str
    inventory_value: float
    warehouse_location: str
    image_url: Optional[str] = None


class SaleRecordOut(BaseModel):
    id: int
    invoice_number: str
    customer_name: str
    customer_segment: str
    sale_date: date
    total_amount: float
    total_cost: float
    gross_profit: float
    payment_status: str
    item_count: int


class ForecastPointOut(BaseModel):
    date: str
    predicted_quantity: float
    confidence_lower: float
    confidence_upper: float


class ForecastBacktestPointOut(BaseModel):
    date: str
    actual_quantity: float
    predicted_quantity: float


class ProductForecastOut(BaseModel):
    product_id: int
    product_name: str
    sku: str
    unit: str
    horizon_days: int
    sufficient_data: bool
    history_days: int
    model_name: str
    trend_direction: str
    trend_change_pct: float
    total_predicted_demand: float
    avg_daily_predicted: float
    recent_avg_daily_actual: float
    mae: Optional[float] = None
    message: Optional[str] = None
    forecast_series: List[ForecastPointOut] = []
    actual_vs_predicted: List[ForecastBacktestPointOut] = []


class RestockRecommendationOut(BaseModel):
    product_id: int
    product_name: str
    sku: str
    category: str
    unit: str
    current_stock: int
    reorder_threshold: int
    predicted_demand_30d: float
    recommended_qty: int
    unit_cost: float
    estimated_cost: float
    priority: str
    supplier_name: str
    supplier_lead_time_days: int
    reason: str


class SupplierOptionOut(BaseModel):
    id: int
    name: str
    contact_name: str
    location: str
    lead_time_days: int
    reliability_score: float


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    contact_name: str = Field(default="Sales Desk", min_length=2, max_length=120)
    email: str = Field(default="orders@supplier.local", min_length=4, max_length=160)
    phone: str = Field(default="+91-0000000000", min_length=4, max_length=40)
    lead_time_days: int = Field(default=5, ge=1, le=90)
    reliability_score: float = Field(default=95.0, ge=0.0, le=100.0)
    location: str = Field(default="India", min_length=2, max_length=150)


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=160)
    category: str = Field(..., min_length=2, max_length=80)
    unit: str = Field(default="unit", min_length=1, max_length=40)
    unit_cost: float = Field(..., gt=0)
    selling_price: float = Field(..., gt=0)
    supplier_id: int = Field(..., gt=0)
    initial_stock: int = Field(default=0, ge=0, le=1_000_000)
    reorder_threshold: int = Field(default=25, ge=0, le=500_000)
    max_stock: int = Field(default=500, ge=1, le=5_000_000)
    warehouse_location: str = Field(default="Main Warehouse", min_length=2, max_length=80)
    image_url: Optional[str] = Field(default=None, max_length=800_000)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=40)
    unit_cost: Optional[float] = Field(default=None, gt=0)
    selling_price: Optional[float] = Field(default=None, gt=0)
    supplier_id: Optional[int] = Field(default=None, gt=0)
    reorder_threshold: Optional[int] = Field(default=None, ge=0, le=500_000)
    max_stock: Optional[int] = Field(default=None, ge=1, le=5_000_000)
    warehouse_location: Optional[str] = Field(default=None, min_length=2, max_length=80)
    image_url: Optional[str] = Field(default=None, max_length=800_000)
    is_active: Optional[bool] = None


class StockAdjustmentRequest(BaseModel):
    adjustment_type: Literal["restock", "deduct", "set"]
    quantity: int = Field(..., ge=0, le=1_000_000)
    note: Optional[str] = Field(default=None, max_length=200)


class ProductTrackingSummaryOut(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    unit: str
    unit_cost: float
    selling_price: float
    margin_pct: float
    supplier_id: int
    supplier_name: str
    supplier_lead_time_days: int
    current_stock: int
    reorder_threshold: int
    max_stock: int
    stock_status: str
    inventory_value: float
    warehouse_location: str
    image_url: Optional[str] = None
    total_units_sold_30d: int
    total_revenue_30d: float
    avg_daily_units_30d: float
    estimated_days_of_cover: Optional[float] = None
    last_restocked_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProductTrackingDetailOut(ProductTrackingSummaryOut):
    total_profit_30d: float
    supplier_reliability_score: float
    recent_sales: List[Dict[str, Any]] = []
    daily_sales_series: List[Dict[str, Any]] = []


class QuickSaleCreate(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=150)
    customer_segment: str = Field(default="Wholesale Retailer", min_length=2, max_length=60)
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0, le=100_000)
    payment_status: Literal["paid", "pending"] = "paid"
