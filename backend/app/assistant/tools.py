from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.assistant.external_research import run_external_market_research
from app.assistant.market_intelligence import (
    analyze_regional_seasonality,
    calculate_investment_and_financials,
    compare_market_products,
    compare_product_profitability_tool,
    compare_wholesale_suppliers,
    discover_product_opportunities,
    generate_marketing_strategy,
    generate_product_research_report,
    predict_growth_scenarios,
    research_competitors_and_market,
    research_google_trends_tool,
    research_suppliers_and_sourcing,
)
from app.assistant.tool_registry import ToolRegistry, ToolSpec
from app.core.security import user_has_permission
from app.models.business import Inventory, Product, Sale, SaleItem, Supplier, User
from app.services.forecasting_service import generate_product_forecast
from app.services.restock_service import compute_restock_recommendations


def _resolve_product(
    db: Session,
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
    workspace_id: Optional[int] = None,
) -> Optional[Product]:
    """Safely locate a product by ID or partial name/SKU match without raw SQL."""
    base_q = db.query(Product).filter(Product.is_active == True)
    if workspace_id is not None:
        base_q = base_q.filter(Product.workspace_id == workspace_id)
    if product_id is not None:
        try:
            pid = int(product_id)
            return base_q.filter(Product.id == pid).first()
        except (ValueError, TypeError):
            return None

    if product_name:
        cleaned = product_name.strip().lower()
        if not cleaned:
            return None
        exact = base_q.filter(func.lower(Product.name) == cleaned).first()
        if exact:
            return exact
        # Prefer shortest match (e.g., "rice" -> "Rice 25 KG" over "Basmati Rice 10 KG" unless "basmati" specified)
        candidates = base_q.all()
        matches = [
            p for p in candidates
            if cleaned in p.name.lower() or cleaned in p.sku.lower()
        ]
        if matches:
            matches.sort(key=lambda p: (0 if p.name.lower().startswith(cleaned) else 1, len(p.name)))
            return matches[0]
    return None


def _parse_date_safe(val: Optional[str], default: date) -> date:
    if not val:
        return default
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return default


def _check_perm(user: User, perm: str) -> Optional[Dict[str, Any]]:
    if not user_has_permission(user, perm):
        return {"error": f"Permission denied: '{perm}' is required for this query."}
    return None


def get_business_overview(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    ws_id = user.workspace_id
    today = date.today()
    month_start = today.replace(day=1)
    prev_end = month_start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)

    total_rev = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.workspace_id == ws_id)
        .scalar() or 0.0
    )
    total_cost = float(
        db.query(func.coalesce(func.sum(Sale.total_cost), 0.0))
        .filter(Sale.workspace_id == ws_id)
        .scalar() or 0.0
    )
    total_orders = int(
        db.query(func.count(Sale.id))
        .filter(Sale.workspace_id == ws_id)
        .scalar() or 0
    )

    this_month_rev = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= month_start)
        .scalar() or 0.0
    )
    prev_month_rev = float(
        db.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= prev_start, Sale.sale_date <= prev_end)
        .scalar() or 0.0
    )

    inv_rows = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == ws_id, Product.is_active == True)
        .all()
    )
    inv_value = sum(inv.current_stock * p.unit_cost for p, inv in inv_rows)
    low_stock = [p.name for p, inv in inv_rows if 0 < inv.current_stock <= inv.reorder_threshold]
    out_stock = [p.name for p, inv in inv_rows if inv.current_stock == 0]
    overstocked = [p.name for p, inv in inv_rows if inv.current_stock > inv.max_stock]

    top_rows = (
        db.query(Product.name, func.sum(SaleItem.quantity).label("units"), func.sum(SaleItem.line_total).label("rev"))
        .join(SaleItem, SaleItem.product_id == Product.id)
        .filter(Product.workspace_id == ws_id)
        .group_by(Product.id, Product.name)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(5)
        .all()
    )

    growth = round(((this_month_rev - prev_month_rev) / prev_month_rev) * 100.0, 1) if prev_month_rev > 0 else 0.0
    margin_pct = round(((total_rev - total_cost) / total_rev) * 100.0, 1) if total_rev > 0 else 0.0
    gross_profit = round(total_rev - total_cost, 2)

    last_30_start = today - timedelta(days=29)
    daily_rows = (
        db.query(Sale.sale_date, func.sum(Sale.total_amount).label("revenue"))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= last_30_start)
        .group_by(Sale.sale_date)
        .order_by(Sale.sale_date.asc())
        .all()
    )

    kpis = [
        {"label": "Total Revenue", "value": f"₹{total_rev:,.2f}", "tone": "blue"},
        {"label": "Gross Profit", "value": f"₹{gross_profit:,.2f} ({margin_pct}%)", "tone": "emerald"},
        {"label": "This Month Revenue", "value": f"₹{this_month_rev:,.2f}", "tone": "violet"},
        {"label": "MoM Growth", "value": f"{growth:+.1f}%", "tone": "emerald" if growth >= 0 else "rose"},
        {"label": "Inventory Value", "value": f"₹{inv_value:,.2f}", "tone": "slate"},
        {"label": "Stock Alerts", "value": f"{len(out_stock)} Out / {len(low_stock)} Low", "tone": "amber" if (out_stock or low_stock) else "emerald"},
    ]

    return {
        "facts": {
            "total_revenue": round(total_rev, 2),
            "gross_profit": gross_profit,
            "gross_margin_pct": margin_pct,
            "total_orders": total_orders,
            "this_month_revenue": round(this_month_rev, 2),
            "previous_month_revenue": round(prev_month_rev, 2),
            "month_over_month_growth_pct": growth,
            "inventory_value_at_cost": round(inv_value, 2),
            "active_products": len(inv_rows),
            "out_of_stock_count": len(out_stock),
            "out_of_stock_products": out_stock,
            "low_stock_count": len(low_stock),
            "low_stock_products": low_stock,
            "overstocked_count": len(overstocked),
            "overstocked_products": overstocked,
            "top_products": [
                {"name": r.name, "units_sold": int(r.units), "revenue": round(float(r.rev), 2)}
                for r in top_rows
            ],
        },
        "kpis": kpis,
        "table": {
            "title": "Executive Business Snapshot",
            "columns": ["Metric", "Actual Value"],
            "rows": [
                ["Total Historical Revenue", f"₹{total_rev:,.2f}"],
                ["Gross Profit (Margin)", f"₹{gross_profit:,.2f} ({margin_pct}%)"],
                ["Current Month Revenue", f"₹{this_month_rev:,.2f}"],
                ["Previous Month Revenue", f"₹{prev_month_rev:,.2f} ({growth:+.1f}%)"],
                ["Total Wholesale Orders", f"{total_orders:,}"],
                ["Inventory Valuation (Cost)", f"₹{inv_value:,.2f}"],
                ["Out-of-Stock / Low-Stock SKUs", f"{len(out_stock)} Out / {len(low_stock)} Low"],
            ],
        },
        "charts": [
            {
                "title": "Daily Revenue Trend (Last 30 Days)",
                "chart_type": "line",
                "labels": [r.sale_date.isoformat() for r in daily_rows],
                "datasets": [
                    {
                        "label": "Daily Revenue (₹)",
                        "data": [round(float(r.revenue), 2) for r in daily_rows],
                        "borderColor": "#10b981",
                        "backgroundColor": "rgba(16, 185, 129, 0.16)",
                        "tension": 0.35,
                        "fill": True,
                    }
                ],
            },
            {
                "title": "Top 5 Products by Revenue",
                "chart_type": "bar",
                "labels": [r.name for r in top_rows],
                "datasets": [
                    {
                        "label": "Revenue (₹)",
                        "data": [round(float(r.rev), 2) for r in top_rows],
                        "backgroundColor": "#3b82f6",
                    }
                ],
            },
        ],
    }


def get_sales_summary(
    db: Session,
    user: User,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    ws_id = user.workspace_id
    today = date.today()
    s_date = _parse_date_safe(start_date, today.replace(day=1))
    e_date = _parse_date_safe(end_date, today)
    if s_date > e_date:
        s_date, e_date = e_date, s_date

    totals = (
        db.query(
            func.count(Sale.id).label("orders"),
            func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue"),
            func.coalesce(func.sum(Sale.total_cost), 0.0).label("cost"),
        )
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= s_date, Sale.sale_date <= e_date)
        .first()
    )

    by_category = (
        db.query(
            Product.category,
            func.sum(SaleItem.quantity).label("units"),
            func.sum(SaleItem.line_total).label("revenue"),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= s_date, Sale.sale_date <= e_date)
        .group_by(Product.category)
        .order_by(func.sum(SaleItem.line_total).desc())
        .all()
    )

    daily = (
        db.query(Sale.sale_date, func.sum(Sale.total_amount).label("revenue"))
        .filter(Sale.workspace_id == ws_id, Sale.sale_date >= s_date, Sale.sale_date <= e_date)
        .group_by(Sale.sale_date)
        .order_by(Sale.sale_date.asc())
        .all()
    )

    rev = float(totals.revenue or 0.0)
    cost = float(totals.cost or 0.0)
    orders = int(totals.orders or 0)

    return {
        "facts": {
            "start_date": s_date.isoformat(),
            "end_date": e_date.isoformat(),
            "total_orders": orders,
            "total_revenue": round(rev, 2),
            "total_cost": round(cost, 2),
            "gross_profit": round(rev - cost, 2),
            "avg_order_value": round(rev / orders, 2) if orders > 0 else 0.0,
            "category_breakdown": [
                {"category": c.category, "units": int(c.units), "revenue": round(float(c.revenue), 2)}
                for c in by_category
            ],
        },
        "table": {
            "title": f"Sales by Category ({s_date.isoformat()} to {e_date.isoformat()})",
            "columns": ["Category", "Units Sold", "Revenue", "Share"],
            "rows": [
                [
                    c.category,
                    f"{int(c.units):,}",
                    f"₹{float(c.revenue):,.2f}",
                    f"{(float(c.revenue) / rev * 100):.1f}%" if rev > 0 else "0%",
                ]
                for c in by_category
            ],
        },
        "chart": {
            "title": f"Daily Revenue ({s_date.isoformat()} to {e_date.isoformat()})",
            "chart_type": "line",
            "labels": [d.sale_date.isoformat() for d in daily],
            "datasets": [
                {
                    "label": "Daily Revenue (₹)",
                    "data": [round(float(d.revenue), 2) for d in daily],
                    "borderColor": "#3b82f6",
                    "backgroundColor": "rgba(59, 130, 246, 0.18)",
                    "tension": 0.35,
                    "fill": True,
                }
            ],
        },
    }


def get_top_selling_products(
    db: Session,
    user: User,
    limit: int = 5,
    ascending: bool = False,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    limit = max(1, min(int(limit or 5), 20))
    order_expr = func.sum(SaleItem.line_total).asc() if ascending else func.sum(SaleItem.line_total).desc()

    rows = (
        db.query(
            Product.id,
            Product.name,
            Product.sku,
            Product.category,
            func.sum(SaleItem.quantity).label("units"),
            func.sum(SaleItem.line_total).label("revenue"),
            func.sum(SaleItem.quantity * (SaleItem.unit_price - SaleItem.unit_cost)).label("profit"),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id)
        .group_by(Product.id, Product.name, Product.sku, Product.category)
        .order_by(order_expr)
        .limit(limit)
        .all()
    )

    label_title = "Lowest-Selling Products" if ascending else "Top-Selling Products by Revenue"
    return {
        "facts": {
            "ranking": "lowest" if ascending else "highest",
            "products": [
                {
                    "product_id": r.id,
                    "name": r.name,
                    "sku": r.sku,
                    "category": r.category,
                    "units_sold": int(r.units),
                    "revenue": round(float(r.revenue), 2),
                    "gross_profit": round(float(r.profit), 2),
                }
                for r in rows
            ],
        },
        "table": {
            "title": label_title,
            "columns": ["Product", "Category", "Units Sold", "Revenue", "Gross Profit"],
            "rows": [
                [
                    r.name,
                    r.category,
                    f"{int(r.units):,}",
                    f"₹{float(r.revenue):,.2f}",
                    f"₹{float(r.profit):,.2f}",
                ]
                for r in rows
            ],
        },
        "chart": {
            "title": label_title,
            "chart_type": "bar",
            "labels": [r.name for r in rows],
            "datasets": [
                {
                    "label": "Revenue (₹)",
                    "data": [round(float(r.revenue), 2) for r in rows],
                    "backgroundColor": "#8b5cf6" if ascending else "#3b82f6",
                }
            ],
        },
    }


def get_product_details(
    db: Session,
    user: User,
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    product = _resolve_product(db, product_id=product_id, product_name=product_name, workspace_id=user.workspace_id)
    if not product:
        return {"error": f"Product '{product_name or product_id}' was not found in the catalog."}

    inv = product.inventory
    sup = product.supplier
    sales_stats = (
        db.query(
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("rev"),
        )
        .filter(SaleItem.product_id == product.id)
        .first()
    )

    margin = round(((product.selling_price - product.unit_cost) / product.selling_price) * 100.0, 1)
    return {
        "facts": {
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "category": product.category,
            "unit": product.unit,
            "unit_cost": product.unit_cost,
            "selling_price": product.selling_price,
            "profit_margin_pct": margin,
            "current_stock": inv.current_stock if inv else 0,
            "reorder_threshold": inv.reorder_threshold if inv else 0,
            "max_stock": inv.max_stock if inv else 0,
            "warehouse_location": inv.warehouse_location if inv else "N/A",
            "supplier_name": sup.name if sup else "N/A",
            "supplier_lead_time_days": sup.lead_time_days if sup else 0,
            "total_units_sold": int(sales_stats.units or 0),
            "total_revenue": round(float(sales_stats.rev or 0.0), 2),
        },
        "table": {
            "title": f"Product Profile — {product.name}",
            "columns": ["Attribute", "Value"],
            "rows": [
                ["SKU / Category", f"{product.sku} ({product.category})"],
                ["Unit Cost / Selling Price", f"₹{product.unit_cost:.2f} / ₹{product.selling_price:.2f} ({margin}% margin)"],
                ["Current Stock / Threshold", f"{inv.current_stock if inv else 0} / {inv.reorder_threshold if inv else 0} {product.unit}s"],
                ["Total Units Sold", f"{int(sales_stats.units or 0):,} {product.unit}s"],
                ["Total Revenue", f"₹{float(sales_stats.rev or 0.0):,.2f}"],
                ["Primary Supplier", f"{sup.name if sup else 'N/A'} ({sup.lead_time_days if sup else 0}d lead time)"],
            ],
        },
    }


def get_inventory_summary(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
        .order_by(Inventory.current_stock.asc())
        .all()
    )

    total_units = sum(inv.current_stock for _, inv in rows)
    total_val = sum(inv.current_stock * p.unit_cost for p, inv in rows)
    out_items = [p.name for p, inv in rows if inv.current_stock == 0]
    low_items = [p.name for p, inv in rows if 0 < inv.current_stock <= inv.reorder_threshold]
    over_items = [p.name for p, inv in rows if inv.current_stock > inv.max_stock]
    healthy_count = len(rows) - len(out_items) - len(low_items) - len(over_items)

    return {
        "facts": {
            "total_skus": len(rows),
            "total_units_on_hand": total_units,
            "total_inventory_value_cost": round(total_val, 2),
            "out_of_stock_count": len(out_items),
            "low_stock_count": len(low_items),
            "overstocked_count": len(over_items),
            "healthy_count": healthy_count,
            "out_of_stock_products": out_items,
            "low_stock_products": low_items,
            "overstocked_products": over_items,
        },
        "table": {
            "title": "Inventory Position Summary",
            "columns": ["Product", "Stock", "Threshold", "Max", "Value (Cost)", "Status"],
            "rows": [
                [
                    p.name,
                    f"{inv.current_stock} {p.unit}s",
                    str(inv.reorder_threshold),
                    str(inv.max_stock),
                    f"₹{(inv.current_stock * p.unit_cost):,.2f}",
                    (
                        "Out of Stock" if inv.current_stock == 0
                        else "Low Stock" if inv.current_stock <= inv.reorder_threshold
                        else "Overstocked" if inv.current_stock > inv.max_stock
                        else "Healthy"
                    ),
                ]
                for p, inv in rows
            ],
        },
        "chart": {
            "title": "Inventory Health Breakdown",
            "chart_type": "doughnut",
            "labels": ["Healthy", "Low Stock", "Out of Stock", "Overstocked"],
            "datasets": [
                {
                    "label": "SKUs",
                    "data": [healthy_count, len(low_items), len(out_items), len(over_items)],
                    "backgroundColor": ["#10b981", "#f59e0b", "#ef4444", "#8b5cf6"],
                }
            ],
        },
    }


def get_low_stock_products(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True, Inventory.current_stock <= Inventory.reorder_threshold)
        .order_by(Inventory.current_stock.asc())
        .all()
    )

    items = [
        {
            "product_id": p.id,
            "name": p.name,
            "sku": p.sku,
            "current_stock": inv.current_stock,
            "reorder_threshold": inv.reorder_threshold,
            "shortfall": inv.reorder_threshold - inv.current_stock,
            "status": "Out of Stock" if inv.current_stock == 0 else "Low Stock",
            "supplier": sup.name,
        }
        for p, inv, sup in rows
    ]

    return {
        "facts": {"count": len(items), "items": items},
        "table": {
            "title": "Low-Stock & Out-of-Stock Products",
            "columns": ["Product", "Current Stock", "Reorder Threshold", "Status", "Supplier"],
            "rows": [
                [i["name"], str(i["current_stock"]), str(i["reorder_threshold"]), i["status"], i["supplier"]]
                for i in items
            ],
        },
    }


def get_out_of_stock_products(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True, Inventory.current_stock == 0)
        .all()
    )
    items = [
        {
            "product_id": p.id,
            "name": p.name,
            "sku": p.sku,
            "reorder_threshold": inv.reorder_threshold,
            "supplier": sup.name,
            "lead_time_days": sup.lead_time_days,
        }
        for p, inv, sup in rows
    ]
    return {
        "facts": {"count": len(items), "items": items},
        "table": {
            "title": "Out-of-Stock Products (Critical)",
            "columns": ["Product", "SKU", "Reorder Threshold", "Supplier", "Lead Time"],
            "rows": [
                [i["name"], i["sku"], str(i["reorder_threshold"]), i["supplier"], f"{i['lead_time_days']} days"]
                for i in items
            ],
        },
    }


def get_overstocked_products(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True, Inventory.current_stock > Inventory.max_stock)
        .order_by((Inventory.current_stock - Inventory.max_stock).desc())
        .all()
    )
    items = [
        {
            "product_id": p.id,
            "name": p.name,
            "current_stock": inv.current_stock,
            "max_stock": inv.max_stock,
            "excess_units": inv.current_stock - inv.max_stock,
            "tied_capital": round((inv.current_stock - inv.max_stock) * p.unit_cost, 2),
        }
        for p, inv in rows
    ]
    return {
        "facts": {"count": len(items), "items": items},
        "table": {
            "title": "Overstocked Products",
            "columns": ["Product", "Current Stock", "Max Capacity", "Excess Units", "Excess Capital"],
            "rows": [
                [i["name"], str(i["current_stock"]), str(i["max_stock"]), str(i["excess_units"]), f"₹{i['tied_capital']:,.2f}"]
                for i in items
            ],
        },
    }


def get_inventory_value(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_costs"):
        return err

    rows = (
        db.query(
            Product.category,
            func.sum(Inventory.current_stock).label("units"),
            func.sum(Inventory.current_stock * Product.unit_cost).label("cost_val"),
            func.sum(Inventory.current_stock * Product.selling_price).label("retail_val"),
        )
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
        .group_by(Product.category)
        .order_by(func.sum(Inventory.current_stock * Product.unit_cost).desc())
        .all()
    )

    total_cost = sum(float(r.cost_val or 0.0) for r in rows)
    total_retail = sum(float(r.retail_val or 0.0) for r in rows)
    total_units = sum(int(r.units or 0) for r in rows)

    return {
        "facts": {
            "total_units": total_units,
            "total_inventory_cost_value": round(total_cost, 2),
            "total_potential_retail_value": round(total_retail, 2),
            "potential_gross_margin": round(total_retail - total_cost, 2),
            "by_category": [
                {
                    "category": r.category,
                    "units": int(r.units),
                    "cost_value": round(float(r.cost_val), 2),
                    "retail_value": round(float(r.retail_val), 2),
                }
                for r in rows
            ],
        },
        "table": {
            "title": "Inventory Valuation by Category",
            "columns": ["Category", "Units", "Cost Value", "Potential Sales Value"],
            "rows": [
                [r.category, f"{int(r.units):,}", f"₹{float(r.cost_val):,.2f}", f"₹{float(r.retail_val):,.2f}"]
                for r in rows
            ],
        },
        "chart": {
            "title": "Inventory Cost Value by Category",
            "chart_type": "bar",
            "labels": [r.category for r in rows],
            "datasets": [
                {
                    "label": "Inventory Cost (₹)",
                    "data": [round(float(r.cost_val), 2) for r in rows],
                    "backgroundColor": "#6366f1",
                }
            ],
        },
    }


def get_demand_forecast(
    db: Session,
    user: User,
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
    days: int = 30,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_forecasts"):
        return err

    requested_days = max(1, min(int(days or 30), 365))
    if product_id is None and not product_name:
        # Aggregate forecast across top 5 products
        top_prods = (
            db.query(Product)
            .join(SaleItem, SaleItem.product_id == Product.id)
            .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
            .group_by(Product.id)
            .order_by(func.sum(SaleItem.line_total).desc())
            .limit(5)
            .all()
        )
        summaries = []
        for p in top_prods:
            fc = generate_product_forecast(db, p.id, horizon_days=requested_days, persist=False)
            if fc.get("sufficient_data"):
                summaries.append(fc)

        eff_days = summaries[0]["horizon_days"] if summaries else min(requested_days, 90)
        lim_msg = next((f.get("horizon_limitation") for f in summaries if f.get("horizon_limitation")), None)
        suff_req = all(f.get("sufficient_for_requested_horizon", True) for f in summaries) if summaries else False

        return {
            "facts": {
                "horizon_days": eff_days,
                "requested_horizon_days": requested_days,
                "sufficient_for_requested_horizon": suff_req,
                "horizon_limitation": lim_msg,
                "scope": "Top 5 products",
                "forecasts": [
                    {
                        "product_id": f["product_id"],
                        "product_name": f["product_name"],
                        "predicted_demand": f["total_predicted_demand"],
                        "avg_daily": f["avg_daily_predicted"],
                        "recent_avg_daily_actual": f["recent_avg_daily_actual"],
                        "trend": f["trend_direction"],
                        "model": f["model_name"],
                        "mae": f["mae"],
                        "history_days": f["history_days"],
                    }
                    for f in summaries
                ],
            },
            "table": {
                "title": f"{eff_days}-Day ML Demand Forecast (Top Products)",
                "columns": ["Product", f"{eff_days}d Predicted Units", "Avg Daily (vs Recent Actual)", "Trend", "Model / MAE"],
                "rows": [
                    [
                        f["product_name"],
                        f"{f['total_predicted_demand']:,.1f} {f['unit']}s",
                        f"{f['avg_daily_predicted']:.1f}/d (vs {f['recent_avg_daily_actual']:.1f}/d)",
                        f["trend_direction"].capitalize(),
                        f"{f['model_name']} (MAE {f['mae']})",
                    ]
                    for f in summaries
                ],
            },
            "chart": {
                "title": f"{eff_days}-Day Forecast Comparison",
                "chart_type": "bar",
                "labels": [f["product_name"] for f in summaries],
                "datasets": [
                    {
                        "label": f"Predicted {eff_days}d Units",
                        "data": [f["total_predicted_demand"] for f in summaries],
                        "backgroundColor": "#3b82f6",
                    }
                ],
            },
        }

    product = _resolve_product(db, product_id=product_id, product_name=product_name, workspace_id=user.workspace_id)
    if not product:
        return {"error": f"Product '{product_name or product_id}' was not found."}

    fc = generate_product_forecast(db, product.id, horizon_days=requested_days, persist=True)
    if not fc.get("sufficient_data"):
        return {
            "facts": {
                "product_name": product.name,
                "sufficient_data": False,
                "message": fc.get("message"),
                "history_days": fc.get("history_days", 0),
            }
        }

    eff_days = fc["horizon_days"]
    series = fc["forecast_series"]
    return {
        "facts": {
            "product_id": fc["product_id"],
            "product_name": fc["product_name"],
            "unit": fc["unit"],
            "horizon_days": eff_days,
            "requested_horizon_days": fc["requested_horizon_days"],
            "sufficient_data": True,
            "sufficient_for_requested_horizon": fc["sufficient_for_requested_horizon"],
            "horizon_limitation": fc.get("horizon_limitation"),
            "history_days": fc["history_days"],
            "model_name": fc["model_name"],
            "total_predicted_demand": fc["total_predicted_demand"],
            "avg_daily_predicted": fc["avg_daily_predicted"],
            "recent_avg_daily_actual": fc["recent_avg_daily_actual"],
            "prior_avg_daily_actual": fc["prior_avg_daily_actual"],
            "trend_direction": fc["trend_direction"],
            "trend_change_pct": fc["trend_change_pct"],
            "mae": fc["mae"],
            "avg_confidence_margin": fc.get("avg_confidence_margin"),
            "peak_weekday": fc["peak_weekday"],
            "lowest_weekday": fc["lowest_weekday"],
        },
        "table": {
            "title": f"{eff_days}-Day ML Forecast — {fc['product_name']}",
            "columns": ["Metric", "Value"],
            "rows": [
                ["ML Model & History Window", f"{fc['model_name']} ({fc['history_days']} days history)"],
                ["Predicted Total Demand", f"{fc['total_predicted_demand']:,.1f} {fc['unit']}s"],
                ["Predicted Daily Average", f"{fc['avg_daily_predicted']:.2f} {fc['unit']}s/day"],
                ["Recent 14d Actual Average", f"{fc['recent_avg_daily_actual']:.2f} {fc['unit']}s/day"],
                ["Demand Trend", f"{fc['trend_direction'].capitalize()} ({fc['trend_change_pct']:+.1f}%)"],
                ["Backtest MAE & 90% CI Uncertainty", f"MAE {fc['mae']} u/d (±{fc.get('avg_confidence_margin', 0)} u/d avg 90% CI)"],
            ],
        },
        "chart": {
            "title": f"{fc['product_name']} — {eff_days}-Day Demand Forecast",
            "chart_type": "line",
            "labels": [pt["date"] for pt in series],
            "datasets": [
                {
                    "label": "Predicted Demand",
                    "data": [pt["predicted_quantity"] for pt in series],
                    "borderColor": "#3b82f6",
                    "backgroundColor": "rgba(59, 130, 246, 0.16)",
                    "tension": 0.35,
                    "fill": True,
                },
                {
                    "label": "Upper Bound (90% CI)",
                    "data": [pt["confidence_upper"] for pt in series],
                    "borderColor": "#8b5cf6",
                    "tension": 0.35,
                },
            ],
        },
    }


def get_forecast_comparison(
    db: Session,
    user: User,
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_forecasts"):
        return err

    product = _resolve_product(db, product_id=product_id, product_name=product_name, workspace_id=user.workspace_id)
    if not product:
        return {"error": f"Product '{product_name or product_id}' was not found."}

    fc = generate_product_forecast(db, product.id, horizon_days=14, persist=False)
    if not fc.get("sufficient_data"):
        return {"facts": {"product_name": product.name, "sufficient_data": False, "message": fc.get("message")}}

    comp = fc["actual_vs_predicted"]
    return {
        "facts": {
            "product_name": fc["product_name"],
            "model_name": fc["model_name"],
            "mae": fc["mae"],
            "recent_14d_comparison": comp,
        },
        "chart": {
            "title": f"{fc['product_name']} — Actual vs ML Predicted (Last 14 Days)",
            "chart_type": "line",
            "labels": [c["date"] for c in comp],
            "datasets": [
                {
                    "label": "Actual Sales",
                    "data": [c["actual_quantity"] for c in comp],
                    "borderColor": "#10b981",
                    "tension": 0.3,
                },
                {
                    "label": "Model Predicted",
                    "data": [c["predicted_quantity"] for c in comp],
                    "borderColor": "#3b82f6",
                    "tension": 0.3,
                },
            ],
        },
    }


def get_restock_recommendations(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_restocking"):
        return err

    recs = compute_restock_recommendations(db, persist=False, workspace_id=user.workspace_id)
    total_cost = round(sum(r["estimated_cost"] for r in recs), 2)
    return {
        "facts": {
            "count": len(recs),
            "total_estimated_purchase_cost": total_cost,
            "recommendations": recs,
        },
        "table": {
            "title": "Smart Restocking Recommendations",
            "columns": ["Product", "Current Stock", "30d Demand", "Order Qty", "Est. Cost", "Priority", "Supplier"],
            "rows": [
                [
                    r["product_name"],
                    f"{r['current_stock']} {r['unit']}s",
                    f"{r['predicted_demand_30d']:.0f}",
                    f"{r['recommended_qty']} {r['unit']}s",
                    f"₹{r['estimated_cost']:,.2f}",
                    r["priority"].capitalize(),
                    r["supplier_name"],
                ]
                for r in recs
            ],
        },
        "chart": {
            "title": "Estimated Restock Purchase Cost by Product",
            "chart_type": "bar",
            "labels": [r["product_name"] for r in recs],
            "datasets": [
                {
                    "label": "Estimated Cost (₹)",
                    "data": [r["estimated_cost"] for r in recs],
                    "backgroundColor": "#f59e0b",
                }
            ],
        },
    }


def get_supplier_details(
    db: Session,
    user: User,
    supplier_id: Optional[int] = None,
    supplier_name: Optional[str] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    query = db.query(Supplier).filter(Supplier.workspace_id == user.workspace_id)
    if supplier_id is not None:
        query = query.filter(Supplier.id == int(supplier_id))
    elif supplier_name:
        query = query.filter(func.lower(Supplier.name).contains(supplier_name.strip().lower()))

    suppliers = query.order_by(Supplier.name.asc()).all()
    if not suppliers:
        return {"error": "No matching suppliers found."}

    data = []
    for s in suppliers:
        data.append({
            "id": s.id,
            "name": s.name,
            "contact_name": s.contact_name,
            "email": s.email,
            "phone": s.phone,
            "lead_time_days": s.lead_time_days,
            "reliability_score": s.reliability_score,
            "location": s.location,
            "products_supplied": [p.name for p in s.products],
        })

    return {
        "facts": {"suppliers": data},
        "table": {
            "title": "Wholesale Suppliers",
            "columns": ["Supplier", "Contact", "Lead Time", "Reliability", "Location", "Products"],
            "rows": [
                [
                    s["name"],
                    s["contact_name"],
                    f"{s['lead_time_days']} days",
                    f"{s['reliability_score']}%",
                    s["location"],
                    ", ".join(s["products_supplied"]),
                ]
                for s in data
            ],
        },
    }


def get_seasonal_analysis(
    db: Session,
    user: User,
    product_id: Optional[int] = None,
    product_name: Optional[str] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_forecasts"):
        return err

    product = _resolve_product(db, product_id=product_id, product_name=product_name, workspace_id=user.workspace_id)
    if not product:
        # Pick top product with strongest trend if none specified
        top = (
            db.query(Product)
            .join(SaleItem, SaleItem.product_id == Product.id)
            .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
            .group_by(Product.id)
            .order_by(func.sum(SaleItem.line_total).desc())
            .first()
        )
        product = top
    if not product:
        return {"error": "No products available for seasonal analysis."}

    fc = generate_product_forecast(db, product.id, horizon_days=30, persist=False)
    if not fc.get("sufficient_data"):
        return {"facts": {"product_name": product.name, "sufficient_data": False, "message": fc.get("message")}}

    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    weekday_avgs = fc.get("weekday_averages", {})
    ordered_labels = [d for d in weekday_order if d in weekday_avgs]

    return {
        "facts": {
            "product_name": fc["product_name"],
            "trend_direction": fc["trend_direction"],
            "trend_change_pct": fc["trend_change_pct"],
            "recent_avg_daily_actual": fc["recent_avg_daily_actual"],
            "prior_avg_daily_actual": fc["prior_avg_daily_actual"],
            "peak_weekday": fc["peak_weekday"],
            "lowest_weekday": fc["lowest_weekday"],
            "weekday_averages": weekday_avgs,
        },
        "chart": {
            "title": f"{fc['product_name']} — Day-of-Week Demand Pattern",
            "chart_type": "bar",
            "labels": ordered_labels,
            "datasets": [
                {
                    "label": f"Avg Daily Units ({fc['unit']}s)",
                    "data": [weekday_avgs[d] for d in ordered_labels],
                    "backgroundColor": "#8b5cf6",
                }
            ],
        },
    }


def get_monthly_performance(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    sales = db.query(Sale).filter(Sale.workspace_id == user.workspace_id).order_by(Sale.sale_date.asc()).all()
    buckets: Dict[str, Dict[str, float]] = {}
    for s in sales:
        ym = s.sale_date.strftime("%Y-%m")
        if ym not in buckets:
            buckets[ym] = {"revenue": 0.0, "cost": 0.0, "orders": 0}
        buckets[ym]["revenue"] += float(s.total_amount)
        buckets[ym]["cost"] += float(s.total_cost)
        buckets[ym]["orders"] += 1

    months = sorted(buckets.keys())
    month_list = []
    for idx, m in enumerate(months):
        rev = round(buckets[m]["revenue"], 2)
        cost = round(buckets[m]["cost"], 2)
        profit = round(rev - cost, 2)
        prev_rev = buckets[months[idx - 1]]["revenue"] if idx > 0 else 0.0
        growth = round(((rev - prev_rev) / prev_rev) * 100.0, 1) if prev_rev > 0 else None
        month_list.append({
            "month": m,
            "orders": int(buckets[m]["orders"]),
            "revenue": rev,
            "gross_profit": profit,
            "mom_growth_pct": growth,
        })

    return {
        "facts": {"months": month_list},
        "table": {
            "title": "Monthly Sales & Profit Performance",
            "columns": ["Month", "Orders", "Revenue", "Gross Profit", "MoM Growth"],
            "rows": [
                [
                    m["month"],
                    f"{m['orders']:,}",
                    f"₹{m['revenue']:,.2f}",
                    f"₹{m['gross_profit']:,.2f}",
                    f"{m['mom_growth_pct']:+.1f}%" if m["mom_growth_pct"] is not None else "Baseline",
                ]
                for m in month_list
            ],
        },
        "chart": {
            "title": "Monthly Revenue Trend",
            "chart_type": "line",
            "labels": [m["month"] for m in month_list],
            "datasets": [
                {
                    "label": "Monthly Revenue (₹)",
                    "data": [m["revenue"] for m in month_list],
                    "borderColor": "#3b82f6",
                    "backgroundColor": "rgba(59, 130, 246, 0.16)",
                    "tension": 0.3,
                    "fill": True,
                },
                {
                    "label": "Gross Profit (₹)",
                    "data": [m["gross_profit"] for m in month_list],
                    "borderColor": "#10b981",
                    "tension": 0.3,
                },
            ],
        },
    }


def get_customer_analysis(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    rows = (
        db.query(
            Sale.customer_name,
            Sale.customer_segment,
            func.count(Sale.id).label("orders"),
            func.sum(Sale.total_amount).label("revenue"),
        )
        .filter(Sale.workspace_id == user.workspace_id)
        .group_by(Sale.customer_name, Sale.customer_segment)
        .order_by(func.sum(Sale.total_amount).desc())
        .all()
    )
    return {
        "facts": {
            "customers": [
                {
                    "customer_name": r.customer_name,
                    "segment": r.customer_segment,
                    "orders": int(r.orders),
                    "revenue": round(float(r.revenue), 2),
                }
                for r in rows
            ]
        },
        "table": {
            "title": "Wholesale Customer Purchase Analysis",
            "columns": ["Customer", "Segment", "Orders", "Total Spend"],
            "rows": [
                [r.customer_name, r.customer_segment, f"{int(r.orders):,}", f"₹{float(r.revenue):,.2f}"]
                for r in rows
            ],
        },
    }


def get_payment_summary(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    rows = (
        db.query(
            Sale.payment_status,
            func.count(Sale.id).label("orders"),
            func.coalesce(func.sum(Sale.total_amount), 0.0).label("amount"),
        )
        .filter(Sale.workspace_id == user.workspace_id)
        .group_by(Sale.payment_status)
        .all()
    )
    pending_invoices = (
        db.query(Sale)
        .filter(Sale.workspace_id == user.workspace_id, Sale.payment_status != "paid")
        .order_by(Sale.sale_date.desc())
        .limit(10)
        .all()
    )

    breakdown = {
        r.payment_status: {"orders": int(r.orders), "amount": round(float(r.amount), 2)}
        for r in rows
    }
    return {
        "facts": {
            "breakdown": breakdown,
            "pending_invoices_count": len(pending_invoices),
            "pending_invoices": [
                {
                    "invoice_number": s.invoice_number,
                    "customer_name": s.customer_name,
                    "sale_date": s.sale_date.isoformat(),
                    "total_amount": s.total_amount,
                    "status": s.payment_status,
                }
                for s in pending_invoices
            ],
        },
        "table": {
            "title": "Invoice Payment Status Summary",
            "columns": ["Status", "Orders", "Total Amount"],
            "rows": [
                [status_name.capitalize(), f"{info['orders']:,}", f"₹{info['amount']:,.2f}"]
                for status_name, info in breakdown.items()
            ],
        },
    }


def compare_products(
    db: Session,
    user: User,
    product_names: Optional[List[str]] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_sales"):
        return err

    targets: List[Product] = []
    if product_names:
        for name in product_names[:5]:
            p = _resolve_product(db, product_name=name)
            if p and all(t.id != p.id for t in targets):
                targets.append(p)

    if len(targets) < 2:
        # Fall back to top 3 products by revenue when fewer than 2 matched
        top = (
            db.query(Product)
            .join(SaleItem, SaleItem.product_id == Product.id)
            .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
            .group_by(Product.id)
            .order_by(func.sum(SaleItem.line_total).desc())
            .limit(3)
            .all()
        )
        for p in top:
            if all(t.id != p.id for t in targets):
                targets.append(p)

    if not targets:
        return {"error": "No products available for comparison."}

    items = []
    for p in targets:
        inv = p.inventory
        stats = (
            db.query(
                func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
                func.coalesce(func.sum(SaleItem.line_total), 0.0).label("rev"),
                func.coalesce(func.sum(SaleItem.quantity * (SaleItem.unit_price - SaleItem.unit_cost)), 0.0).label("profit"),
            )
            .filter(SaleItem.product_id == p.id)
            .first()
        )
        fc = generate_product_forecast(db, p.id, horizon_days=30, persist=False)
        avg_daily = float(fc["avg_daily_predicted"]) if fc.get("sufficient_data") else 0.0
        stock = inv.current_stock if inv else 0
        days_cover = round(stock / avg_daily, 1) if avg_daily > 0 else 999.0
        margin_pct = round(((p.selling_price - p.unit_cost) / p.selling_price) * 100.0, 1) if p.selling_price > 0 else 0.0
        items.append({
            "product_id": p.id,
            "name": p.name,
            "category": p.category,
            "current_stock": stock,
            "days_of_cover": days_cover,
            "units_sold": int(stats.units or 0),
            "revenue": round(float(stats.rev or 0.0), 2),
            "gross_profit": round(float(stats.profit or 0.0), 2),
            "margin_pct": margin_pct,
            "predicted_30d_demand": round(float(fc.get("total_predicted_demand", 0.0)), 1),
            "trend": fc.get("trend_direction", "unknown"),
        })

    return {
        "facts": {"compared_products": items},
        "table": {
            "title": "Side-by-Side Product Comparison",
            "columns": ["Product", "Revenue", "Gross Profit", "Margin", "Stock (Cover)", "30d Forecast", "Trend"],
            "rows": [
                [
                    i["name"],
                    f"₹{i['revenue']:,.2f}",
                    f"₹{i['gross_profit']:,.2f}",
                    f"{i['margin_pct']}%",
                    f"{i['current_stock']} ({i['days_of_cover']}d)" if i["days_of_cover"] < 900 else str(i["current_stock"]),
                    f"{i['predicted_30d_demand']:,.1f}",
                    i["trend"].capitalize(),
                ]
                for i in items
            ],
        },
        "chart": {
            "title": "Product Comparison: Revenue vs. Gross Profit",
            "chart_type": "bar",
            "labels": [i["name"] for i in items],
            "datasets": [
                {"label": "Revenue (₹)", "data": [i["revenue"] for i in items], "backgroundColor": "#3b82f6"},
                {"label": "Gross Profit (₹)", "data": [i["gross_profit"] for i in items], "backgroundColor": "#10b981"},
            ],
        },
    }


def get_inventory_risk_matrix(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory, Supplier)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Supplier, Supplier.id == Product.supplier_id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
        .all()
    )

    matrix = []
    for p, inv, sup in rows:
        fc = generate_product_forecast(db, p.id, horizon_days=30, persist=False)
        avg_daily = float(fc["avg_daily_predicted"]) if fc.get("sufficient_data") else max(inv.reorder_threshold / 15.0, 1.0)
        days_cover = round(inv.current_stock / avg_daily, 1) if avg_daily > 0 else 999.0
        excess_capital = round(max(0, inv.current_stock - inv.max_stock) * p.unit_cost, 2)

        if inv.current_stock == 0:
            risk = "Critical"
        elif days_cover <= sup.lead_time_days or inv.current_stock <= inv.reorder_threshold:
            risk = "High"
        elif inv.current_stock > inv.max_stock:
            risk = "Medium"
        else:
            risk = "Low"

        matrix.append({
            "product_name": p.name,
            "current_stock": inv.current_stock,
            "avg_daily_demand": round(avg_daily, 2),
            "days_of_cover": days_cover,
            "lead_time_days": sup.lead_time_days,
            "excess_capital": excess_capital,
            "risk_level": risk,
        })

    rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    matrix.sort(key=lambda x: (rank.get(x["risk_level"], 4), x["days_of_cover"]))

    return {
        "facts": {
            "total_skus": len(matrix),
            "critical_count": sum(1 for m in matrix if m["risk_level"] == "Critical"),
            "high_risk_count": sum(1 for m in matrix if m["risk_level"] == "High"),
            "overstock_risk_count": sum(1 for m in matrix if m["excess_capital"] > 0),
            "total_excess_capital": round(sum(m["excess_capital"] for m in matrix), 2),
            "matrix": matrix,
        },
        "table": {
            "title": "Inventory Risk & Stock Cover Matrix",
            "columns": ["Product", "Stock", "Daily Demand", "Days of Cover", "Lead Time", "Risk"],
            "rows": [
                [
                    m["product_name"],
                    str(m["current_stock"]),
                    f"{m['avg_daily_demand']:.1f}/day",
                    f"{m['days_of_cover']:.1f} days" if m["days_of_cover"] < 900 else "90+ days",
                    f"{m['lead_time_days']} days",
                    m["risk_level"],
                ]
                for m in matrix
            ],
        },
        "chart": {
            "title": "Days of Stock Cover by Product",
            "chart_type": "bar",
            "labels": [m["product_name"] for m in matrix[:8]],
            "datasets": [
                {
                    "label": "Days of Cover",
                    "data": [min(m["days_of_cover"], 90.0) for m in matrix[:8]],
                    "backgroundColor": [
                        "#ef4444" if m["risk_level"] == "Critical"
                        else "#f59e0b" if m["risk_level"] == "High"
                        else "#8b5cf6" if m["risk_level"] == "Medium"
                        else "#10b981"
                        for m in matrix[:8]
                    ],
                }
            ],
        },
    }


def get_profitability_and_margin_analysis(db: Session, user: User) -> Dict[str, Any]:
    if err := _check_perm(user, "view_costs"):
        return err

    rows = (
        db.query(
            Product.name,
            Product.category,
            Product.unit_cost,
            Product.selling_price,
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("revenue"),
            func.coalesce(func.sum(SaleItem.quantity * (SaleItem.unit_price - SaleItem.unit_cost)), 0.0).label("profit"),
        )
        .outerjoin(SaleItem, SaleItem.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
        .group_by(Product.id, Product.name, Product.category, Product.unit_cost, Product.selling_price)
        .order_by(func.coalesce(func.sum(SaleItem.quantity * (SaleItem.unit_price - SaleItem.unit_cost)), 0.0).desc())
        .all()
    )

    items = []
    for r in rows:
        rev = float(r.revenue or 0.0)
        profit = float(r.profit or 0.0)
        margin = round(((r.selling_price - r.unit_cost) / r.selling_price) * 100.0, 1) if r.selling_price > 0 else 0.0
        items.append({
            "name": r.name,
            "category": r.category,
            "units_sold": int(r.units or 0),
            "revenue": round(rev, 2),
            "gross_profit": round(profit, 2),
            "margin_pct": margin,
        })

    total_rev = sum(i["revenue"] for i in items)
    total_profit = sum(i["gross_profit"] for i in items)
    avg_margin = round((total_profit / total_rev) * 100.0, 1) if total_rev > 0 else 0.0

    return {
        "facts": {
            "total_revenue": round(total_rev, 2),
            "total_gross_profit": round(total_profit, 2),
            "blended_margin_pct": avg_margin,
            "products": items,
        },
        "table": {
            "title": "Product Profitability & Margin Ranking",
            "columns": ["Product", "Category", "Revenue", "Gross Profit", "Margin %"],
            "rows": [
                [i["name"], i["category"], f"₹{i['revenue']:,.2f}", f"₹{i['gross_profit']:,.2f}", f"{i['margin_pct']}%"]
                for i in items
            ],
        },
        "chart": {
            "title": "Gross Profit Contribution by Product",
            "chart_type": "bar",
            "labels": [i["name"] for i in items[:8]],
            "datasets": [
                {"label": "Gross Profit (₹)", "data": [i["gross_profit"] for i in items[:8]], "backgroundColor": "#10b981"},
            ],
        },
    }


def simulate_restock_budget(
    db: Session,
    user: User,
    budget_limit: Optional[float] = None,
) -> Dict[str, Any]:
    if err := _check_perm(user, "view_restocking"):
        return err

    recs = compute_restock_recommendations(db, persist=False, workspace_id=user.workspace_id)
    total_needed = round(sum(r["estimated_cost"] for r in recs), 2)
    if budget_limit is None or budget_limit <= 0:
        selected = recs
        remaining = 0.0
    else:
        selected = []
        spent = 0.0
        for r in recs:
            if spent + r["estimated_cost"] <= budget_limit:
                selected.append(r)
                spent += r["estimated_cost"]
        remaining = round(budget_limit - spent, 2)

    allocated_cost = round(sum(r["estimated_cost"] for r in selected), 2)
    return {
        "facts": {
            "budget_limit": budget_limit,
            "total_full_restock_cost": total_needed,
            "allocated_cost": allocated_cost,
            "remaining_budget": remaining,
            "covered_skus": len(selected),
            "total_skus_needing_restock": len(recs),
            "selected_orders": selected,
        },
        "table": {
            "title": (
                f"Restock Purchase Plan (Budget: ₹{budget_limit:,.2f})"
                if budget_limit
                else "Full Recommended Restock Purchase Plan"
            ),
            "columns": ["Product", "Order Qty", "Est. Cost", "Priority", "Supplier"],
            "rows": [
                [
                    r["product_name"],
                    f"{r['recommended_qty']} {r['unit']}s",
                    f"₹{r['estimated_cost']:,.2f}",
                    r["priority"].capitalize(),
                    r["supplier_name"],
                ]
                for r in selected
            ],
        },
    }


def get_demand_trends_and_velocity(
    db: Session,
    user: User,
    filter_trend: Optional[str] = None,
) -> Dict[str, Any]:
    """Scan all active SKUs using ML forecasts & inventory turnover to detect declining/increasing demand and fast/slow-moving stock."""
    if err := _check_perm(user, "view_forecasts"):
        return err
    if err := _check_perm(user, "view_inventory"):
        return err

    rows = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.workspace_id == user.workspace_id, Product.is_active == True)
        .order_by(Product.name.asc())
        .all()
    )
    if not rows:
        return {"facts": {"items": [], "declining_products": [], "increasing_products": [], "fast_moving": [], "slow_moving": []}}

    analyzed = []
    for p, inv in rows:
        fc = generate_product_forecast(db, p.id, horizon_days=30, persist=False)
        sufficient = bool(fc.get("sufficient_data"))
        recent_daily = float(fc.get("recent_avg_daily_actual", 0.0)) if sufficient else 0.0
        pred_30d = float(fc.get("total_predicted_demand", 0.0)) if sufficient else 0.0
        trend_dir = fc.get("trend_direction", "insufficient_data") if sufficient else "insufficient_data"
        trend_pct = float(fc.get("trend_change_pct", 0.0)) if sufficient else 0.0
        cover_days = round(inv.current_stock / max(recent_daily, 0.01), 1) if recent_daily > 0 else 999.0

        analyzed.append({
            "product_id": p.id,
            "name": p.name,
            "category": p.category,
            "current_stock": inv.current_stock,
            "recent_daily_actual": round(recent_daily, 2),
            "predicted_30d": round(pred_30d, 1),
            "trend_direction": trend_dir,
            "trend_change_pct": trend_pct,
            "days_of_cover": cover_days,
            "model_name": fc.get("model_name", "InsufficientHistory"),
            "mae": fc.get("mae"),
        })

    # Classify fast-moving vs slow-moving relative to active daily turnover median
    sorted_rates = sorted(a["recent_daily_actual"] for a in analyzed)
    median_rate = sorted_rates[len(sorted_rates) // 2] if sorted_rates else 0.0
    for a in analyzed:
        if a["recent_daily_actual"] >= max(median_rate, 0.5) and a["days_of_cover"] <= 45:
            a["velocity"] = "Fast-Moving"
        elif a["recent_daily_actual"] < max(median_rate * 0.75, 0.5) or a["days_of_cover"] >= 60:
            a["velocity"] = "Slow-Moving"
        else:
            a["velocity"] = "Moderate"

    declining = [a for a in analyzed if a["trend_direction"] == "declining"]
    increasing = [a for a in analyzed if a["trend_direction"] == "increasing"]
    fast_moving = [a for a in analyzed if a["velocity"] == "Fast-Moving"]
    slow_moving = [a for a in analyzed if a["velocity"] == "Slow-Moving"]

    display_rows = analyzed
    if filter_trend == "declining" and declining:
        display_rows = declining
    elif filter_trend == "fast_moving" and fast_moving:
        display_rows = fast_moving
    elif filter_trend == "slow_moving" and slow_moving:
        display_rows = slow_moving

    return {
        "facts": {
            "total_skus": len(analyzed),
            "declining_products": declining,
            "increasing_products": increasing,
            "fast_moving_inventory": fast_moving,
            "slow_moving_inventory": slow_moving,
            "items": analyzed,
        },
        "table": {
            "title": "Demand Trends & Inventory Velocity Matrix (ML Scan)",
            "columns": ["Product", "Actual Daily", "30d Forecast", "Trend", "Velocity", "Stock / Cover"],
            "rows": [
                [
                    a["name"],
                    f"{a['recent_daily_actual']:.2f}/d",
                    f"{a['predicted_30d']:,.1f}",
                    f"{a['trend_direction'].capitalize()} ({a['trend_change_pct']:+.1f}%)",
                    a["velocity"],
                    f"{a['current_stock']} ({a['days_of_cover']}d)",
                ]
                for a in display_rows
            ],
        },
        "chart": {
            "title": "Daily Sales Velocity vs. 30d Predicted Daily Rate",
            "chart_type": "bar",
            "labels": [a["name"][:22] for a in display_rows[:8]],
            "datasets": [
                {
                    "label": "Recent Daily Actual",
                    "data": [a["recent_daily_actual"] for a in display_rows[:8]],
                    "backgroundColor": "#10b981",
                },
                {
                    "label": "ML Predicted Daily",
                    "data": [round(a["predicted_30d"] / 30.0, 2) for a in display_rows[:8]],
                    "backgroundColor": "#3b82f6",
                },
            ],
        },
    }


_BASE_TOOL_DECLARATIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "name": "get_business_overview",
        "description": "Retrieve executive business KPIs: total revenue, gross profit, current vs previous month revenue, inventory value, stock alerts, and top 5 products.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_sales_summary",
        "description": "Retrieve sales orders, revenue, gross profit, and category breakdown for a date range (YYYY-MM-DD).",
        "parameters": {
            "type": "object",
            "properties": {
                "start_date": {"type": "string", "description": "Start date YYYY-MM-DD (defaults to start of current month)."},
                "end_date": {"type": "string", "description": "End date YYYY-MM-DD (defaults to today)."},
            },
        },
    },
    {
        "type": "function",
        "name": "get_top_selling_products",
        "description": "Retrieve top-selling or lowest-selling products ranked by revenue and units sold.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Number of products to return (1-20)."},
                "ascending": {"type": "boolean", "description": "Set true for lowest-selling products, false for highest-selling."},
            },
        },
    },
    {
        "type": "function",
        "name": "get_product_details",
        "description": "Retrieve full product details, pricing, margin, current stock, sales totals, and supplier info.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "product_name": {"type": "string", "description": "Product name or keyword such as 'rice' or 'sugar'."},
            },
        },
    },
    {
        "type": "function",
        "name": "get_inventory_summary",
        "description": "Retrieve full inventory position across all active SKUs including low-stock, out-of-stock, and overstocked counts.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_low_stock_products",
        "description": "List products whose current stock is at or below their reorder threshold.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_out_of_stock_products",
        "description": "List products with zero units currently in stock.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_overstocked_products",
        "description": "List products whose current stock exceeds maximum warehouse capacity.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_inventory_value",
        "description": "Calculate total inventory valuation at cost and potential retail value broken down by category.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_demand_forecast",
        "description": "Run the ML forecasting model (XGBoost/GradientBoosting) on real historical sales to predict demand for 7, 15, or 30 days.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "product_name": {"type": "string", "description": "Product name or keyword (omit for top-5 aggregate forecast)."},
                "days": {"type": "integer", "description": "Forecast horizon in days (e.g., 7, 15, or 30)."},
            },
        },
    },
    {
        "type": "function",
        "name": "get_forecast_comparison",
        "description": "Compare recent actual daily sales against ML predicted sales for a product.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "product_name": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "get_restock_recommendations",
        "description": "Retrieve smart restocking recommendations with priorities, recommended order quantities, estimated costs, and supplier lead times.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_supplier_details",
        "description": "Retrieve supplier contact details, lead times, reliability scores, and products supplied.",
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_id": {"type": "integer"},
                "supplier_name": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "get_seasonal_analysis",
        "description": "Analyze demand trends (increasing/declining/stable) and day-of-week seasonality patterns for a product.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "product_name": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "get_monthly_performance",
        "description": "Compare monthly revenue, orders, gross profit, and month-over-month growth across months.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_customer_analysis",
        "description": "Analyze wholesale customer segments, order counts, and total spend.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_payment_summary",
        "description": "Summarize paid vs pending wholesale invoices and outstanding amounts.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "compare_products",
        "description": "Compare 2 to 5 products side by side on revenue, gross profit, margin %, current stock, days of cover, and 30-day ML forecast.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of product names or keywords to compare, e.g. ['rice', 'sugar'].",
                }
            },
        },
    },
    {
        "type": "function",
        "name": "get_inventory_risk_matrix",
        "description": "Compute days of stock cover, supplier lead-time coverage risk, and excess overstock capital across all active SKUs.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_profitability_and_margin_analysis",
        "description": "Analyze gross profit contribution and profit margin percentages across all products.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "simulate_restock_budget",
        "description": "Simulate a prioritized purchase order plan within an optional rupee (INR) budget.",
        "parameters": {
            "type": "object",
            "properties": {
                "budget_limit": {"type": "number", "description": "Optional maximum budget in INR (₹)."}
            },
        },
    },
    {
        "type": "function",
        "name": "research_external_market",
        "description": "Query live external public sources (Google Trends RSS, Google News RSS, reference summaries) for market trends, product demand, or industry news with dated citations.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Market research search query."},
                "region": {"type": "string", "description": "Region code or country/city such as 'IN' or 'US'."},
            },
            "required": ["query"],
        },
    },
    {
        "type": "function",
        "name": "discover_product_opportunities",
        "description": "Discover and score trending or seasonal business/product opportunities using live external research and an explainable weighted Opportunity Score (0-100) with wholesale/retail price bands and budget fit.",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Product category or keyword (e.g., 'trending products', 'organic products', 'summer products')."},
                "region": {"type": "string", "description": "Target region or city (e.g., 'India', 'Bangalore')."},
                "season": {"type": "string", "description": "Target season or event (e.g., 'summer', 'monsoon', 'winter', 'festival')."},
                "budget_inr": {"type": "number", "description": "Optional investment budget in INR (e.g., 200000 for 2 lakh)."},
                "limit": {"type": "integer", "description": "Number of opportunities to evaluate (1-6)."},
            },
        },
    },
    {
        "type": "function",
        "name": "analyze_regional_seasonality",
        "description": "Analyze Indian seasonal demand (summer, winter, monsoon, rainy, wedding, school reopening) and festivals (Diwali, Holi, Eid, Christmas, New Year, Pongal, Ugadi, Onam, Ganesh Chaturthi) for India or specific states/cities (e.g., Karnataka, Bengaluru, Maharashtra, Tamil Nadu, Kerala), returning product opportunities, preparation timeline, historical indicators, risks, and cited evidence.",
        "parameters": {
            "type": "object",
            "properties": {
                "season": {"type": "string", "description": "Season or festival/event (e.g., 'next summer', 'Diwali', 'monsoon', 'Ugadi', 'Onam', 'wedding')."},
                "region": {"type": "string", "description": "Country, Indian state, or city (e.g., 'India', 'Karnataka', 'Bengaluru', 'Tamil Nadu')."},
            },
        },
    },
    {
        "type": "function",
        "name": "research_competitors_and_market",
        "description": "Analyze market demand, competitor pricing tiers, saturation, and differentiation strategies for a product or category.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_or_category": {"type": "string"},
                "region": {"type": "string"},
            },
            "required": ["product_or_category"],
        },
    },
    {
        "type": "function",
        "name": "research_suppliers_and_sourcing",
        "description": "Find wholesale suppliers, manufacturers, B2B hubs, MOQ benchmarks, and logistics considerations combining DemandFlow DB suppliers and live external research.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string", "description": "Product to source (e.g., 'insulated water bottles', 'organic millets')."},
                "region": {"type": "string"},
            },
            "required": ["product_query"],
        },
    },
    {
        "type": "function",
        "name": "generate_marketing_strategy",
        "description": "Build a selective marketing strategy for a product with target personas, positioning, USP, pricing tiers, relevant channel selection (Instagram, Facebook, YouTube, WhatsApp Business, Google Ads, SEO, Email, Influencer — choosing only what fits), 30-day content calendar, Reel/post/ad/offer ideas, budget split (₹5k/₹10k/₹25k/₹50k/custom), KPIs, and risks.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_name": {"type": "string"},
                "region": {"type": "string"},
                "budget_inr": {"type": "number", "description": "Marketing/advertising budget in INR (e.g., 5000, 10000, 25000, 50000)."},
                "channel_focus": {"type": "string", "description": "Optional specific channel requested (e.g., 'Instagram')."},
                "is_total_capital": {"type": "boolean", "description": "False when budget_inr is direct ad/marketing budget; true only when allocating 20% from total business startup capital."},
            },
            "required": ["product_name"],
        },
    },
    {
        "type": "function",
        "name": "calculate_investment_and_financials",
        "description": "Validated financial profitability engine computing Revenue, Total Cost, Gross Profit, Net Profit, Margin %, ROI %, Break-even Units, Recommended Selling Price tiers, capital required, optional matching product opportunities under a budget, and Conservative/Expected/Optimistic scenarios.",
        "parameters": {
            "type": "object",
            "properties": {
                "investment_amount": {"type": "number", "description": "Total capital budget (e.g., 10000, 25000, 50000, 100000, 500000)."},
                "currency": {"type": "string", "description": "'INR' or 'USD'."},
                "wholesale_unit_cost": {"type": "number", "description": "Purchase cost per unit."},
                "selling_unit_price": {"type": "number", "description": "Unit selling price (omit to auto-calculate recommended selling price)."},
                "packaging_per_unit": {"type": "number"},
                "shipping_per_unit": {"type": "number"},
                "packaging_cost": {"type": "number", "description": "Total batch packaging expense (alternative to packaging_per_unit)."},
                "shipping_cost": {"type": "number", "description": "Total batch shipping expense (alternative to shipping_per_unit)."},
                "marketing_pct": {"type": "number"},
                "marketing_cost": {"type": "number", "description": "Fixed marketing expense amount."},
                "platform_fee_pct": {"type": "number", "description": "Marketplace commission % of revenue (0-60)."},
                "tax_pct": {"type": "number", "description": "Applicable GST/tax % (0-50)."},
                "operating_expenses": {"type": "number", "description": "Fixed warehouse/admin operating expenses."},
                "other_expenses": {"type": "number", "description": "Other user-provided fixed expenses."},
                "units_purchased": {"type": "integer", "description": "Exact purchase quantity (e.g., 500 units)."},
                "units_sold": {"type": "integer", "description": "Exact units sold (defaults to units_purchased)."},
                "target_margin_pct": {"type": "number", "description": "Desired net margin % when calculating recommended selling price."},
                "recommend_opportunities": {"type": "boolean", "description": "Set true when user asks what products they can start selling under their budget."},
                "product_name": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "compare_product_profitability",
        "description": "Compare profitability, revenue, gross/net profit, margin %, break-even units, and ROI % between 2 or more products using validated backend math.",
        "parameters": {
            "type": "object",
            "properties": {
                "products": {"type": "array", "items": {"type": "string"}, "description": "2 to 4 product names to compare profitability."},
                "investment_amount": {"type": "number"},
                "currency": {"type": "string"},
            },
            "required": ["products"],
        },
    },
    {
        "type": "function",
        "name": "predict_growth_scenarios",
        "description": "Forecast 3/6/12-month growth trajectories using internal ML models for existing DemandFlow products or Conservative/Expected/Optimistic scenario projections for new market products.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_name": {"type": "string"},
                "horizon_months": {"type": "integer"},
                "initial_monthly_units": {"type": "integer"},
                "unit_selling_price": {"type": "number"},
                "currency": {"type": "string"},
            },
            "required": ["product_name"],
        },
    },
    {
        "type": "function",
        "name": "research_google_trends",
        "description": "Retrieve permitted Google Trends entity autocomplete, daily India trends RSS, live search suggestions / related buyer queries, keyword comparisons, and access status (transparently noting that Google Trends values are normalized relative-interest indices, not sales volume).",
        "parameters": {
            "type": "object",
            "properties": {
                "keywords": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "1 to 4 product keywords to research or compare.",
                },
                "region": {"type": "string", "description": "Region or country code (e.g., 'IN', 'India', 'US')."},
                "timeframe": {"type": "string", "description": "Optional Trends window label, e.g. 'today 12-m'."},
            },
            "required": ["keywords"],
        },
    },
    {
        "type": "function",
        "name": "generate_product_research_report",
        "description": "Generate a full 11-section transparent Product Research Report covering market overview, demand evidence, search trend evidence, competition, price information, target customers, business opportunity, risks, and cited external sources.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_name": {"type": "string"},
                "region": {"type": "string"},
            },
            "required": ["product_name"],
        },
    },
    {
        "type": "function",
        "name": "compare_market_products",
        "description": "Compare 2 to 4 external market products or product categories side-by-side on opportunity score, demand assessment, competition, price estimates, investment requirements, advantages, and disadvantages.",
        "parameters": {
            "type": "object",
            "properties": {
                "products": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of 2-4 products or categories to compare.",
                },
                "region": {"type": "string"},
            },
            "required": ["products"],
        },
    },
    {
        "type": "function",
        "name": "compare_wholesale_suppliers",
        "description": "Compare retrieved wholesale suppliers/manufacturers on price, MOQ, location, product availability, shipping information, public verification/reputation indicators, and business suitability.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string", "description": "Product keyword to find and compare suppliers for."},
                "region": {"type": "string"},
            },
            "required": ["product_query"],
        },
    },
    {
        "type": "function",
        "name": "get_demand_trends_and_velocity",
        "description": "Scan all active DemandFlow products using ML demand forecasts and stock cover to identify products with declining demand, increasing demand, fast-moving inventory, and slow-moving inventory.",
        "parameters": {
            "type": "object",
            "properties": {
                "filter_trend": {"type": "string", "description": "Optional filter: 'declining', 'fast_moving', or 'slow_moving'."},
            },
        },
    },
    {
        "type": "function",
        "name": "generate_product_visual",
        "description": "Generate a visual product mockup, packaging concept, or promotional preview image using Gemini Nano Banana 2.1 when the user explicitly requests an image or visual preview.",
        "parameters": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Clear visual description of the product or packaging mockup to generate."},
                "product_name": {"type": "string", "description": "Optional product title for image captioning."},
            },
            "required": ["prompt"],
        },
    },
    {
        "type": "function",
        "name": "navigate_to_page",
        "description": (
            "Provide an in-app clickable link or trigger an immediate redirect to a DemandFlow AI module page: "
            "'dashboard' (/dashboard - Overview KPIs), 'products' (/products - Add/edit products, upload photos, track SKUs, quick sales), "
            "'inventory' (/inventory - Warehouse stock & ML restocking), 'sales' (/sales - Wholesale sales ledger), "
            "or 'forecasting' (/forecasting - ML demand forecasting). Set auto_redirect=true when the user explicitly asks to open, go to, or redirect to a page."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "page": {
                    "type": "string",
                    "description": "Target page key: 'dashboard', 'products', 'inventory', 'sales', or 'forecasting'.",
                },
                "auto_redirect": {
                    "type": "boolean",
                    "description": "True when the user explicitly asks to open, navigate, or redirect there now; false to only attach a clickable link button.",
                },
                "reason": {
                    "type": "string",
                    "description": "Optional brief context for why this page helps the user.",
                },
            },
            "required": ["page"],
        },
    },
]


TOOL_REGISTRY = ToolRegistry()

_LEGACY_TOOL_PERMS = {
    "get_business_overview": "view_sales",
    "get_sales_summary": "view_sales",
    "get_top_selling_products": "view_sales",
    "get_product_details": "view_inventory",
    "get_inventory_summary": "view_inventory",
    "get_low_stock_products": "view_inventory",
    "get_out_of_stock_products": "view_inventory",
    "get_overstocked_products": "view_inventory",
    "get_inventory_value": "view_costs",
    "get_demand_forecast": "view_forecasts",
    "get_forecast_comparison": "view_forecasts",
    "get_restock_recommendations": "view_restocking",
    "get_supplier_details": "view_inventory",
    "get_seasonal_analysis": "view_forecasts",
    "get_monthly_performance": "view_sales",
    "get_customer_analysis": "view_sales",
    "get_payment_summary": "view_sales",
    "compare_products": "view_sales",
    "get_inventory_risk_matrix": "view_inventory",
    "get_profitability_and_margin_analysis": "view_costs",
    "simulate_restock_budget": "view_restocking",
    "get_demand_trends_and_velocity": "view_forecasts",
}

_LEGACY_STAGE_LABELS = {
    "research_external_market": "Researching market data...",
    "discover_product_opportunities": "Researching market data...",
    "analyze_regional_seasonality": "Researching market data...",
    "research_competitors_and_market": "Researching market data...",
    "compare_products": "Comparing products...",
    "get_top_selling_products": "Comparing products...",
    "get_forecast_comparison": "Comparing products...",
    "calculate_investment_and_financials": "Calculating profitability...",
    "get_profitability_and_margin_analysis": "Calculating profitability...",
    "simulate_restock_budget": "Calculating profitability...",
    "get_inventory_value": "Calculating profitability...",
    "research_suppliers_and_sourcing": "Researching supplier sourcing...",
    "get_supplier_details": "Researching supplier sourcing...",
    "get_demand_forecast": "Running demand forecasting models...",
    "predict_growth_scenarios": "Running demand forecasting models...",
    "get_seasonal_analysis": "Running demand forecasting models...",
    "generate_marketing_strategy": "Preparing marketing strategy...",
    "research_google_trends": "Checking Google Trends & live search interest...",
    "generate_product_research_report": "Preparing product research report...",
    "compare_market_products": "Comparing products & categories...",
    "compare_wholesale_suppliers": "Comparing wholesale suppliers...",
    "compare_product_profitability": "Calculating profitability...",
    "get_demand_trends_and_velocity": "Running demand forecasting models...",
    "generate_product_visual": "Generating visual preview...",
    "navigate_to_page": "Preparing page link...",
}


def _validate_positive_bounds(args: Dict[str, Any]) -> Dict[str, Any]:
    cleaned = dict(args)
    if "days" in cleaned and cleaned["days"] is not None:
        cleaned["days"] = max(1, min(int(cleaned["days"]), 365))
    if "limit" in cleaned and cleaned["limit"] is not None:
        cleaned["limit"] = max(1, min(int(cleaned["limit"]), 20))
    if "horizon_months" in cleaned and cleaned["horizon_months"] is not None:
        cleaned["horizon_months"] = max(1, min(int(cleaned["horizon_months"]), 24))
    if "investment_amount" in cleaned and cleaned["investment_amount"] is not None:
        amt = float(cleaned["investment_amount"])
        if amt <= 0 or amt > 1e10:
            raise ValueError("investment_amount must be between 1 and 10,000,000,000.")
        cleaned["investment_amount"] = amt
    if "budget_limit" in cleaned and cleaned["budget_limit"] is not None:
        b = float(cleaned["budget_limit"])
        if b < 0:
            raise ValueError("budget_limit cannot be negative.")
        cleaned["budget_limit"] = b
    if "units_purchased" in cleaned and cleaned["units_purchased"] is not None:
        uq = int(cleaned["units_purchased"])
        if uq <= 0 or uq > 10000000:
            raise ValueError("units_purchased must be between 1 and 10,000,000.")
        cleaned["units_purchased"] = uq
    if "units_sold" in cleaned and cleaned["units_sold"] is not None:
        us = int(cleaned["units_sold"])
        if us < 0 or us > 10000000:
            raise ValueError("units_sold must be non-negative.")
        cleaned["units_sold"] = us
    for nn_key in ["wholesale_unit_cost", "selling_unit_price", "packaging_per_unit", "shipping_per_unit", "marketing_cost", "operating_expenses", "other_expenses"]:
        if nn_key in cleaned and cleaned[nn_key] is not None:
            v = float(cleaned[nn_key])
            if v < 0:
                raise ValueError(f"{nn_key} cannot be negative.")
            cleaned[nn_key] = v
    return cleaned


def generate_product_visual(prompt: str, product_name: str = "") -> Dict[str, Any]:
    """Generate a product mockup or visual preview using Gemini Nano Banana 2.1 Interactions API."""
    from app.core.config import get_settings

    settings = get_settings()
    key = (settings.GEMINI_API_KEY or "").strip()
    if not key or key == "your_api_key":
        return {"facts": {"generated": False, "error": "GEMINI_API_KEY is not configured for image generation."}}

    clean_prompt = " ".join((prompt or "").strip().split())[:400]
    if not clean_prompt:
        raise ValueError("Visual prompt cannot be empty.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=20000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        interaction = client.interactions.create(
            model="gemini-nano-banana-2.1",
            input=f"Clean studio commercial product photograph on a subtle dark slate backdrop: {clean_prompt}",
        )
        out_img = getattr(interaction, "output_image", None)
        if not out_img or not getattr(out_img, "data", None):
            return {"facts": {"generated": False, "error": "No image was returned by Nano Banana 2.1."}}

        mime = getattr(out_img, "mime_type", None) or "image/png"
        b64 = out_img.data if isinstance(out_img.data, str) else out_img.data.decode("utf-8")
        caption = (product_name or clean_prompt)[:120]
        return {
            "facts": {
                "generated": True,
                "model": "gemini-nano-banana-2.1",
                "caption": caption,
            },
            "generated_images": [
                {
                    "data_url": f"data:{mime};base64,{b64}",
                    "caption": caption,
                    "model": "gemini-nano-banana-2.1",
                }
            ],
        }
    except Exception as exc:
        err_str = str(exc)
        if "429" in err_str or "free tier" in err_str.lower() or "rate limit" in err_str.lower():
            return {
                "facts": {
                    "generated": False,
                    "error": "AI studio image generation requires a paid Gemini image-generation tier (current key has Free Tier quota 0 for Nano Banana 2.1). You can still upload your own product photos directly in chat or in the Products & Tracking page.",
                }
            }
        return {"facts": {"generated": False, "error": f"Image preview unavailable right now: {err_str[:180]}"}}


_PAGE_ROUTES: Dict[str, tuple[str, str, str]] = {
    "dashboard": ("/dashboard", "Overview Dashboard", "Revenue KPIs, stock alerts, and monthly trends"),
    "overview": ("/dashboard", "Overview Dashboard", "Revenue KPIs, stock alerts, and monthly trends"),
    "home": ("/dashboard", "Overview Dashboard", "Revenue KPIs, stock alerts, and monthly trends"),
    "products": ("/products", "Products & Tracking", "Add/edit SKUs, upload product photos, adjust stock & record sales"),
    "product": ("/products", "Products & Tracking", "Add/edit SKUs, upload product photos, adjust stock & record sales"),
    "tracking": ("/products", "Products & Tracking", "Add/edit SKUs, upload product photos, adjust stock & record sales"),
    "catalog": ("/products", "Products & Tracking", "Add/edit SKUs, upload product photos, adjust stock & record sales"),
    "add_product": ("/products", "Products & Tracking", "Add/edit SKUs, upload product photos, adjust stock & record sales"),
    "inventory": ("/inventory", "Inventory & Restocking", "Live stock levels, reorder alerts, and ML restock priorities"),
    "stock": ("/inventory", "Inventory & Restocking", "Live stock levels, reorder alerts, and ML restock priorities"),
    "restock": ("/inventory", "Inventory & Restocking", "Live stock levels, reorder alerts, and ML restock priorities"),
    "restocking": ("/inventory", "Inventory & Restocking", "Live stock levels, reorder alerts, and ML restock priorities"),
    "sales": ("/sales", "Wholesale Sales Ledger", "Invoices, customer segments, revenue and profit history"),
    "ledger": ("/sales", "Wholesale Sales Ledger", "Invoices, customer segments, revenue and profit history"),
    "orders": ("/sales", "Wholesale Sales Ledger", "Invoices, customer segments, revenue and profit history"),
    "invoices": ("/sales", "Wholesale Sales Ledger", "Invoices, customer segments, revenue and profit history"),
    "forecasting": ("/forecasting", "ML Demand Forecasting", "7/15/30-day XGBoost demand predictions and backtest accuracy"),
    "forecast": ("/forecasting", "ML Demand Forecasting", "7/15/30-day XGBoost demand predictions and backtest accuracy"),
    "ml": ("/forecasting", "ML Demand Forecasting", "7/15/30-day XGBoost demand predictions and backtest accuracy"),
}


def navigate_to_page(
    page: str,
    auto_redirect: bool = False,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a validated DemandFlow internal route link and optional redirect target."""
    key = (page or "").strip().lower().lstrip("/").replace(" ", "_").replace("-", "_")
    if key not in _PAGE_ROUTES:
        for alias, route_info in _PAGE_ROUTES.items():
            if alias in key:
                path, title, desc = route_info
                break
        else:
            raise ValueError(
                f"Unknown DemandFlow page '{page}'. Choose from dashboard, products, inventory, sales, or forecasting."
            )
    else:
        path, title, desc = _PAGE_ROUTES[key]

    return {
        "facts": {
            "page": key,
            "path": path,
            "title": title,
            "description": reason or desc,
            "auto_redirect": bool(auto_redirect),
            "markdown_link": f"[Open {title}]({path})",
        },
        "action_links": [
            {
                "label": f"Open {title}",
                "url": path,
                "description": reason or desc,
                "external": False,
            }
        ],
        "redirect_to": path if auto_redirect else None,
    }


def _build_legacy_dispatch(db: Session, user: User, args: Dict[str, Any]) -> Dict[str, Callable[[], Dict[str, Any]]]:
    return {
        "get_business_overview": lambda: get_business_overview(db, user),
        "get_sales_summary": lambda: get_sales_summary(
            db, user, start_date=args.get("start_date"), end_date=args.get("end_date")
        ),
        "get_top_selling_products": lambda: get_top_selling_products(
            db, user, limit=args.get("limit", 5), ascending=bool(args.get("ascending", False))
        ),
        "get_product_details": lambda: get_product_details(
            db, user, product_id=args.get("product_id"), product_name=args.get("product_name")
        ),
        "get_inventory_summary": lambda: get_inventory_summary(db, user),
        "get_low_stock_products": lambda: get_low_stock_products(db, user),
        "get_out_of_stock_products": lambda: get_out_of_stock_products(db, user),
        "get_overstocked_products": lambda: get_overstocked_products(db, user),
        "get_inventory_value": lambda: get_inventory_value(db, user),
        "get_demand_forecast": lambda: get_demand_forecast(
            db,
            user,
            product_id=args.get("product_id"),
            product_name=args.get("product_name"),
            days=args.get("days", 30),
        ),
        "get_forecast_comparison": lambda: get_forecast_comparison(
            db, user, product_id=args.get("product_id"), product_name=args.get("product_name")
        ),
        "get_restock_recommendations": lambda: get_restock_recommendations(db, user),
        "get_supplier_details": lambda: get_supplier_details(
            db, user, supplier_id=args.get("supplier_id"), supplier_name=args.get("supplier_name")
        ),
        "get_seasonal_analysis": lambda: get_seasonal_analysis(
            db, user, product_id=args.get("product_id"), product_name=args.get("product_name")
        ),
        "get_monthly_performance": lambda: get_monthly_performance(db, user),
        "get_customer_analysis": lambda: get_customer_analysis(db, user),
        "get_payment_summary": lambda: get_payment_summary(db, user),
        "compare_products": lambda: compare_products(db, user, product_names=args.get("product_names")),
        "get_inventory_risk_matrix": lambda: get_inventory_risk_matrix(db, user),
        "get_profitability_and_margin_analysis": lambda: get_profitability_and_margin_analysis(db, user),
        "simulate_restock_budget": lambda: simulate_restock_budget(db, user, budget_limit=args.get("budget_limit")),
        "research_external_market": lambda: run_external_market_research(
            query=str(args.get("query", "trending wholesale products")),
            region=str(args.get("region", "IN")),
        ),
        "discover_product_opportunities": lambda: discover_product_opportunities(
            topic=str(args.get("topic", "trending products")),
            region=str(args.get("region", "India")),
            season=args.get("season"),
            budget_inr=args.get("budget_inr"),
            limit=int(args.get("limit", 4) or 4),
        ),
        "analyze_regional_seasonality": lambda: analyze_regional_seasonality(
            season=args.get("season"),
            region=str(args.get("region", "India")),
            db=db,
            workspace_id=user.workspace_id,
        ),
        "research_competitors_and_market": lambda: research_competitors_and_market(
            product_or_category=str(args.get("product_or_category", "wholesale products")),
            region=str(args.get("region", "India")),
        ),
        "research_suppliers_and_sourcing": lambda: research_suppliers_and_sourcing(
            db=db,
            product_query=str(args.get("product_query", "wholesale products")),
            region=str(args.get("region", "India")),
            workspace_id=user.workspace_id,
        ),
        "generate_marketing_strategy": lambda: generate_marketing_strategy(
            product_name=str(args.get("product_name", "Selected Product")),
            region=str(args.get("region", "India")),
            budget_inr=args.get("budget_inr"),
            channel_focus=args.get("channel_focus"),
            is_total_capital=bool(args.get("is_total_capital", False)),
        ),
        "calculate_investment_and_financials": lambda: calculate_investment_and_financials(
            investment_amount=float(args["investment_amount"]) if args.get("investment_amount") is not None else (None if args.get("units_purchased") is not None else 200000.0),
            currency=str(args.get("currency") or "INR"),
            wholesale_unit_cost=float(args["wholesale_unit_cost"]) if args.get("wholesale_unit_cost") is not None else None,
            selling_unit_price=float(args["selling_unit_price"]) if args.get("selling_unit_price") is not None else None,
            packaging_per_unit=float(args["packaging_per_unit"]) if args.get("packaging_per_unit") is not None else 18.0,
            shipping_per_unit=float(args["shipping_per_unit"]) if args.get("shipping_per_unit") is not None else 32.0,
            packaging_cost=float(args["packaging_cost"]) if args.get("packaging_cost") is not None else None,
            shipping_cost=float(args["shipping_cost"]) if args.get("shipping_cost") is not None else None,
            marketing_pct=float(args["marketing_pct"]) if args.get("marketing_pct") is not None else 15.0,
            product_name=str(args.get("product_name") or "Selected Product"),
            units_purchased=int(args["units_purchased"]) if args.get("units_purchased") is not None else None,
            units_sold=int(args["units_sold"]) if args.get("units_sold") is not None else None,
            marketing_cost=float(args["marketing_cost"]) if args.get("marketing_cost") is not None else None,
            platform_fee_pct=float(args["platform_fee_pct"]) if args.get("platform_fee_pct") is not None else 0.0,
            tax_pct=float(args["tax_pct"]) if args.get("tax_pct") is not None else 0.0,
            operating_expenses=float(args["operating_expenses"]) if args.get("operating_expenses") is not None else 0.0,
            other_expenses=float(args["other_expenses"]) if args.get("other_expenses") is not None else 0.0,
            target_margin_pct=float(args["target_margin_pct"]) if args.get("target_margin_pct") is not None else 30.0,
            recommend_opportunities=bool(args.get("recommend_opportunities", False)),
        ),
        "compare_product_profitability": lambda: compare_product_profitability_tool(
            db=db,
            products=list(args.get("products") or ["Insulated Water Bottles", "Organic Millets"]),
            investment_amount=float(args.get("investment_amount") or 100000.0),
            currency=str(args.get("currency") or "INR"),
            workspace_id=user.workspace_id,
        ),
        "predict_growth_scenarios": lambda: predict_growth_scenarios(
            db=db,
            product_name=str(args.get("product_name", "Selected Product")),
            horizon_months=int(args.get("horizon_months") or 12),
            initial_monthly_units=int(args.get("initial_monthly_units") or 120),
            unit_selling_price=float(args.get("unit_selling_price") or 420.0),
            currency=str(args.get("currency") or "INR"),
            workspace_id=user.workspace_id,
        ),
        "research_google_trends": lambda: research_google_trends_tool(
            keywords=list(args.get("keywords") or ["trending products"]),
            region=str(args.get("region") or "IN"),
            timeframe=str(args.get("timeframe") or "today 12-m"),
        ),
        "generate_product_research_report": lambda: generate_product_research_report(
            product_name=str(args.get("product_name") or "Insulated Water Bottles"),
            region=str(args.get("region") or "India"),
        ),
        "compare_market_products": lambda: compare_market_products(
            products=list(args.get("products") or ["Organic Millets", "Eco Packaging"]),
            region=str(args.get("region") or "India"),
        ),
        "compare_wholesale_suppliers": lambda: compare_wholesale_suppliers(
            db=db,
            product_query=str(args.get("product_query") or ""),
            region=str(args.get("region") or "India"),
            workspace_id=user.workspace_id,
        ),
        "get_demand_trends_and_velocity": lambda: get_demand_trends_and_velocity(
            db=db,
            user=user,
            filter_trend=args.get("filter_trend"),
        ),
        "generate_product_visual": lambda: generate_product_visual(
            prompt=str(args.get("prompt") or ""),
            product_name=str(args.get("product_name") or ""),
        ),
        "navigate_to_page": lambda: navigate_to_page(
            page=str(args.get("page") or "dashboard"),
            auto_redirect=bool(args.get("auto_redirect", False)),
            reason=args.get("reason"),
        ),
    }


def _register_default_tools() -> None:
    for decl in _BASE_TOOL_DECLARATIONS:
        t_name = decl["name"]

        def _make_handler(name_ref: str):
            def _h(db: Session, user: User, clean_args: Dict[str, Any]) -> Dict[str, Any]:
                return _build_legacy_dispatch(db, user, clean_args)[name_ref]()
            return _h

        TOOL_REGISTRY.register(
            ToolSpec(
                name=t_name,
                description=decl["description"],
                parameters=decl["parameters"],
                handler=_make_handler(t_name),
                required_permission=_LEGACY_TOOL_PERMS.get(t_name, "use_copilot"),
                stage_label=_LEGACY_STAGE_LABELS.get(t_name, "Querying DemandFlow business database..."),
                validator=_validate_positive_bounds,
            )
        )


_register_default_tools()
TOOL_DECLARATIONS = TOOL_REGISTRY.declarations()


def execute_tool(
    db: Session,
    user: User,
    tool_name: str,
    arguments: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate tool name, permissions, and arguments via TOOL_REGISTRY, then execute."""
    return TOOL_REGISTRY.execute(db, user, tool_name, arguments)
