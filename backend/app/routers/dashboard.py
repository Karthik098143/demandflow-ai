from __future__ import annotations

from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models.business import Inventory, Product, Sale, SaleItem, Supplier, User
from app.schemas.business import (
    ProductForecastOut,
    ProductInventoryOut,
    RestockRecommendationOut,
    SaleRecordOut,
)
from app.services.forecasting_service import generate_product_forecast
from app.services.restock_service import compute_restock_recommendations

router = APIRouter(prefix="/api", tags=["Business Dashboard"])


@router.get("/dashboard/overview")
def get_dashboard_overview(
    current_user: User = Depends(require_permission("view_sales")),
    db: Session = Depends(get_db),
):
    ws_id = current_user.workspace_id
    today = date.today()
    month_start = today.replace(day=1)
    prev_month_end = month_start - timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)
    last_30_start = today - timedelta(days=29)

    total_revenue = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.workspace_id == ws_id)
        .scalar()
        or 0.0
    )
    total_cost = float(
        db.query(func.coalesce(func.sum(Sale.total_cost), 0.0))
        .filter(Sale.workspace_id == ws_id)
        .scalar()
        or 0.0
    )
    total_orders = int(
        db.query(func.count(Sale.id))
        .filter(Sale.workspace_id == ws_id)
        .scalar()
        or 0
    )

    this_month_rev = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= month_start)
        .scalar()
        or 0.0
    )
    prev_month_rev = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(
            Sale.workspace_id == ws_id,
            Sale.sale_date >= prev_month_start,
            Sale.sale_date <= prev_month_end,
        )
        .scalar()
        or 0.0
    )

    daily_rows = (
        db.query(Sale.sale_date, func.sum(Sale.total_amount).label("revenue"))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= last_30_start)
        .group_by(Sale.sale_date)
        .order_by(Sale.sale_date.asc())
        .all()
    )

    top_products_rows = (
        db.query(
            Product.id,
            Product.name,
            Product.category,
            func.sum(SaleItem.quantity).label("units_sold"),
            func.sum(SaleItem.line_total).label("revenue"),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .filter(Product.workspace_id == ws_id)
        .group_by(Product.id, Product.name, Product.category)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(6)
        .all()
    )

    inv_rows = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == ws_id, Product.is_active == True)
        .all()
    )
    inv_value = sum(inv.current_stock * prod.unit_cost for prod, inv in inv_rows)
    low_stock_count = sum(1 for _, inv in inv_rows if 0 < inv.current_stock <= inv.reorder_threshold)
    out_of_stock_count = sum(1 for _, inv in inv_rows if inv.current_stock == 0)
    overstock_count = sum(1 for _, inv in inv_rows if inv.current_stock > inv.max_stock)

    month_growth_pct = (
        round(((this_month_rev - prev_month_rev) / prev_month_rev) * 100.0, 1)
        if prev_month_rev > 0
        else 0.0
    )

    return {
        "kpis": {
            "total_revenue": round(total_revenue, 2),
            "gross_profit": round(total_revenue - total_cost, 2),
            "this_month_revenue": round(this_month_rev, 2),
            "prev_month_revenue": round(prev_month_rev, 2),
            "month_growth_pct": month_growth_pct,
            "total_orders": total_orders,
            "inventory_value": round(inv_value, 2),
            "total_products": len(inv_rows),
            "low_stock_count": low_stock_count,
            "out_of_stock_count": out_of_stock_count,
            "overstock_count": overstock_count,
        },
        "revenue_trend": [
            {"date": r.sale_date.isoformat(), "revenue": round(float(r.revenue), 2)} for r in daily_rows
        ],
        "top_products": [
            {
                "id": r.id,
                "name": r.name,
                "category": r.category,
                "units_sold": int(r.units_sold),
                "revenue": round(float(r.revenue), 2),
            }
            for r in top_products_rows
        ],
    }


@router.get("/inventory", response_model=List[ProductInventoryOut])
def list_inventory(
    status_filter: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("view_inventory")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.workspace_id == current_user.workspace_id, Product.is_active == True)
        .order_by(Inventory.current_stock.asc())
        .all()
    )
    results: List[ProductInventoryOut] = []
    for p, inv, sup in rows:
        if inv.current_stock == 0:
            stock_status = "out_of_stock"
        elif inv.current_stock <= inv.reorder_threshold:
            stock_status = "low_stock"
        elif inv.current_stock > inv.max_stock:
            stock_status = "overstocked"
        else:
            stock_status = "healthy"

        if status_filter and stock_status != status_filter:
            continue

        results.append(
            ProductInventoryOut(
                id=p.id,
                sku=p.sku,
                name=p.name,
                category=p.category,
                unit=p.unit,
                unit_cost=p.unit_cost,
                selling_price=p.selling_price,
                supplier_id=sup.id,
                supplier_name=sup.name,
                current_stock=inv.current_stock,
                reorder_threshold=inv.reorder_threshold,
                max_stock=inv.max_stock,
                stock_status=stock_status,
                inventory_value=round(inv.current_stock * p.unit_cost, 2),
                warehouse_location=inv.warehouse_location,
            )
        )
    return results


@router.get("/products")
def list_products(
    current_user: User = Depends(require_permission("view_inventory")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Product)
        .filter(Product.workspace_id == current_user.workspace_id, Product.is_active == True)
        .order_by(Product.name.asc())
        .all()
    )
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "unit": p.unit,
            "selling_price": p.selling_price,
        }
        for p in rows
    ]


@router.get("/sales", response_model=List[SaleRecordOut])
def list_sales(
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=60, ge=1, le=200),
    current_user: User = Depends(require_permission("view_sales")),
    db: Session = Depends(get_db),
):
    since = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(Sale)
        .filter(Sale.workspace_id == current_user.workspace_id, Sale.sale_date >= since)
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
        .limit(limit)
        .all()
    )
    return [
        SaleRecordOut(
            id=s.id,
            invoice_number=s.invoice_number,
            customer_name=s.customer_name,
            customer_segment=s.customer_segment,
            sale_date=s.sale_date,
            total_amount=s.total_amount,
            total_cost=s.total_cost,
            gross_profit=round(s.total_amount - s.total_cost, 2),
            payment_status=s.payment_status,
            item_count=len(s.items),
        )
        for s in rows
    ]


@router.get("/forecasts/{product_id}", response_model=ProductForecastOut)
def get_product_forecast(
    product_id: int,
    horizon_days: int = Query(default=30, ge=1, le=90),
    current_user: User = Depends(require_permission("view_forecasts")),
    db: Session = Depends(get_db),
):
    result = generate_product_forecast(
        db,
        product_id,
        horizon_days=horizon_days,
        persist=True,
        workspace_id=current_user.workspace_id,
    )
    if not result.get("found"):
        raise HTTPException(status_code=404, detail=result.get("error", "Product not found"))
    return ProductForecastOut(**{k: v for k, v in result.items() if k in ProductForecastOut.model_fields})


@router.get("/restocking", response_model=List[RestockRecommendationOut])
def get_restock_list(
    current_user: User = Depends(require_permission("view_restocking")),
    db: Session = Depends(get_db),
):
    recs = compute_restock_recommendations(db, persist=False, workspace_id=current_user.workspace_id)
    return [
        RestockRecommendationOut(**{k: v for k, v in r.items() if k in RestockRecommendationOut.model_fields})
        for r in recs
    ]
