from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import math
import random
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.business import Inventory, Product, Sale, SaleItem, Supplier, User
from app.services.forecasting_service import generate_product_forecast
from app.services.restock_service import compute_restock_recommendations


def seed_database_if_empty(db: Session) -> None:
    """Populate realistic wholesale business data if the database has no products yet."""
    if db.query(User).count() == 0:
        users = [
            User(
                username="admin",
                email="admin@demandflow.ai",
                full_name="Arjun Mehta (VP Operations)",
                password_hash=hash_password("Admin@123"),
                role="admin",
                is_active=True,
            ),
            User(
                username="analyst",
                email="analyst@demandflow.ai",
                full_name="Priya Sharma (Demand Analyst)",
                password_hash=hash_password("Analyst@123"),
                role="analyst",
                is_active=True,
            ),
        ]
        db.add_all(users)
        db.commit()

    if db.query(Product).count() > 0:
        return

    suppliers = [
        Supplier(
            name="AgroHarvest Grain Mills",
            contact_name="Rajesh Patel",
            email="orders@agroharvest.com",
            phone="+1-555-0141",
            lead_time_days=4,
            reliability_score=96.5,
            location="Houston, TX",
        ),
        Supplier(
            name="GoldenCane Sugar & Oils",
            contact_name="Elena Rostova",
            email="supply@goldencane.com",
            phone="+1-555-0188",
            lead_time_days=6,
            reliability_score=93.2,
            location="New Orleans, LA",
        ),
        Supplier(
            name="Deccan Pulses & Spices Co.",
            contact_name="Vikram Nair",
            email="wholesale@deccanpulses.com",
            phone="+1-555-0193",
            lead_time_days=7,
            reliability_score=91.8,
            location="Chicago, IL",
        ),
        Supplier(
            name="Pacific Bulk Beverages",
            contact_name="Marcus Chen",
            email="b2b@pacificbulk.com",
            phone="+1-555-0122",
            lead_time_days=5,
            reliability_score=97.1,
            location="Oakland, CA",
        ),
    ]
    db.add_all(suppliers)
    db.commit()

    product_specs = [
        # (sku, name, category, unit, cost, price, supplier_idx, stock, threshold, max_stock, base_daily, trend_slope)
        ("DF-RIC-001", "Rice 25 KG", "Grains & Cereals", "bag", 22.00, 31.50, 0, 28, 80, 600, 14.5, 0.09),
        ("DF-SUG-002", "Sugar 50 KG", "Sweeteners", "sack", 34.00, 46.00, 1, 35, 70, 500, 10.2, 0.05),
        ("DF-OIL-003", "Cooking Oil 15L", "Edible Oils", "tin", 26.50, 38.00, 1, 0, 50, 400, 8.8, 0.06),
        ("DF-WHT-004", "Wheat Flour 50 KG", "Grains & Cereals", "sack", 24.00, 34.50, 0, 180, 75, 550, 11.4, 0.02),
        ("DF-DAL-005", "Toor Dal 30 KG", "Pulses & Lentils", "bag", 38.00, 52.00, 2, 42, 60, 380, 6.4, 0.03),
        ("DF-BAS-006", "Basmati Rice 10 KG", "Grains & Cereals", "bag", 14.50, 22.00, 0, 310, 80, 450, 9.2, 0.07),
        ("DF-LEN-007", "Red Lentils 25 KG", "Pulses & Lentils", "bag", 29.00, 41.00, 2, 420, 50, 300, 3.1, -0.02),
        ("DF-PLM-008", "Palm Oil 20L", "Edible Oils", "drum", 31.00, 43.50, 1, 22, 45, 350, 5.9, 0.01),
        ("DF-CHK-009", "Chickpeas 25 KG", "Pulses & Lentils", "bag", 27.00, 38.50, 2, 165, 50, 360, 4.7, -0.015),
        ("DF-SLT-010", "Refined Salt 50 KG", "Condiments", "sack", 9.50, 15.00, 2, 540, 60, 400, 4.2, 0.0),
        ("DF-TEA-011", "Assam Bulk Tea 10 KG", "Beverages", "crate", 48.00, 68.00, 3, 19, 30, 220, 3.8, 0.04),
        ("DF-COF-012", "Roasted Coffee Beans 10 KG", "Beverages", "crate", 74.00, 105.00, 3, 95, 30, 200, 2.9, 0.03),
    ]

    products = []
    now = datetime.now(timezone.utc)
    for idx, spec in enumerate(product_specs):
        sku, name, cat, unit, cost, price, sup_idx, stock, thresh, max_s, _, _ = spec
        p = Product(
            sku=sku,
            name=name,
            category=cat,
            unit=unit,
            unit_cost=cost,
            selling_price=price,
            supplier_id=suppliers[sup_idx].id,
            is_active=True,
        )
        db.add(p)
        db.flush()
        db.add(
            Inventory(
                product_id=p.id,
                current_stock=stock,
                reorder_threshold=thresh,
                max_stock=max_s,
                warehouse_location=f"Zone-{(idx % 3) + 1}",
                last_restocked_at=now - timedelta(days=12 + idx),
            )
        )
        products.append((p, spec[10], spec[11]))

    db.commit()

    # Generate 95 days of realistic daily wholesale sales up to today
    rng = random.Random(42)
    admin_user = db.query(User).filter(User.username == "admin").first()
    customers = [
        ("Metro Cash & Carry", "Hypermarket Chain"),
        ("Sunrise Supermarkets", "Regional Retail"),
        ("Harbor Hospitality Supply", "HORECA Distributor"),
        ("GreenValley Grocers", "Retail Cooperative"),
        ("Apex Foodservice Group", "Institutional Buyer"),
        ("CityMart Wholesale", "Cash & Carry"),
    ]

    today = date.today()
    start_day = today - timedelta(days=94)
    invoice_seq = 1001

    for day_offset in range(95):
        cur_date = start_day + timedelta(days=day_offset)
        dow = cur_date.weekday()
        # Wholesale buyers order slightly less on Sundays and peak mid-week / Friday
        dow_factor = [1.05, 1.12, 1.15, 1.08, 1.22, 0.88, 0.65][dow]
        # Seasonal wave
        seasonal = 1.0 + 0.12 * math.sin((2 * math.pi * day_offset) / 30.0)

        # Create 2 to 3 wholesale invoices per day
        num_invoices = 2 if dow == 6 else 3
        day_items_pool = []
        for p, base_daily, slope in products:
            expected_qty = max(1.0, (base_daily + slope * day_offset) * dow_factor * seasonal)
            noisy_qty = max(1, int(round(expected_qty * rng.uniform(0.82, 1.18))))
            day_items_pool.append((p, noisy_qty))

        rng.shuffle(day_items_pool)
        chunk_size = len(day_items_pool) // num_invoices

        for inv_i in range(num_invoices):
            slice_items = (
                day_items_pool[inv_i * chunk_size :]
                if inv_i == num_invoices - 1
                else day_items_pool[inv_i * chunk_size : (inv_i + 1) * chunk_size]
            )
            cust_name, cust_seg = customers[(day_offset + inv_i) % len(customers)]
            total_amount = 0.0
            total_cost = 0.0

            sale = Sale(
                invoice_number=f"INV-{cur_date.strftime('%Y%m%d')}-{invoice_seq}",
                customer_name=cust_name,
                customer_segment=cust_seg,
                sale_date=cur_date,
                total_amount=0.0,
                total_cost=0.0,
                payment_status="paid" if day_offset < 90 or inv_i == 0 else "pending",
                created_by=admin_user.id if admin_user else None,
            )
            invoice_seq += 1
            db.add(sale)
            db.flush()

            for p, qty in slice_items:
                line_total = round(qty * p.selling_price, 2)
                line_cost = round(qty * p.unit_cost, 2)
                total_amount += line_total
                total_cost += line_cost
                db.add(
                    SaleItem(
                        sale_id=sale.id,
                        product_id=p.id,
                        quantity=qty,
                        unit_price=p.selling_price,
                        unit_cost=p.unit_cost,
                        line_total=line_total,
                    )
                )

            sale.total_amount = round(total_amount, 2)
            sale.total_cost = round(total_cost, 2)

    db.commit()

    # Pre-populate forecasts for flagship products and restock recommendations
    for p, _, _ in products[:4]:
        generate_product_forecast(db, p.id, horizon_days=30, persist=True)
    compute_restock_recommendations(db, persist=True)
