from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.business import Product


def _round2(val: float) -> float:
    return round(float(val), 2)


def validate_positive_non_negative(
    investment_amount: Optional[float] = None,
    units_purchased: Optional[int] = None,
    units_sold: Optional[int] = None,
    wholesale_unit_cost: float = 0.0,
    selling_unit_price: Optional[float] = None,
    packaging_per_unit: float = 0.0,
    shipping_per_unit: float = 0.0,
    marketing_cost: Optional[float] = None,
    marketing_pct: float = 0.0,
    platform_fee_pct: float = 0.0,
    tax_pct: float = 0.0,
    operating_expenses: float = 0.0,
    other_expenses: float = 0.0,
) -> None:
    """Reject negative, invalid, or mathematically impossible financial inputs."""
    if investment_amount is not None and float(investment_amount) <= 0:
        raise ValueError("investment_amount must be greater than zero.")
    if units_purchased is not None and int(units_purchased) <= 0:
        raise ValueError("units_purchased must be a positive integer.")
    if units_sold is not None and int(units_sold) < 0:
        raise ValueError("units_sold cannot be negative.")
    if units_purchased is not None and units_sold is not None and int(units_sold) > int(units_purchased):
        raise ValueError("units_sold cannot exceed units_purchased.")
    if float(wholesale_unit_cost) < 0:
        raise ValueError("wholesale_unit_cost cannot be negative.")
    if selling_unit_price is not None and float(selling_unit_price) < 0:
        raise ValueError("selling_unit_price cannot be negative.")
    for name, val in [
        ("packaging_per_unit", packaging_per_unit),
        ("shipping_per_unit", shipping_per_unit),
        ("operating_expenses", operating_expenses),
        ("other_expenses", other_expenses),
    ]:
        if float(val) < 0:
            raise ValueError(f"{name} cannot be negative.")
    if marketing_cost is not None and float(marketing_cost) < 0:
        raise ValueError("marketing_cost cannot be negative.")
    if not (0.0 <= float(marketing_pct) <= 80.0):
        raise ValueError("marketing_pct must be between 0 and 80.")
    if not (0.0 <= float(platform_fee_pct) <= 60.0):
        raise ValueError("platform_fee_pct must be between 0 and 60.")
    if not (0.0 <= float(tax_pct) <= 50.0):
        raise ValueError("tax_pct must be between 0 and 50.")
    if float(platform_fee_pct) + float(tax_pct) >= 95.0:
        raise ValueError("Combined platform_fee_pct and tax_pct must be below 95%.")


def _compute_single_scenario(
    units_purchased: int,
    units_sold: int,
    unit_cost: float,
    sell_price: float,
    pkg_per_unit: float,
    ship_per_unit: float,
    fixed_marketing: float,
    operating_expenses: float,
    other_expenses: float,
    platform_fee_pct: float,
    tax_pct: float,
    investment_base: Optional[float] = None,
) -> Dict[str, Any]:
    """Evaluate exact deterministic financial equations for one scenario."""
    revenue = _round2(sell_price * units_sold)
    purchase_cost = _round2(unit_cost * units_purchased)
    # COGS corresponds to units purchased in single-cycle batch or units sold; report total purchase cost clearly
    cogs_sold = _round2(unit_cost * units_sold)
    total_packaging = _round2(pkg_per_unit * units_purchased)
    total_shipping = _round2(ship_per_unit * units_sold)
    platform_fees = _round2(revenue * (platform_fee_pct / 100.0))
    taxes = _round2(revenue * (tax_pct / 100.0))
    fixed_total = _round2(fixed_marketing + operating_expenses + other_expenses)

    total_expenses = _round2(
        purchase_cost
        + total_shipping
        + total_packaging
        + fixed_marketing
        + platform_fees
        + taxes
        + operating_expenses
        + other_expenses
    )

    gross_profit = _round2(revenue - purchase_cost)
    gross_profit_on_sold = _round2(revenue - cogs_sold)
    net_profit = _round2(revenue - total_expenses)
    profit_margin_pct = round((net_profit / revenue) * 100.0, 2) if revenue > 0 else 0.0
    gross_margin_pct = round((gross_profit / revenue) * 100.0, 2) if revenue > 0 else 0.0

    capital_required = _round2(
        purchase_cost + total_shipping + total_packaging + fixed_marketing + operating_expenses + other_expenses
    )
    roi_denominator = float(investment_base) if (investment_base and investment_base > 0) else capital_required
    roi_pct = round((net_profit / roi_denominator) * 100.0, 2) if roi_denominator > 0 else 0.0

    var_cost_per_unit = (
        unit_cost
        + pkg_per_unit
        + ship_per_unit
        + (sell_price * (platform_fee_pct + tax_pct) / 100.0)
    )
    contribution_per_unit = _round2(sell_price - var_cost_per_unit)
    if fixed_total == 0:
        break_even_units: Optional[int] = 0 if contribution_per_unit > 0 else None
    elif contribution_per_unit > 0:
        break_even_units = math.ceil(fixed_total / contribution_per_unit)
    else:
        break_even_units = None

    return {
        "units_purchased": units_purchased,
        "units_sold": units_sold,
        "selling_unit_price": _round2(sell_price),
        "revenue": revenue,
        "purchase_cost": purchase_cost,
        "cogs_sold": cogs_sold,
        "total_packaging": total_packaging,
        "total_shipping": total_shipping,
        "marketing_cost": _round2(fixed_marketing),
        "platform_fees": platform_fees,
        "taxes": taxes,
        "operating_expenses": _round2(operating_expenses),
        "other_expenses": _round2(other_expenses),
        "fixed_costs": fixed_total,
        "total_expenses": total_expenses,
        "capital_required": capital_required,
        "gross_profit": gross_profit,
        "gross_profit_on_sold": gross_profit_on_sold,
        "net_profit": net_profit,
        "gross_margin_pct": gross_margin_pct,
        "net_margin_pct": profit_margin_pct,
        "roi_pct": roi_pct,
        "contribution_per_unit": contribution_per_unit,
        "break_even_units": break_even_units,
    }


def compute_business_financials(
    product_name: str = "Selected Product",
    investment_amount: Optional[float] = 100000.0,
    units_purchased: Optional[int] = None,
    units_sold: Optional[int] = None,
    wholesale_unit_cost: float = 220.0,
    selling_unit_price: Optional[float] = 420.0,
    packaging_per_unit: float = 18.0,
    shipping_per_unit: float = 32.0,
    packaging_cost: Optional[float] = None,
    shipping_cost: Optional[float] = None,
    marketing_cost: Optional[float] = None,
    marketing_pct: float = 15.0,
    platform_fee_pct: float = 0.0,
    tax_pct: float = 0.0,
    operating_expenses: float = 0.0,
    other_expenses: float = 0.0,
    target_margin_pct: float = 30.0,
    currency: str = "INR",
) -> Dict[str, Any]:
    """
    Validated Phase 7 Financial & Profitability Engine.
    Computes Revenue, Total Cost, Gross Profit, Net Profit, Margin %, ROI %, Break-even Units,
    Recommended Selling Price Tiers, and Conservative / Expected / Optimistic scenarios.
    """
    if packaging_cost is not None and float(packaging_cost) < 0:
        raise ValueError("packaging_cost cannot be negative.")
    if shipping_cost is not None and float(shipping_cost) < 0:
        raise ValueError("shipping_cost cannot be negative.")
    validate_positive_non_negative(
        investment_amount=investment_amount,
        units_purchased=units_purchased,
        units_sold=units_sold,
        wholesale_unit_cost=wholesale_unit_cost,
        selling_unit_price=selling_unit_price,
        packaging_per_unit=packaging_per_unit,
        shipping_per_unit=shipping_per_unit,
        marketing_cost=marketing_cost,
        marketing_pct=marketing_pct,
        platform_fee_pct=platform_fee_pct,
        tax_pct=tax_pct,
        operating_expenses=operating_expenses,
        other_expenses=other_expenses,
    )

    sym = "₹" if currency.upper() == "INR" else "$"
    unit_cost = float(wholesale_unit_cost)
    pkg = float(packaging_cost) / int(units_purchased) if (packaging_cost is not None and units_purchased) else (0.0 if packaging_cost is not None else float(packaging_per_unit))
    ship = float(shipping_cost) / int(units_purchased) if (shipping_cost is not None and units_purchased) else (0.0 if shipping_cost is not None else float(shipping_per_unit))
    opex = float(operating_expenses)
    other = float(other_expenses)
    if units_purchased is None:
        if packaging_cost is not None:
            other += float(packaging_cost)
        if shipping_cost is not None:
            other += float(shipping_cost)
    fee_pct = float(platform_fee_pct)
    t_pct = float(tax_pct)

    direct_unit_cost = unit_cost + pkg + ship
    if direct_unit_cost <= 0 and selling_unit_price is None:
        raise ValueError("Either wholesale_unit_cost or selling_unit_price must be positive.")

    # Resolve selling price or compute target selling price
    if selling_unit_price is None or float(selling_unit_price) <= 0:
        margin_frac = max(0.05, min(0.75, float(target_margin_pct) / 100.0))
        deduction_frac = (fee_pct + t_pct) / 100.0
        denom = max(0.10, 1.0 - deduction_frac - margin_frac)
        sell_price = _round2(direct_unit_cost / denom)
        price_note = f"Auto-computed for {target_margin_pct:.0f}% target margin"
    else:
        sell_price = float(selling_unit_price)
        price_note = "User / benchmark unit selling price"

    # Resolve quantity vs budget-driven batch sizing
    if units_purchased is not None:
        qty_purchased = int(units_purchased)
        qty_sold = int(units_sold) if units_sold is not None else qty_purchased
        est_goods_capital = qty_purchased * direct_unit_cost + opex + other
        fixed_mkt = (
            float(marketing_cost)
            if marketing_cost is not None
            else _round2(est_goods_capital * (float(marketing_pct) / 100.0))
        )
        total_budget_basis = _round2(est_goods_capital + fixed_mkt)
        working_buffer = 0.0
        investment_cap = float(investment_amount) if investment_amount and not units_purchased else total_budget_basis
    else:
        inv_budget = float(investment_amount or 100000.0)
        fixed_mkt = (
            float(marketing_cost)
            if marketing_cost is not None
            else _round2(inv_budget * (float(marketing_pct) / 100.0))
        )
        working_buffer = _round2(inv_budget * 0.10)
        inventory_pool = inv_budget - fixed_mkt - working_buffer - opex - other
        if inventory_pool < direct_unit_cost:
            raise ValueError(
                f"Budget {sym}{inv_budget:,.0f} is too small after fixed expenses ({sym}{fixed_mkt + opex + other:,.0f}) "
                f"to buy even 1 unit at landed cost {sym}{direct_unit_cost:,.2f}."
            )
        qty_purchased = int(inventory_pool // max(1.0, direct_unit_cost))
        qty_sold = int(units_sold) if units_sold is not None else qty_purchased
        investment_cap = inv_budget

    base = _compute_single_scenario(
        units_purchased=qty_purchased,
        units_sold=qty_sold,
        unit_cost=unit_cost,
        sell_price=sell_price,
        pkg_per_unit=pkg,
        ship_per_unit=ship,
        fixed_marketing=fixed_mkt,
        operating_expenses=opex,
        other_expenses=other,
        platform_fee_pct=fee_pct,
        tax_pct=t_pct,
        investment_base=investment_cap,
    )

    # Selling price recommendation tiers
    fixed_per_unit = base["fixed_costs"] / max(1, qty_purchased)
    deduct_ratio = (fee_pct + t_pct) / 100.0
    breakeven_price = _round2((direct_unit_cost + fixed_per_unit) / max(0.05, 1.0 - deduct_ratio))
    rec_25_price = _round2((direct_unit_cost + fixed_per_unit) / max(0.05, 1.0 - deduct_ratio - 0.25))
    rec_35_price = _round2((direct_unit_cost + fixed_per_unit) / max(0.05, 1.0 - deduct_ratio - 0.35))

    # 3 Business Scenarios: Conservative / Expected / Optimistic
    cons_sold = max(0, int(round(qty_purchased * 0.75)))
    exp_sold = max(0, int(round(qty_purchased * 0.90))) if units_sold is None else qty_sold
    opt_sold = qty_purchased

    cons_sc = _compute_single_scenario(
        units_purchased=qty_purchased,
        units_sold=cons_sold,
        unit_cost=unit_cost,
        sell_price=_round2(sell_price * 0.92),
        pkg_per_unit=pkg,
        ship_per_unit=ship,
        fixed_marketing=fixed_mkt,
        operating_expenses=opex,
        other_expenses=other,
        platform_fee_pct=fee_pct,
        tax_pct=t_pct,
        investment_base=investment_cap,
    )
    exp_sc = _compute_single_scenario(
        units_purchased=qty_purchased,
        units_sold=exp_sold,
        unit_cost=unit_cost,
        sell_price=sell_price,
        pkg_per_unit=pkg,
        ship_per_unit=ship,
        fixed_marketing=fixed_mkt,
        operating_expenses=opex,
        other_expenses=other,
        platform_fee_pct=fee_pct,
        tax_pct=t_pct,
        investment_base=investment_cap,
    )
    opt_sc = _compute_single_scenario(
        units_purchased=qty_purchased,
        units_sold=opt_sold,
        unit_cost=unit_cost,
        sell_price=_round2(sell_price * 1.08),
        pkg_per_unit=pkg,
        ship_per_unit=ship,
        fixed_marketing=fixed_mkt,
        operating_expenses=opex,
        other_expenses=other,
        platform_fee_pct=fee_pct,
        tax_pct=t_pct,
        investment_base=investment_cap,
    )

    be_label = f"{base['break_even_units']:,} units" if base["break_even_units"] is not None else "Unreachable (unit contribution <= 0)"

    breakdown_rows = [
        ["Purchase Cost (COGS)", f"{qty_purchased:,} units × {sym}{unit_cost:,.2f}", f"{sym}{base['purchase_cost']:,.2f}"],
        ["Packaging Cost", f"{qty_purchased:,} units × {sym}{pkg:,.2f}", f"{sym}{base['total_packaging']:,.2f}"],
        ["Shipping Cost", f"{qty_sold:,} sold × {sym}{ship:,.2f}", f"{sym}{base['total_shipping']:,.2f}"],
        ["Marketing Cost", f"{'Fixed input' if marketing_cost is not None else f'{marketing_pct:.1f}% allocation'}", f"{sym}{base['marketing_cost']:,.2f}"],
        ["Platform Fees", f"{fee_pct:.1f}% of revenue", f"{sym}{base['platform_fees']:,.2f}"],
        ["Applicable Taxes (GST)", f"{t_pct:.1f}% of revenue", f"{sym}{base['taxes']:,.2f}"],
        ["Operating & Other Expenses", "Fixed overhead & extra costs", f"{sym}{opex + other:,.2f}"],
        ["Total Cost / Expenses", "Sum of all costs", f"{sym}{base['total_expenses']:,.2f}"],
        ["Estimated Revenue", f"{qty_sold:,} sold × {sym}{sell_price:,.2f} ({price_note})", f"{sym}{base['revenue']:,.2f}"],
        ["Gross Profit", "Revenue − Purchase Cost", f"{sym}{base['gross_profit']:,.2f} ({base['gross_margin_pct']}%)"],
        ["Net Profit", "Revenue − Total Expenses", f"{sym}{base['net_profit']:,.2f} (Margin {base['net_margin_pct']}% | ROI {base['roi_pct']}%)"],
        ["Break-Even Volume", "Fixed Costs / Contribution Per Unit", be_label],
    ]

    scenario_rows = [
        ["Conservative (75% sold, -8% price)", f"{cons_sold:,} units @ {sym}{cons_sc['selling_unit_price']:,.2f}", f"{sym}{cons_sc['revenue']:,.2f}", f"{sym}{cons_sc['net_profit']:,.2f}", f"{cons_sc['net_margin_pct']}%", f"{cons_sc['roi_pct']}%"],
        ["Expected (90% sold, base price)", f"{exp_sold:,} units @ {sym}{exp_sc['selling_unit_price']:,.2f}", f"{sym}{exp_sc['revenue']:,.2f}", f"{sym}{exp_sc['net_profit']:,.2f}", f"{exp_sc['net_margin_pct']}%", f"{exp_sc['roi_pct']}%"],
        ["Optimistic (100% sold, +8% price)", f"{opt_sold:,} units @ {sym}{opt_sc['selling_unit_price']:,.2f}", f"{sym}{opt_sc['revenue']:,.2f}", f"{sym}{opt_sc['net_profit']:,.2f}", f"{opt_sc['net_margin_pct']}%", f"{opt_sc['roi_pct']}%"],
    ]

    kpis = [
        {"label": "Capital / Budget", "value": f"{sym}{investment_cap:,.0f}", "tone": "blue"},
        {"label": "Total Cost", "value": f"{sym}{base['total_expenses']:,.0f}", "tone": "slate"},
        {"label": "Est. Revenue", "value": f"{sym}{base['revenue']:,.0f}", "tone": "emerald"},
        {"label": "Gross Profit", "value": f"{sym}{base['gross_profit']:,.0f}", "tone": "emerald"},
        {"label": "Net Profit", "value": f"{sym}{base['net_profit']:,.0f}", "tone": "emerald" if base["net_profit"] >= 0 else "rose"},
        {"label": "Net Margin", "value": f"{base['net_margin_pct']:.1f}%", "tone": "violet"},
        {"label": "ROI", "value": f"{base['roi_pct']:.1f}%", "tone": "emerald" if base["roi_pct"] >= 0 else "rose"},
        {"label": "Break-Even", "value": be_label, "tone": "amber"},
    ]

    assumptions = [
        f"Base calculation assumes {qty_sold:,} / {qty_purchased:,} units sold at {sym}{sell_price:,.2f} per unit.",
        f"Unit variable cost includes {sym}{unit_cost:,.2f} purchase + {sym}{pkg:,.2f} packaging + {sym}{ship:,.2f} shipping + {fee_pct + t_pct:.1f}% revenue fees/taxes.",
        f"Fixed costs total {sym}{base['fixed_costs']:,.2f} (marketing {sym}{base['marketing_cost']:,.2f} + operating/other {sym}{opex + other:,.2f}).",
        "Conservative/Expected/Optimistic scenarios model sell-through (75%/90%/100%) and ASP sensitivity (-8%/0%/+8%).",
        f"Recommended selling price benchmarks for {qty_purchased:,} units: Break-even {sym}{breakeven_price:,.2f} | 25% Net Margin {sym}{rec_25_price:,.2f} | 35% Net Margin {sym}{rec_35_price:,.2f}.",
    ]

    return {
        "facts": {
            "product_name": product_name,
            "currency": currency.upper(),
            "total_budget": _round2(investment_cap),
            "capital_required": base["capital_required"],
            "units_purchased": qty_purchased,
            "units_sold": qty_sold,
            "wholesale_unit_cost": _round2(unit_cost),
            "selling_unit_price": _round2(sell_price),
            "packaging_per_unit": _round2(pkg),
            "shipping_per_unit": _round2(ship),
            "marketing_budget": base["marketing_cost"],
            "platform_fees": base["platform_fees"],
            "taxes": base["taxes"],
            "operating_expenses": _round2(opex),
            "other_expenses": _round2(other),
            "working_buffer": working_buffer,
            "total_deployed_capital": base["total_expenses"],
            "total_cost": base["total_expenses"],
            "projected_gross_revenue": base["revenue"],
            "revenue": base["revenue"],
            "projected_gross_profit": base["gross_profit"],
            "gross_profit": base["gross_profit"],
            "projected_net_profit": base["net_profit"],
            "net_profit": base["net_profit"],
            "gross_margin_pct": base["gross_margin_pct"],
            "net_margin_pct": base["net_margin_pct"],
            "roi_pct": base["roi_pct"],
            "contribution_per_unit": base["contribution_per_unit"],
            "break_even_units": base["break_even_units"],
            "recommended_prices": {
                "break_even_price": breakeven_price,
                "target_25pct_margin_price": rec_25_price,
                "target_35pct_margin_price": rec_35_price,
            },
            "scenarios": {
                "conservative": cons_sc,
                "expected": exp_sc,
                "optimistic": opt_sc,
            },
            "assumptions": assumptions,
        },
        "kpis": kpis,
        "tables": [
            {
                "title": f"Financial & Cost Breakdown — {product_name}",
                "columns": ["Line Item", "Formula / Basis", f"Amount ({currency.upper()})"],
                "rows": breakdown_rows,
            },
            {
                "title": f"Scenario Sensitivity Analysis — {product_name}",
                "columns": ["Scenario", "Volume & Price", "Revenue", "Net Profit", "Net Margin", "ROI"],
                "rows": scenario_rows,
            },
        ],
        "table": {
            "title": f"Financial & Cost Breakdown — {product_name}",
            "columns": ["Line Item", "Formula / Basis", f"Amount ({currency.upper()})"],
            "rows": breakdown_rows,
        },
        "chart": {
            "title": f"Financial Breakdown & Scenario Net Profit ({currency.upper()})",
            "chart_type": "bar",
            "labels": ["Total Cost", "Est. Revenue", "Gross Profit", "Net Profit (Base)", "Conservative Net", "Optimistic Net"],
            "datasets": [
                {
                    "label": f"Amount ({sym})",
                    "data": [
                        base["total_expenses"],
                        base["revenue"],
                        base["gross_profit"],
                        base["net_profit"],
                        cons_sc["net_profit"],
                        opt_sc["net_profit"],
                    ],
                    "backgroundColor": ["#64748b", "#3b82f6", "#10b981", "#06b6d4", "#f59e0b", "#8b5cf6"],
                }
            ],
        },
    }


def _extract_benchmark_midpoint(range_str: str, fallback: float) -> float:
    nums = [float(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*(?:\.\d+)?)", range_str or "")]
    if len(nums) >= 2:
        return round((nums[0] + nums[1]) / 2.0, 2)
    if len(nums) == 1:
        return round(nums[0], 2)
    return fallback


def compare_profitability_engine(
    db: Session,
    products: List[str],
    catalog: List[Dict[str, Any]],
    investment_amount: float = 100000.0,
    currency: str = "INR",
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Compare profitability, net profit, margin %, break-even, and ROI across 2+ products using validated formulas."""
    clean_items = [str(p).strip() for p in (products or []) if str(p).strip()][:4]
    if len(clean_items) < 2:
        clean_items = ["Vacuum-Insulated Stainless Steel Bottles (1L)", "Breathable Bamboo-Cotton Men's & Women's Casual T-Shirts"]

    db_q = db.query(Product).filter(Product.is_active == True)
    if workspace_id is not None:
        db_q = db_q.filter(Product.workspace_id == workspace_id)
    db_prods = db_q.all()
    sym = "₹" if currency.upper() == "INR" else "$"
    rows = []
    labels = []
    rois = []
    net_profits = []
    details = []

    for name in clean_items:
        nl = name.lower()
        db_match = next((p for p in db_prods if p.name.lower() in nl or nl in p.name.lower()), None)
        if db_match:
            u_cost = float(db_match.unit_cost)
            s_price = float(db_match.selling_price)
            pkg, ship = round(u_cost * 0.04, 2), round(u_cost * 0.08, 2)
            curr = "INR"
            p_sym = "₹"
            display_name = db_match.name
            source_basis = "DemandFlow Internal DB Pricing"
        else:
            cat_match = next(
                (c for c in catalog if any(tok in c["name"].lower() or tok in c["category"].lower() for tok in nl.split() if len(tok) >= 4)),
                None,
            )
            if cat_match:
                u_cost = _extract_benchmark_midpoint(cat_match["wholesale_range"], 200.0)
                s_price = _extract_benchmark_midpoint(cat_match["selling_range"], 450.0)
                pkg = round(max(6.0, u_cost * 0.08), 2)
                ship = round(max(12.0, u_cost * 0.14), 2)
                display_name = cat_match["name"]
                source_basis = "Indicative Market Benchmark"
            else:
                u_cost, s_price, pkg, ship = 220.0, 420.0, 18.0, 32.0
                display_name = name
                source_basis = "Default Unit Cost Template (verify supplier quote)"
            curr = currency
            p_sym = sym

        fin = compute_business_financials(
            product_name=display_name,
            investment_amount=investment_amount,
            wholesale_unit_cost=u_cost,
            selling_unit_price=s_price,
            packaging_per_unit=pkg,
            shipping_per_unit=ship,
            marketing_pct=15.0,
            currency=curr,
        )
        f = fin["facts"]
        be_txt = f"{f['break_even_units']:,}" if f["break_even_units"] is not None else "N/A"
        rows.append([
            display_name,
            source_basis,
            f"{f['units_purchased']:,}",
            f"{p_sym}{f['revenue']:,.0f}",
            f"{p_sym}{f['net_profit']:,.0f}",
            f"{f['net_margin_pct']:.1f}%",
            f"{f['roi_pct']:.1f}%",
            be_txt,
        ])
        labels.append(display_name[:26])
        rois.append(f["roi_pct"])
        net_profits.append(f["net_profit"])
        details.append(f)

    return {
        "facts": {
            "investment_amount": investment_amount,
            "currency": currency.upper(),
            "compared_products": details,
            "winner_by_roi": details[rois.index(max(rois))]["product_name"] if details else None,
        },
        "table": {
            "title": f"Profitability Comparison ({sym}{investment_amount:,.0f} Capital)",
            "columns": ["Product", "Cost Basis", "Batch Units", "Est. Revenue", "Net Profit", "Net Margin", "ROI %", "Break-Even Units"],
            "rows": rows,
        },
        "chart": {
            "title": "Product Profitability Comparison (ROI %)",
            "chart_type": "bar",
            "labels": labels,
            "datasets": [
                {"label": "ROI %", "data": rois, "backgroundColor": "#10b981"},
            ],
        },
    }
