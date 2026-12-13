from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import uuid
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models.business import Inventory, Product, Sale, SaleItem, Supplier, User
from app.schemas.business import (
    ProductCreate,
    ProductTrackingDetailOut,
    ProductTrackingSummaryOut,
    ProductUpdate,
    QuickSaleCreate,
    SaleRecordOut,
    StockAdjustmentRequest,
    SupplierCreate,
    SupplierOptionOut,
)

router = APIRouter(prefix="/api", tags=["Seller Products & Tracking"])


def _sanitize_image_url(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if cleaned.startswith(("https://", "http://", "data:image/")):
        return cleaned[:800_000]
    raise HTTPException(status_code=400, detail="image_url must be a valid http(s) URL or data:image URI.")


def _compute_stock_status(inv: Inventory) -> str:
    if inv.current_stock == 0:
        return "out_of_stock"
    if inv.current_stock <= inv.reorder_threshold:
        return "low_stock"
    if inv.current_stock > inv.max_stock:
        return "overstocked"
    return "healthy"


def _build_tracking_summary(
    p: Product,
    inv: Inventory,
    sup: Supplier,
    units_30d: int,
    rev_30d: float,
) -> ProductTrackingSummaryOut:
    margin_pct = round(((p.selling_price - p.unit_cost) / p.selling_price) * 100.0, 2) if p.selling_price > 0 else 0.0
    avg_daily = round(units_30d / 30.0, 2)
    if inv.current_stock == 0:
        days_cover: Optional[float] = 0.0
    elif avg_daily > 0:
        days_cover = round(inv.current_stock / avg_daily, 1)
    else:
        days_cover = None

    return ProductTrackingSummaryOut(
        id=p.id,
        sku=p.sku,
        name=p.name,
        category=p.category,
        unit=p.unit,
        unit_cost=round(p.unit_cost, 2),
        selling_price=round(p.selling_price, 2),
        margin_pct=margin_pct,
        supplier_id=sup.id,
        supplier_name=sup.name,
        supplier_lead_time_days=sup.lead_time_days,
        current_stock=inv.current_stock,
        reorder_threshold=inv.reorder_threshold,
        max_stock=inv.max_stock,
        stock_status=_compute_stock_status(inv),
        inventory_value=round(inv.current_stock * p.unit_cost, 2),
        warehouse_location=inv.warehouse_location,
        image_url=p.image_url,
        total_units_sold_30d=int(units_30d),
        total_revenue_30d=round(float(rev_30d), 2),
        avg_daily_units_30d=avg_daily,
        estimated_days_of_cover=days_cover,
        last_restocked_at=inv.last_restocked_at,
        updated_at=inv.updated_at,
    )


def _sales_30d_map(db: Session, since: date, workspace_id: int) -> Dict[int, tuple[int, float]]:
    rows = (
        db.query(
            SaleItem.product_id,
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("revenue"),
        )
        .join(Sale, Sale.id == SaleItem.sale_id)
        .filter(Sale.workspace_id == workspace_id, Sale.sale_date >= since)
        .group_by(SaleItem.product_id)
        .all()
    )
    return {r.product_id: (int(r.units or 0), float(r.revenue or 0.0)) for r in rows}


@router.get("/suppliers", response_model=List[SupplierOptionOut])
def list_suppliers(
    current_user: User = Depends(require_permission("view_inventory")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Supplier)
        .filter(Supplier.workspace_id == current_user.workspace_id)
        .order_by(Supplier.name.asc())
        .all()
    )
    return [
        SupplierOptionOut(
            id=s.id,
            name=s.name,
            contact_name=s.contact_name,
            location=s.location,
            lead_time_days=s.lead_time_days,
            reliability_score=s.reliability_score,
        )
        for s in rows
    ]


@router.post("/suppliers", response_model=SupplierOptionOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    clean_name = payload.name.strip()
    existing = (
        db.query(Supplier)
        .filter(Supplier.workspace_id == ws_id, func.lower(Supplier.name) == clean_name.lower())
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Supplier '{clean_name}' already exists.")

    sup = Supplier(
        workspace_id=ws_id,
        name=clean_name,
        contact_name=payload.contact_name.strip(),
        email=payload.email.strip(),
        phone=payload.phone.strip(),
        lead_time_days=payload.lead_time_days,
        reliability_score=payload.reliability_score,
        location=payload.location.strip(),
    )
    db.add(sup)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Supplier '{clean_name}' already exists.")
    db.refresh(sup)
    return SupplierOptionOut(
        id=sup.id,
        name=sup.name,
        contact_name=sup.contact_name,
        location=sup.location,
        lead_time_days=sup.lead_time_days,
        reliability_score=sup.reliability_score,
    )


@router.get("/products/tracking", response_model=List[ProductTrackingSummaryOut])
def list_tracked_products(
    search: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=80),
    status_filter: Optional[str] = Query(default=None, max_length=32),
    current_user: User = Depends(require_permission("view_inventory")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    since_30 = date.today() - timedelta(days=29)
    sales_map = _sales_30d_map(db, since_30, ws_id)

    rows = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.workspace_id == ws_id, Product.is_active == True)
        .order_by(Inventory.current_stock.asc(), Product.name.asc())
        .all()
    )

    q = (search or "").strip().lower()
    cat_q = (category or "").strip().lower()
    results: List[ProductTrackingSummaryOut] = []
    for p, inv, sup in rows:
        if q and q not in p.name.lower() and q not in p.sku.lower() and q not in p.category.lower() and q not in sup.name.lower() and q not in inv.warehouse_location.lower():
            continue
        if cat_q and cat_q != "all" and p.category.lower() != cat_q:
            continue
        units_30d, rev_30d = sales_map.get(p.id, (0, 0.0))
        item = _build_tracking_summary(p, inv, sup, units_30d, rev_30d)
        if status_filter and status_filter != "all" and item.stock_status != status_filter:
            continue
        results.append(item)
    return results


@router.get("/products/{product_id}/tracking", response_model=ProductTrackingDetailOut)
def get_product_tracking_detail(
    product_id: int,
    current_user: User = Depends(require_permission("view_inventory")),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.id == product_id, Product.workspace_id == current_user.workspace_id, Product.is_active == True)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product not found.")
    p, inv, sup = row

    since_30 = date.today() - timedelta(days=29)
    agg = (
        db.query(
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("revenue"),
            func.coalesce(func.sum(SaleItem.quantity * SaleItem.unit_cost), 0.0).label("cost"),
        )
        .join(Sale, Sale.id == SaleItem.sale_id)
        .filter(SaleItem.product_id == p.id, Sale.sale_date >= since_30)
        .one()
    )
    units_30d = int(agg.units or 0)
    rev_30d = float(agg.revenue or 0.0)
    cost_30d = float(agg.cost or 0.0)
    base = _build_tracking_summary(p, inv, sup, units_30d, rev_30d)

    recent_rows = (
        db.query(Sale, SaleItem)
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .filter(SaleItem.product_id == p.id)
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
        .limit(10)
        .all()
    )
    recent_sales = [
        {
            "invoice_number": s.invoice_number,
            "sale_date": s.sale_date.isoformat(),
            "customer_name": s.customer_name,
            "quantity": si.quantity,
            "line_total": round(si.line_total, 2),
            "payment_status": s.payment_status,
        }
        for s, si in recent_rows
    ]

    since_14 = date.today() - timedelta(days=13)
    daily_rows = (
        db.query(
            Sale.sale_date,
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("revenue"),
        )
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .filter(SaleItem.product_id == p.id, Sale.sale_date >= since_14)
        .group_by(Sale.sale_date)
        .all()
    )
    daily_map = {r.sale_date: (int(r.units or 0), round(float(r.revenue or 0.0), 2)) for r in daily_rows}
    daily_series = []
    for offset in range(14):
        d = since_14 + timedelta(days=offset)
        u, r_val = daily_map.get(d, (0, 0.0))
        daily_series.append({"date": d.isoformat(), "units": u, "revenue": r_val})

    return ProductTrackingDetailOut(
        **base.model_dump(),
        total_profit_30d=round(rev_30d - cost_30d, 2),
        supplier_reliability_score=round(sup.reliability_score, 2),
        recent_sales=recent_sales,
        daily_sales_series=daily_series,
    )


@router.post("/products", response_model=ProductTrackingSummaryOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    sku = payload.sku.strip().upper()
    if db.query(Product).filter(Product.workspace_id == ws_id, func.upper(Product.sku) == sku).first():
        raise HTTPException(status_code=409, detail=f"SKU '{sku}' already exists.")

    supplier = (
        db.query(Supplier)
        .filter(Supplier.id == payload.supplier_id, Supplier.workspace_id == ws_id)
        .first()
    )
    if not supplier:
        raise HTTPException(status_code=404, detail="Selected supplier not found.")

    if payload.max_stock < payload.reorder_threshold:
        raise HTTPException(status_code=400, detail="max_stock must be greater than or equal to reorder_threshold.")

    product = Product(
        workspace_id=ws_id,
        sku=sku,
        name=payload.name.strip(),
        category=payload.category.strip(),
        unit=payload.unit.strip(),
        unit_cost=round(payload.unit_cost, 2),
        selling_price=round(payload.selling_price, 2),
        supplier_id=supplier.id,
        image_url=_sanitize_image_url(payload.image_url),
        is_active=True,
    )
    db.add(product)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"SKU '{sku}' is already in use; please choose a distinct SKU.")

    now_utc = datetime.now(timezone.utc)
    inv = Inventory(
        product_id=product.id,
        current_stock=payload.initial_stock,
        reorder_threshold=payload.reorder_threshold,
        max_stock=payload.max_stock,
        warehouse_location=payload.warehouse_location.strip(),
        last_restocked_at=now_utc if payload.initial_stock > 0 else None,
    )
    db.add(inv)
    db.commit()
    db.refresh(product)
    db.refresh(inv)
    return _build_tracking_summary(product, inv, supplier, 0, 0.0)


@router.patch("/products/{product_id}", response_model=ProductTrackingSummaryOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    row = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.id == product_id, Product.workspace_id == ws_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product not found.")
    product, inv = row

    if payload.supplier_id is not None:
        supplier = (
            db.query(Supplier)
            .filter(Supplier.id == payload.supplier_id, Supplier.workspace_id == ws_id)
            .first()
        )
        if not supplier:
            raise HTTPException(status_code=404, detail="Selected supplier not found.")
        product.supplier_id = supplier.id
    else:
        supplier = db.query(Supplier).filter(Supplier.id == product.supplier_id).one()

    if payload.name is not None:
        product.name = payload.name.strip()
    if payload.category is not None:
        product.category = payload.category.strip()
    if payload.unit is not None:
        product.unit = payload.unit.strip()
    if payload.unit_cost is not None:
        product.unit_cost = round(payload.unit_cost, 2)
    if payload.selling_price is not None:
        product.selling_price = round(payload.selling_price, 2)
    if payload.image_url is not None:
        product.image_url = _sanitize_image_url(payload.image_url)
    if payload.is_active is not None:
        product.is_active = payload.is_active

    new_thresh = payload.reorder_threshold if payload.reorder_threshold is not None else inv.reorder_threshold
    new_max = payload.max_stock if payload.max_stock is not None else inv.max_stock
    if new_max < new_thresh:
        raise HTTPException(status_code=400, detail="max_stock must be greater than or equal to reorder_threshold.")
    inv.reorder_threshold = new_thresh
    inv.max_stock = new_max
    if payload.warehouse_location is not None:
        inv.warehouse_location = payload.warehouse_location.strip()

    db.commit()
    db.refresh(product)
    db.refresh(inv)
    since_30 = date.today() - timedelta(days=29)
    units_30d, rev_30d = _sales_30d_map(db, since_30, ws_id).get(product.id, (0, 0.0))
    return _build_tracking_summary(product, inv, supplier, units_30d, rev_30d)


@router.post("/products/{product_id}/stock", response_model=ProductTrackingSummaryOut)
def adjust_product_stock(
    product_id: int,
    payload: StockAdjustmentRequest,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    row = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.id == product_id, Product.workspace_id == ws_id, Product.is_active == True)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product not found.")
    product, inv, supplier = row

    if payload.adjustment_type == "restock":
        if payload.quantity <= 0:
            raise HTTPException(status_code=400, detail="Restock quantity must be positive.")
        inv.current_stock += payload.quantity
        inv.last_restocked_at = datetime.now(timezone.utc)
    elif payload.adjustment_type == "deduct":
        if payload.quantity <= 0:
            raise HTTPException(status_code=400, detail="Deduct quantity must be positive.")
        if inv.current_stock - payload.quantity < 0:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock ({inv.current_stock} available, cannot deduct {payload.quantity}).",
            )
        inv.current_stock -= payload.quantity
    elif payload.adjustment_type == "set":
        inv.current_stock = payload.quantity
        if payload.quantity > 0:
            inv.last_restocked_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(inv)
    since_30 = date.today() - timedelta(days=29)
    units_30d, rev_30d = _sales_30d_map(db, since_30, ws_id).get(product.id, (0, 0.0))
    return _build_tracking_summary(product, inv, supplier, units_30d, rev_30d)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_product(
    product_id: int,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.workspace_id == current_user.workspace_id, Product.is_active == True)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    product.is_active = False
    db.commit()


@router.post("/sales", response_model=SaleRecordOut, status_code=status.HTTP_201_CREATED)
def record_product_sale(
    payload: QuickSaleCreate,
    current_user: User = Depends(require_permission("manage_products")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    row = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.id == payload.product_id, Product.workspace_id == ws_id, Product.is_active == True)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Product not found.")
    product, inv = row

    if inv.current_stock < payload.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock for {product.name} ({inv.current_stock} in warehouse, requested {payload.quantity}).",
        )

    today = date.today()
    invoice_no = f"INV-{today.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    line_total = round(product.selling_price * payload.quantity, 2)
    total_cost = round(product.unit_cost * payload.quantity, 2)

    sale = Sale(
        workspace_id=ws_id,
        invoice_number=invoice_no,
        customer_name=payload.customer_name.strip(),
        customer_segment=payload.customer_segment.strip(),
        sale_date=today,
        total_amount=line_total,
        total_cost=total_cost,
        payment_status=payload.payment_status,
        created_by=current_user.id,
    )
    db.add(sale)
    db.flush()

    sale_item = SaleItem(
        sale_id=sale.id,
        product_id=product.id,
        quantity=payload.quantity,
        unit_price=product.selling_price,
        unit_cost=product.unit_cost,
        line_total=line_total,
    )
    db.add(sale_item)
    inv.current_stock -= payload.quantity
    db.commit()
    db.refresh(sale)

    return SaleRecordOut(
        id=sale.id,
        invoice_number=sale.invoice_number,
        customer_name=sale.customer_name,
        customer_segment=sale.customer_segment,
        sale_date=sale.sale_date,
        total_amount=sale.total_amount,
        total_cost=sale.total_cost,
        gross_profit=round(sale.total_amount - sale.total_cost, 2),
        payment_status=sale.payment_status,
        item_count=1,
    )
