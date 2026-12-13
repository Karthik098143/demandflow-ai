from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import math
from sqlalchemy.orm import Session

from app.models.business import Inventory, Product, RestockRecommendation, Supplier
from app.services.forecasting_service import generate_product_forecast


def compute_restock_recommendations(
    db: Session,
    persist: bool = True,
    workspace_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Calculate real restock recommendations using DB stock, thresholds, supplier lead times, and ML 30d forecast."""
    query = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.is_active == True)
    )
    if workspace_id is not None:
        query = query.filter(Product.workspace_id == workspace_id)
    products = query.all()

    recommendations: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    if persist:
        if workspace_id is not None:
            ws_product_ids = [p.id for p, _, _ in products]
            if ws_product_ids:
                db.query(RestockRecommendation).filter(
                    RestockRecommendation.product_id.in_(ws_product_ids)
                ).delete(synchronize_session=False)
        else:
            db.query(RestockRecommendation).delete()

    for product, inv, supplier in products:
        forecast = generate_product_forecast(db, product.id, horizon_days=30, persist=False)
        if forecast.get("sufficient_data"):
            demand_30d = float(forecast["total_predicted_demand"])
            avg_daily = float(forecast["avg_daily_predicted"])
        else:
            demand_30d = float(inv.reorder_threshold * 1.5)
            avg_daily = demand_30d / 30.0

        lead_time_buffer = avg_daily * float(supplier.lead_time_days)
        safety_stock = max(float(inv.reorder_threshold), lead_time_buffer * 1.5)
        target_stock = min(float(inv.max_stock), demand_30d + safety_stock)
        days_of_cover = (inv.current_stock / avg_daily) if avg_daily > 0 else 999.0

        needs_restock = (
            inv.current_stock == 0
            or inv.current_stock <= inv.reorder_threshold
            or days_of_cover <= max(supplier.lead_time_days + 5, 10)
        )

        if not needs_restock:
            continue

        raw_qty = max(0.0, target_stock - inv.current_stock)
        recommended_qty = max(10, int(math.ceil(raw_qty / 5.0) * 5))
        recommended_qty = min(recommended_qty, max(inv.max_stock - inv.current_stock, recommended_qty))
        estimated_cost = round(recommended_qty * float(product.unit_cost), 2)

        if inv.current_stock == 0 or days_of_cover <= supplier.lead_time_days:
            priority = "critical"
            reason = (
                f"Out of stock or < {supplier.lead_time_days}d cover ({round(days_of_cover, 1)}d left) "
                f"against 30d forecast of {round(demand_30d, 1)} {product.unit}s."
            )
        elif inv.current_stock <= inv.reorder_threshold:
            priority = "high"
            reason = (
                f"Stock ({inv.current_stock}) is at or below reorder threshold ({inv.reorder_threshold}); "
                f"30d ML demand is {round(demand_30d, 1)} {product.unit}s."
            )
        else:
            priority = "medium"
            reason = (
                f"Projected {round(days_of_cover, 1)} days of stock cover vs {supplier.lead_time_days}d "
                f"supplier lead time and {round(demand_30d, 1)} 30d forecast demand."
            )

        rec = {
            "product_id": product.id,
            "product_name": product.name,
            "sku": product.sku,
            "category": product.category,
            "unit": product.unit,
            "current_stock": inv.current_stock,
            "reorder_threshold": inv.reorder_threshold,
            "max_stock": inv.max_stock,
            "predicted_demand_30d": round(demand_30d, 1),
            "days_of_cover": round(days_of_cover, 1),
            "recommended_qty": recommended_qty,
            "unit_cost": round(float(product.unit_cost), 2),
            "estimated_cost": estimated_cost,
            "priority": priority,
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "supplier_lead_time_days": supplier.lead_time_days,
            "reason": reason,
        }
        recommendations.append(rec)

        if persist:
            db.add(
                RestockRecommendation(
                    product_id=product.id,
                    current_stock=inv.current_stock,
                    predicted_demand_30d=round(demand_30d, 1),
                    recommended_qty=recommended_qty,
                    estimated_cost=estimated_cost,
                    priority=priority,
                    status="pending",
                    reason=reason,
                    generated_at=now,
                )
            )

    if persist:
        db.commit()

    priority_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    recommendations.sort(key=lambda r: (priority_rank.get(r["priority"], 4), r["current_stock"]))
    return recommendations
