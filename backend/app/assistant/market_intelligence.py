from __future__ import annotations

from datetime import date
import math
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus
from sqlalchemy.orm import Session

from app.assistant.external_research import (
    fetch_google_search_suggestions,
    fetch_google_trends_rss,
    fetch_live_amazon_in_competitors,
    fetch_live_exportersindia_suppliers,
    fetch_reference_summary,
    research_google_trends_comprehensive,
    run_external_market_research,
    search_google_news_rss,
)
from app.assistant.financial_engine import (
    compare_profitability_engine,
    compute_business_financials,
)
from app.assistant.marketing_engine import build_marketing_strategy_report
from app.models.business import Product, Supplier
from app.services.forecasting_service import generate_product_forecast


def compute_opportunity_score(
    demand_score: float,
    trend_score: float,
    margin_score: float,
    competition_score: float,
    sourcing_score: float,
) -> Dict[str, Any]:
    """
    Explainable weighted Opportunity Score (0-100):
      - Demand Evidence: 25%
      - Trend Momentum: 20%
      - Margin Potential: 25%
      - Competitive Headroom (lower competition = higher score): 15%
      - Sourcing & Logistics Feasibility: 15%
    """
    weighted = (
        0.25 * demand_score
        + 0.20 * trend_score
        + 0.25 * margin_score
        + 0.15 * competition_score
        + 0.15 * sourcing_score
    )
    score = round(max(0.0, min(100.0, weighted)), 1)
    confidence = "High" if score >= 78 else "Medium" if score >= 62 else "Low"
    return {
        "opportunity_score": score,
        "confidence": confidence,
        "breakdown": {
            "demand_evidence_25pct": round(demand_score, 1),
            "trend_momentum_20pct": round(trend_score, 1),
            "margin_potential_25pct": round(margin_score, 1),
            "competitive_headroom_15pct": round(competition_score, 1),
            "sourcing_feasibility_15pct": round(sourcing_score, 1),
        },
        "formula": "0.25*Demand + 0.20*Trend + 0.25*Margin + 0.15*CompetitionHeadroom + 0.15*SourcingFeasibility",
    }


def _detect_current_and_upcoming_seasons(ref_date: Optional[date] = None) -> Dict[str, Any]:
    d = ref_date or date.today()
    m = d.month
    if m in (3, 4, 5, 6):
        current = "Summer"
        upcoming = "Monsoon (Jul-Sep)"
    elif m in (7, 8, 9):
        current = "Monsoon"
        upcoming = "Festive & Wedding Season (Oct-Dec)"
    elif m in (10, 11, 12):
        current = "Winter / Festive & Wedding Season"
        upcoming = "Late Winter & Upcoming Summer (Mar-Jun)"
    else:
        current = "Winter / Q1 Post-Harvest"
        upcoming = "Summer Peak (Mar-Jun)"
    return {
        "reference_date": d.isoformat(),
        "current_season": current,
        "upcoming_season": upcoming,
    }


def _candidate_catalog() -> List[Dict[str, Any]]:
    """Structured wholesale & retail product evaluation benchmarks (explicitly labeled as indicative market estimates)."""
    return [
        {
            "name": "Vacuum-Insulated Stainless Steel Bottles (1L)",
            "category": "Hydration & Lifestyle",
            "seasons": ["summer", "school", "all", "bangalore", "india", "growing"],
            "wholesale_range": "₹180 - ₹280 / unit",
            "selling_range": "₹499 - ₹799 / unit",
            "margin_pct": 48.0,
            "min_budget_inr": 65000,
            "competition": "Medium-High",
            "sourcing_difficulty": "Low (Moradabad, Mumbai, Delhi B2B hubs)",
            "risk": "Design differentiation & leak-test QC required",
            "estimated_demand": "High seasonal spike (+35-50% in Mar-Jun & school reopening)",
            "target_customers": "Urban commuters, school/college students, gym-goers, corporate gifting",
            "advantages": ["Non-perishable long shelf life", "Strong gifting & custom laser-branding upsell", "High repeat seasonal volume"],
            "disadvantages": ["High marketplace ad competition", "Scratch/dent risk if outer carton packaging is thin"],
            "scores": (88, 84, 82, 62, 86),
        },
        {
            "name": "Cold-Pressed Organic Millets & Staples Combo",
            "category": "Organic Food & FMCG",
            "seasons": ["all", "winter", "monsoon", "bangalore", "india", "organic", "growing", "next year"],
            "wholesale_range": "₹140 - ₹210 / kg",
            "selling_range": "₹290 - ₹440 / kg",
            "margin_pct": 38.0,
            "min_budget_inr": 85000,
            "competition": "Medium",
            "sourcing_difficulty": "Medium (FSSAI compliance & farm aggregation)",
            "risk": "Shelf-life moisture control & FSSAI labeling",
            "estimated_demand": "Steady urban wellness growth (especially Bangalore, Mumbai, NCR)",
            "target_customers": "Health-conscious families, diabetic/fitness consumers, specialty grocery stores",
            "advantages": ["Recurring monthly consumption", "Strong premium D2C subscription potential", "Supportive agri/millet demand trend"],
            "disadvantages": ["Requires FSSAI registration & batch expiry tracking", "Pest/moisture barrier pouch required"],
            "scores": (85, 86, 76, 72, 74),
        },
        {
            "name": "Portable Rechargeable Neck & Desk Mini Fans",
            "category": "Summer Appliances",
            "seasons": ["summer", "india", "bangalore", "growing"],
            "wholesale_range": "₹240 - ₹390 / unit",
            "selling_range": "₹649 - ₹1,099 / unit",
            "margin_pct": 45.0,
            "min_budget_inr": 90000,
            "competition": "Medium",
            "sourcing_difficulty": "Medium (Electronics warranty & battery QC)",
            "risk": "Seasonal inventory overhang after June if over-ordered",
            "estimated_demand": "Strong heatwave & commuter surge (Apr-Jun)",
            "target_customers": "Two-wheeler/metro commuters, WFH professionals, students in hostels",
            "advantages": ["High perceived utility during heatwaves", "Viral video-friendly product demo", "Healthy per-unit contribution margin"],
            "disadvantages": ["Sharp seasonal drop post-monsoon", "Lithium battery return/warranty claims require buffer"],
            "scores": (82, 88, 80, 68, 70),
        },
        {
            "name": "Reusable Bamboo & Eco-Friendly Food Packaging",
            "category": "Sustainable B2B Supply",
            "seasons": ["all", "bangalore", "india", "organic", "monsoon", "wholesale", "growing", "next year"],
            "wholesale_range": "₹3.5 - ₹7.5 / piece",
            "selling_range": "₹7 - ₹14 / piece",
            "margin_pct": 36.0,
            "min_budget_inr": 75000,
            "competition": "Low-Medium",
            "sourcing_difficulty": "Low-Medium (Assam, Coimbatore, Gujarat clusters)",
            "risk": "Bulk storage volume & B2B credit cycles",
            "estimated_demand": "High repeat HORECA & cloud-kitchen demand in metro hubs",
            "target_customers": "Cloud kitchens, cafes, QSR chains, corporate cafeterias, organic food brands",
            "advantages": ["Recurring weekly B2B reorders", "Single-use plastic ban regulatory tailwind", "Lower digital ad spend via direct B2B"],
            "disadvantages": ["Bulky warehouse cubic footprint", "30-45 day B2B credit terms with cafes"],
            "scores": (84, 85, 74, 80, 82),
        },
        {
            "name": "UPF Sun-Protection Sleeves & Breathable Cotton Hats",
            "category": "Summer Apparel Accessories",
            "seasons": ["summer", "india", "wholesale", "clothing", "apparel"],
            "wholesale_range": "₹55 - ₹110 / unit",
            "selling_range": "₹199 - ₹349 / unit",
            "margin_pct": 52.0,
            "min_budget_inr": 45000,
            "competition": "Medium",
            "sourcing_difficulty": "Low (Tiruppur & Ludhiana textile clusters)",
            "risk": "Low unit ticket requires bundle packs for ad profitability",
            "estimated_demand": "High impulse two-wheeler & outdoor commuter demand",
            "target_customers": "Delivery riders, two-wheeler commuters, college students, outdoor travelers",
            "advantages": ["Low ₹45k entry capital", "Zero breakage risk & lightweight shipping", "High multi-pack bundle margin"],
            "disadvantages": ["Lower AOV unless sold in 2-3 unit combos", "Easy for copycat sellers to match designs"],
            "scores": (79, 80, 86, 70, 90),
        },
        {
            "name": "Smart Solar Motion Sensor Garden & Balcony Lights",
            "category": "Home & Energy Efficiency",
            "seasons": ["monsoon", "festival", "winter", "bangalore", "india", "next year"],
            "wholesale_range": "₹210 - ₹340 / unit",
            "selling_range": "₹549 - ₹899 / unit",
            "margin_pct": 44.0,
            "min_budget_inr": 110000,
            "competition": "Medium",
            "sourcing_difficulty": "Medium (Delhi/Mumbai electronics wholesale)",
            "risk": "Waterproof IP65 quality control during monsoon",
            "estimated_demand": "Strong apartment & festive exterior upgrade demand",
            "target_customers": "Homeowners, apartment societies, farmhouses, hardware & electrical retailers",
            "advantages": ["Zero electricity-bill value proposition", "Peaks during festive + monsoon upgrades", "Strong bundle of 2/4 pricing"],
            "disadvantages": ["Panel & sensor DOA rate requires pre-dispatch test", "Higher initial batch MOQ"],
            "scores": (80, 82, 79, 71, 75),
        },
        {
            "name": "Specialty Cold-Brew Coffee & Artisanal Tea Sachets",
            "category": "Beverages & Cafe Supply",
            "seasons": ["summer", "winter", "bangalore", "india", "growing", "next year"],
            "wholesale_range": "₹95 - ₹165 / pack",
            "selling_range": "₹249 - ₹399 / pack",
            "margin_pct": 46.0,
            "min_budget_inr": 70000,
            "competition": "Medium",
            "sourcing_difficulty": "Low-Medium (Coorg/Chikmagalur/Assam estates)",
            "risk": "Branding & repeat subscription retention needed",
            "estimated_demand": "Very strong urban & tech-park adoption (especially Bangalore)",
            "target_customers": "Tech professionals, boutique cafes, co-working spaces, D2C coffee drinkers",
            "advantages": ["Compact high-value lightweight packs", "Strong subscription reorder velocity", "Rich storytelling around Indian estates"],
            "disadvantages": ["Brand trust matters for food/beverage", "Higher sample & creator seeding cost"],
            "scores": (83, 84, 81, 69, 84),
        },
        {
            "name": "Modular Silicone Foldable Travel Bottles & Organizers",
            "category": "Travel & Compact Living",
            "seasons": ["all", "summer", "india", "low", "wholesale", "growing", "next year"],
            "wholesale_range": "₹115 - ₹175 / set",
            "selling_range": "₹349 - ₹549 / set",
            "margin_pct": 49.0,
            "min_budget_inr": 32000,
            "competition": "Low",
            "sourcing_difficulty": "Low-Medium (Mumbai/Delhi silicone molding distributors)",
            "risk": "Food-grade BPA-free certification builds buyer trust",
            "estimated_demand": "Growing domestic leisure/business travel & gym bag segment",
            "target_customers": "Frequent flyers, gym commuters, hostel students, travel accessory e-tailers",
            "advantages": ["Entry capital under ₹35k", "Low competition niche vs rigid bottles", "Unbreakable & compact courier volumetric weight"],
            "disadvantages": ["Needs clear lifestyle demo photos to explain foldability", "Cheap non-food-grade imitations"],
            "scores": (81, 83, 85, 86, 84),
        },
        {
            "name": "Microfiber Dual-Pile Car & Electronics Cleaning Kits",
            "category": "Auto Care & Tech Accessories",
            "seasons": ["all", "monsoon", "india", "low", "wholesale", "growing"],
            "wholesale_range": "₹70 - ₹125 / kit",
            "selling_range": "₹249 - ₹399 / kit",
            "margin_pct": 50.0,
            "min_budget_inr": 38000,
            "competition": "Low-Medium",
            "sourcing_difficulty": "Low (Panipat/Surat/Tiruppur technical textile mills)",
            "risk": "GSM density must stay above 600 GSM for repeat 5-star reviews",
            "estimated_demand": "Rising EV/car ownership and laptop/screen care accessories demand",
            "target_customers": "Car & bike owners, detailing studios, IT hardware shops, online wholesale resellers",
            "advantages": ["Entry capital under ₹40k", "Durable non-seasonal year-round seller", "Zero expiry and cheap freight"],
            "disadvantages": ["Competitive if sold as single unbranded cloth instead of curated kit"],
            "scores": (82, 81, 84, 78, 89),
        },
        {
            "name": "Biodegradable Kraft & Cornstarch Courier Mailer Pouches",
            "category": "Online Wholesale & D2C Packaging",
            "seasons": ["all", "india", "bangalore", "low", "wholesale", "growing", "next year"],
            "wholesale_range": "₹3.2 - ₹6.8 / pouch",
            "selling_range": "₹6.5 - ₹12.5 / pouch",
            "margin_pct": 39.0,
            "min_budget_inr": 42000,
            "competition": "Low",
            "sourcing_difficulty": "Low-Medium (Ahmedabad, Bhiwandi, Bengaluru converters)",
            "risk": "Regional plastic-film compliance & glue shelf-stability in humid months",
            "estimated_demand": "Rapid D2C/Meesho/Instagram seller growth needing branded eco-mailers",
            "target_customers": "Apparel D2C brands, boutique e-commerce sellers, 3PL fulfillment warehouses",
            "advantages": ["Under ₹45k starting B2B batch", "Predictable monthly bulk reorders", "Low marketplace saturation for custom-sized bundles"],
            "disadvantages": ["Price-sensitive bulk buyers compare per-piece rates closely", "Heavier carton shipping cost"],
            "scores": (85, 86, 77, 84, 83),
        },
        {
            "name": "Breathable Bamboo-Cotton Men's & Women's Casual T-Shirts",
            "category": "Apparel & Sustainable Clothing",
            "seasons": ["all", "summer", "india", "clothing", "apparel", "wholesale", "growing", "next year"],
            "wholesale_range": "₹165 - ₹260 / piece",
            "selling_range": "₹499 - ₹899 / piece",
            "margin_pct": 50.0,
            "min_budget_inr": 48000,
            "competition": "Medium",
            "sourcing_difficulty": "Low (Tiruppur, Ludhiana & Surat knitwear hubs)",
            "risk": "Size-ratio inventory buildup (S/M/L/XL) if poorly balanced",
            "estimated_demand": "High year-round demand for moisture-wicking eco fabrics",
            "target_customers": "D2C apparel brands, college youth, office-casual shoppers, uniform buyers",
            "advantages": ["High repeat purchase and multi-pack upsells", "Direct Tiruppur factory clusters", "Low courier breakage risk"],
            "disadvantages": ["Size exchanges raise return logistics cost", "Colorfastness QC required per dye lot"],
            "scores": (86, 85, 84, 68, 88),
        },
        {
            "name": "Heavyweight 240 GSM Oversized Cotton Streetwear Tees",
            "category": "Youth Apparel & Print-on-Demand",
            "seasons": ["all", "winter", "india", "clothing", "apparel", "wholesale", "growing"],
            "wholesale_range": "₹190 - ₹290 / piece",
            "selling_range": "₹699 - ₹1,199 / piece",
            "margin_pct": 54.0,
            "min_budget_inr": 55000,
            "competition": "Medium-High",
            "sourcing_difficulty": "Low (Tiruppur terry/single-jersey mills)",
            "risk": "Graphic/print differentiation required to avoid price competition",
            "estimated_demand": "Strong Gen-Z & creator merch growth across metro cities",
            "target_customers": "Gen-Z online shoppers, college events, boutique streetwear labels",
            "advantages": ["Strong gross margin on heavyweight fabric feel", "Easy white-label custom neck tags", "Pre-shrunk cotton retains value"],
            "disadvantages": ["Trend-sensitive designs move slowly if stale", "High Instagram/Meta ad CAC without niche positioning"],
            "scores": (84, 87, 85, 64, 86),
        },
        {
            "name": "Copper & Brass Hammered Festive Gifting Drinkware Sets",
            "category": "Festive & Wedding Gifting",
            "seasons": ["diwali", "festival", "wedding", "pongal", "ugadi", "onam", "ganesh chaturthi", "karnataka", "bengaluru", "india", "christmas", "new year"],
            "wholesale_range": "₹320 - ₹580 / gift set",
            "selling_range": "₹899 - ₹1,599 / gift set",
            "margin_pct": 52.0,
            "min_budget_inr": 52000,
            "competition": "Medium",
            "sourcing_difficulty": "Low-Medium (Moradabad brass/copper clusters & Jaipur gifting hubs)",
            "risk": "Lacquer tarnish proofing & rigid festive gift box packaging",
            "estimated_demand": "Strong corporate & household gifting spike ahead of Diwali, Weddings, Ugadi & Onam",
            "target_buyers": "Corporate HR gifting teams, wedding planners, festive retail households",
            "target_customers": "Corporate gifting buyers, festive shoppers, wedding families",
            "advantages": ["High festive perceived gift value", "Zero perishability after festival", "Easy corporate logo sleeve customization"],
            "disadvantages": ["Peaks sharply around festival dates; slow mid-monsoon velocity"],
            "scores": (88, 86, 85, 70, 82),
        },
        {
            "name": "Artisan Dry Fruit, Millet & Spice Festive Hamper Boxes",
            "category": "Festive Gourmet & Corporate Gifting",
            "seasons": ["diwali", "eid", "christmas", "new year", "pongal", "ugadi", "onam", "wedding", "festival", "karnataka", "bengaluru", "india"],
            "wholesale_range": "₹290 - ₹520 / hamper",
            "selling_range": "₹749 - ₹1,299 / hamper",
            "margin_pct": 44.0,
            "min_budget_inr": 58000,
            "competition": "Medium-High",
            "sourcing_difficulty": "Medium (FSSAI grading & custom rigid box vendors)",
            "risk": "6-month food shelf-life limits post-season carry; order in staggered batches",
            "estimated_demand": "High B2B + family gifting demand across Diwali, Eid, Christmas, Pongal & Weddings",
            "target_customers": "Companies ordering Diwali/New Year hampers, families during Eid/Onam/Ugadi",
            "advantages": ["Universal cultural acceptance across all festivals", "High repeat B2B orders"],
            "disadvantages": ["Raw dry-fruit price volatility near peak dates", "Expiry management required"],
            "scores": (89, 85, 79, 64, 78),
        },
        {
            "name": "Heavy-Duty Waterproof Two-Wheeler Rainwear & Backpack Covers",
            "category": "Monsoon & Commuter Protection",
            "seasons": ["monsoon", "rainy", "karnataka", "bengaluru", "mumbai", "kerala", "india", "all"],
            "wholesale_range": "₹220 - ₹390 / set",
            "selling_range": "₹649 - ₹1,199 / set",
            "margin_pct": 49.0,
            "min_budget_inr": 44000,
            "competition": "Medium",
            "sourcing_difficulty": "Low-Medium (Bhiwandi, Ludhiana & Bengaluru raincoat distributors)",
            "risk": "Seam-tape waterproofing QC & seasonal demand drop after October",
            "estimated_demand": "Sharp Jun-Sep commuter surge in Bengaluru, Mumbai, Coastal Karnataka & Kerala",
            "target_customers": "Daily two-wheeler commuters, delivery fleet riders, college students, cyclists",
            "advantages": ["Urgent need-driven conversion during rains", "Under ₹50k starter budget", "Strong delivery-partner B2B channel"],
            "disadvantages": ["Demand cools after monsoon ends; needs waterproof seam QC"],
            "scores": (87, 86, 83, 72, 84),
        },
        {
            "name": "Herbal Gulal, Clay Eco-Idols & Natural Festive Decor Kits",
            "category": "Seasonal Cultural & Eco Crafts",
            "seasons": ["holi", "ganesh chaturthi", "diwali", "ugadi", "pongal", "onam", "festival", "karnataka", "bengaluru", "india"],
            "wholesale_range": "₹75 - ₹160 / kit",
            "selling_range": "₹249 - ₹499 / kit",
            "margin_pct": 53.0,
            "min_budget_inr": 36000,
            "competition": "Low-Medium",
            "sourcing_difficulty": "Low-Medium (Mathura/Hathras herbal colors; Pen/Channapatna/local artisan clay clusters)",
            "risk": "Strict pre-festival cutoff window — unsold seasonal stock waits until next year",
            "estimated_demand": "High eco-conscious family & apartment society adoption for Holi, Ganesh Chaturthi & Diwali",
            "target_customers": "Apartment RWAs, schools, eco-conscious urban families, gift retailers",
            "advantages": ["Strong regulatory shift toward eco-friendly Ganesh idols & skin-safe Holi colors", "Under ₹40k entry budget"],
            "disadvantages": ["Tight pre-event selling window requires early booking"],
            "scores": (83, 85, 84, 78, 80),
        },
    ]


def discover_product_opportunities(
    topic: str = "trending products India",
    region: str = "India",
    season: Optional[str] = None,
    budget_inr: Optional[float] = None,
    limit: int = 4,
) -> Dict[str, Any]:
    """Combine live external research with explainable weighted Opportunity Scoring."""
    season_info = _detect_current_and_upcoming_seasons()
    target_season = (season or "").strip().lower()
    region_clean = (region or "India").strip()
    topic_clean = (topic or "trending products").strip()

    geo_code = "IN" if "india" in region_clean.lower() or "bangalore" in region_clean.lower() else "US"
    search_query = f"{topic_clean} {season or ''} {region_clean} market demand".strip()
    research = run_external_market_research(query=search_query, region=geo_code, include_trends=True)

    candidates = _candidate_catalog()
    scored_list: List[Dict[str, Any]] = []
    q_lower = f"{topic_clean} {target_season} {region_clean}".lower()
    low_comp_requested = "low competition" in q_lower or "low-competition" in q_lower or "less competition" in q_lower
    wholesale_requested = "online wholesale" in q_lower or "wholesale" in q_lower or "b2b" in q_lower
    next_year_requested = "next year" in q_lower or "2027" in q_lower or "upcoming" in q_lower
    trend_preview = ", ".join(t["topic"] for t in research.get("trending_topics", [])[:3]) or "Live search & market RSS monitored"

    for c in candidates:
        if budget_inr is not None and budget_inr > 0 and c["min_budget_inr"] > budget_inr:
            continue
        if low_comp_requested and c["competition"] not in ("Low", "Low-Medium"):
            continue
        relevance = 0
        for tag in c["seasons"]:
            if tag in q_lower:
                relevance += 10
        if low_comp_requested and c["competition"] == "Low":
            relevance += 18
        if wholesale_requested and ("wholesale" in c["seasons"] or "B2B" in c["category"]):
            relevance += 14
        if next_year_requested and "next year" in c["seasons"]:
            relevance += 12
        for tok in c["name"].lower().split() + c["category"].lower().split():
            if len(tok) >= 4 and tok in q_lower:
                relevance += 15

        score_obj = compute_opportunity_score(*c["scores"])
        evidence_note = (
            f"Live market feed status: {research['live_status']} ({len(research['citations'])} external source(s) retrieved at {research['retrieved_at']}). "
            f"Pricing & margin ranges are indicative wholesale/D2C market benchmarks."
        )
        scored_list.append({
            "relevance": relevance,
            "card": {
                "name": c["name"],
                "category": c["category"],
                "opportunity_score": score_obj["opportunity_score"],
                "confidence": score_obj["confidence"],
                "estimated_demand": c["estimated_demand"],
                "competition": c["competition"],
                "wholesale_price_range": c["wholesale_range"],
                "selling_price_range": c["selling_range"],
                "margin_potential": f"~{c['margin_pct']:.0f}% gross margin (estimate)",
                "investment_required": f"₹{c['min_budget_inr']:,}+ initial batch",
                "sourcing_difficulty": c["sourcing_difficulty"],
                "risk_level": c["risk"],
                "market_evidence": evidence_note,
                "score_breakdown": score_obj["breakdown"],
                "target_customers": c.get("target_customers"),
                "advantages": c.get("advantages", []),
                "disadvantages": c.get("disadvantages", []),
                "trend_signal": trend_preview,
            },
        })

    if not scored_list:
        scored_list = [
            {
                "relevance": 0,
                "card": {
                    "name": c["name"],
                    "category": c["category"],
                    "opportunity_score": compute_opportunity_score(*c["scores"])["opportunity_score"],
                    "confidence": compute_opportunity_score(*c["scores"])["confidence"],
                    "estimated_demand": c["estimated_demand"],
                    "competition": c["competition"],
                    "wholesale_price_range": c["wholesale_range"],
                    "selling_price_range": c["selling_range"],
                    "margin_potential": f"~{c['margin_pct']:.0f}% gross margin",
                    "investment_required": f"₹{c['min_budget_inr']:,}+",
                    "sourcing_difficulty": c["sourcing_difficulty"],
                    "risk_level": c["risk"],
                    "market_evidence": f"Indicative benchmark (live feed: {research['live_status']}).",
                    "score_breakdown": compute_opportunity_score(*c["scores"])["breakdown"],
                },
            }
            for c in candidates[:limit]
        ]

    scored_list.sort(key=lambda x: (x["relevance"], x["card"]["opportunity_score"]), reverse=True)
    top_cards = [x["card"] for x in scored_list[: max(1, min(limit, 6))]]

    return {
        "facts": {
            "region": region_clean,
            "season_context": season_info,
            "budget_filter_inr": budget_inr,
            "live_research_status": research["live_status"],
            "retrieved_at": research["retrieved_at"],
            "trending_search_topics": research["trending_topics"][:6],
            "scoring_formula": "0.25*Demand + 0.20*Trend + 0.25*Margin + 0.15*CompetitionHeadroom + 0.15*SourcingFeasibility",
            "evaluated_products": top_cards,
        },
        "product_cards": top_cards,
        "citations": research["citations"],
        "table": {
            "title": f"Product Opportunity Comparison ({region_clean})",
            "columns": ["Product", "Category", "Opportunity Score", "Wholesale Range", "Selling Range", "Est. Margin", "Min Budget"],
            "rows": [
                [
                    p["name"],
                    p["category"],
                    f"{p['opportunity_score']}/100 ({p['confidence']})",
                    p["wholesale_price_range"],
                    p["selling_price_range"],
                    p["margin_potential"],
                    p["investment_required"],
                ]
                for p in top_cards
            ],
        },
        "chart": {
            "title": "Opportunity Score Comparison (0-100)",
            "chart_type": "bar",
            "labels": [p["name"] for p in top_cards],
            "datasets": [
                {
                    "label": "Opportunity Score",
                    "data": [p["opportunity_score"] for p in top_cards],
                    "backgroundColor": "#3b82f6",
                }
            ],
        },
    }


_SEASON_EVENT_PROFILES: Dict[str, Dict[str, Any]] = {
    "summer": {
        "label": "Summer Peak",
        "period": "March – June (Peak heatwave Apr–May)",
        "calendar_basis": "Fixed annual meteorological season across most of India",
        "prep_window": "January – Mid-February (6–8 weeks before March onset)",
        "historical_indicator": "Historically drives sharp surge in cooling appliances, insulated hydration, sun-protection textiles, and cold beverages.",
        "categories": ["Vacuum-insulated bottles", "Portable rechargeable neck/desk fans", "UPF sun sleeves & cotton apparel", "Cold-brew & electrolyte mixes"],
        "target_buyers": "Two-wheeler/metro commuters, students, gyms, offices, outdoor workers",
        "competition": "Medium-High in plain bottles; Lower in ergonomic fans & UPF bundles",
        "sourcing": "Moradabad (steelware), Tiruppur (cotton wear), Delhi/Mumbai (USB fan OEMs)",
        "risks": "Excess cooling-appliance stock post-June monsoon arrival",
    },
    "monsoon": {
        "label": "Monsoon / Rainy Season",
        "period": "June – September (SW Monsoon; Oct–Dec for Tamil Nadu NE Monsoon)",
        "calendar_basis": "IMD meteorological season (state onset varies: Kerala/Coastal Karnataka late May–Jun; Chennai Oct–Dec)",
        "prep_window": "April – Mid-May (6–8 weeks before June rains; Aug–Sep for TN NE Monsoon)",
        "historical_indicator": "Historically increases demand for waterproof commuter gear, moisture-barrier food storage, anti-mold home care, and immunity teas.",
        "categories": ["Two-wheeler rainwear & bag covers", "Waterproof footwear", "Solar IP65 lights", "Moisture-proof storage & herbal teas"],
        "target_buyers": "Gig/delivery riders, daily commuters, apartment societies, HORECA",
        "competition": "Moderate in durable seam-sealed rainwear; Higher in cheap plastic ponchos",
        "sourcing": "Bhiwandi, Mumbai, Ludhiana waterproofing textile & footwear factories",
        "risks": "Transit dampness damage without polybag inner liners; quality returns on leaky seams",
    },
    "winter": {
        "label": "Winter Season",
        "period": "November – February (Peaks Dec–Jan; mild in Bengaluru/South vs sharp in North India)",
        "calendar_basis": "Fixed annual meteorological winter",
        "prep_window": "September – Mid-October (6–8 weeks ahead)",
        "historical_indicator": "North/Central India historically sees strong thermal wear, room heaters, and warm beverages; South India favors light hoodies & hot coffee/tea.",
        "categories": ["Thermal flasks", "Heavyweight 240 GSM hoodies/tees", "Winter skincare & herbal balms", "Artisanal tea & roasted coffee"],
        "target_buyers": "North India households & students; South India prefers light layers & warm beverages",
        "competition": "High in generic fleece; Moderate in organic wellness & specialty beverages",
        "sourcing": "Ludhiana & Tiruppur knitwear clusters; Assam/Coorg estates",
        "risks": "Geographic mismatch (heavy woolens stall in warm Southern metros)",
    },
    "wedding": {
        "label": "Indian Wedding & Bridal Season",
        "period": "November – February & April – May (Auspicious Shubh Muhurat dates)",
        "calendar_basis": "Lunar-solar Panchang wedding Muhurat clusters",
        "prep_window": "8–10 weeks ahead of Nov–Feb & Apr–May clusters",
        "historical_indicator": "Historically drives bulk return gifts (tamboolam/mithai), copper/brass drinkware, ethnic home decor, and packaged staples.",
        "categories": ["Copper/brass return gift sets", "Dry fruit & gourmet hampers", "Decorative LED/solar lighting", "Ethnic organizers"],
        "target_buyers": "Wedding families, event planners, boutique caterers, bulk corporate gift buyers",
        "competition": "Moderate with custom packaging; High in unbranded bulk items",
        "sourcing": "Jaipur, Moradabad, Surat & Chickpet (Bengaluru) wholesale gifting markets",
        "risks": "Custom-printed box MOQs and tight event-date delivery SLAs",
    },
    "school": {
        "label": "School & College Reopening",
        "period": "Late May – June (Annual K-12 & Bengaluru schools) and January (Semester 2)",
        "calendar_basis": "State education board academic calendars (Karnataka typically late May–Jun)",
        "prep_window": "March – April for June reopening (6–8 weeks prior)",
        "historical_indicator": "Historically drives dependable annual spikes in insulated lunch/water gear, backpacks, stationery combos, and breathable uniforms.",
        "categories": ["Insulated school bottles & lunch boxes", "Silicone travel/bag organizers", "Breathable cotton tees", "Healthy millet snack packs"],
        "target_buyers": "Parents of school children, hostel/college students, campus stores",
        "competition": "Medium-High on marketplaces; Stronger margins on durable 3-piece bundles",
        "sourcing": "Mumbai/Delhi bag & steelware hubs; Sivakasi stationery & Tiruppur apparel",
        "risks": "Missing the strict May–June 4-week purchasing peak",
    },
    "diwali": {
        "label": "Diwali (Deepavali) Festival",
        "period": "October – November (Kartika Amavasya; shifts ~10–11 days annually per lunar calendar)",
        "calendar_basis": "Hindu lunar Kartika calendar (verify exact Panchang Amavasya date each year)",
        "prep_window": "August – Mid-September (8–10 weeks prior for corporate gifting & bulk)",
        "historical_indicator": "India's largest annual consumer & B2B corporate gifting peak across home decor, dry fruit hampers, brass/copper drinkware, and sweets.",
        "categories": ["Corporate dry fruit & millet hampers", "Hammered copper/brass gift sets", "Solar & LED festive lighting", "Natural diya & decor kits"],
        "target_buyers": "Corporate HR teams, urban households, kirana & gift shop wholesalers",
        "competition": "High; early B2B corporate catalog outreach wins before Oct 1",
        "sourcing": "Moradabad, Delhi Sadar Bazaar, Jaipur, Surat, Chickpet (Bengaluru)",
        "risks": "Freight congestion 15 days before Diwali and post-festival perishable leftovers",
    },
    "holi": {
        "label": "Holi Festival",
        "period": "March (Phalguna Purnima; lunar full moon date)",
        "calendar_basis": "Hindu lunar Phalguna Purnima (verify exact March calendar date each year)",
        "prep_window": "Mid-January – February (5–7 weeks ahead)",
        "historical_indicator": "Strong 3-week burst in natural/herbal gulal, pichkari/water gear, white cotton t-shirts, and festive dry-fruit beverages.",
        "categories": ["Herbal skin-safe gulal kits", "Cotton festive tees", "Eco protective eyewear & waterproof phone pouches"],
        "target_buyers": "Apartment societies, college event organizers, families, B2B event vendors",
        "competition": "High on chemical colors; Lower & higher-margin in certified organic herbal gulal",
        "sourcing": "Mathura, Hathras, Jaipur natural color clusters; Tiruppur white cotton tees",
        "risks": "Ultra-short 2-week retail window — liquidate or bundle pre-event",
    },
    "eid": {
        "label": "Eid (Eid-ul-Fitr & Eid-ul-Adha)",
        "period": "Shifts ~11 days earlier annually per Islamic Hijri lunar calendar (Moon sighting)",
        "calendar_basis": "Islamic Hijri lunar calendar (subject to official crescent moon sighting)",
        "prep_window": "6–8 weeks prior (covering Ramadan buildup through Eid)",
        "historical_indicator": "Sustained Ramadan evening & Eid spike in premium dry fruits, dates, attar/gifting hampers, apparel, and beverage mixes.",
        "categories": ["Artisan dry fruit & date gift boxes", "Specialty tea & cold-brew packs", "Apparel & festive tableware"],
        "target_buyers": "Families, community gifting buyers, specialty grocery/bakery retailers",
        "competition": "Moderate-High; hygienic sealed packaging & premium gift boxes stand out",
        "sourcing": "Mumbai Crawford/APMC dry fruit wholesalers, Surat textiles, Kerala/Coorg spices",
        "risks": "Moon-sighting shifts final peak day by 1–2 days; avoid rigid date printing",
    },
    "christmas": {
        "label": "Christmas & Year-End Holiday",
        "period": "December 15 – December 31 (Christmas Dec 25)",
        "calendar_basis": "Fixed Gregorian calendar date (Dec 25)",
        "prep_window": "Late October – Mid-November (6 weeks prior)",
        "historical_indicator": "Strong corporate year-end gifting, Secret Santa (₹300–₹800 range), bakery/coffee hampers, and winter home lighting in metros like Bengaluru & Mumbai.",
        "categories": ["Insulated bottles/tumblers (Secret Santa)", "Specialty coffee & tea gift boxes", "Solar/LED balcony lights", "Eco gift hampers"],
        "target_buyers": "Tech parks & corporate Secret Santa buyers, cafes, metro urban families",
        "competition": "Moderate in Secret Santa sub-₹799 tier",
        "sourcing": "Delhi/Mumbai novelty hubs, Coorg/Chikmagalur coffee estates",
        "risks": "Delivery delays in Dec peak logistics week",
    },
    "new year": {
        "label": "New Year Retail & Resolution Wave",
        "period": "December 20 – January 20 (New Year Jan 1)",
        "calendar_basis": "Fixed Gregorian calendar date (Jan 1)",
        "prep_window": "Mid-November – Early December",
        "historical_indicator": "Drives corporate planner/desk kits alongside January fitness, hydration, organic millet, and desk-organization resolutions.",
        "categories": ["Insulated fitness bottles", "Organic millets & wellness combos", "Foldable gym/travel organizers", "Microfiber desk/tech kits"],
        "target_buyers": "Fitness/resolution buyers, corporate employee onboarding teams, students",
        "competition": "Moderate; wellness & productivity bundles outperform standalone SKUs",
        "sourcing": "Moradabad steelware, Karnataka/Telangana millet FPOs, Panipat microfiber",
        "risks": "January ad spend surge from big fitness brands",
    },
    "pongal": {
        "label": "Pongal / Makar Sankranti",
        "period": "January 14 – January 17",
        "calendar_basis": "Fixed Hindu solar Makara Sankranti transition (mid-January)",
        "prep_window": "Early December (5–6 weeks ahead)",
        "historical_indicator": "Strong rural & urban South India harvest gifting in jaggery/millet/rice staples, brass/copper cookware, and traditional textiles.",
        "categories": ["Copper/brass cookware & gift sets", "Millet & traditional gourmet boxes", "Festive ethnic home decor"],
        "target_buyers": "Tamil Nadu, Karnataka & AP households, corporate Pongal gifting (Chennai/Bengaluru)",
        "competition": "Low-Medium online outside regional grocery apps",
        "sourcing": "Kumbakonam/Moradabad brassware, Tamil Nadu/Karnataka millet processors",
        "risks": "Regional flavor specificity (avoid generic North Indian sweets in TN hampers)",
    },
    "ugadi": {
        "label": "Ugadi / Gudi Padwa Regional New Year",
        "period": "Late March – Early April (Chaitra Shukla Pratipada)",
        "calendar_basis": "Lunisolar Chaitra month Day 1 (verify exact annual Panchang date)",
        "prep_window": "February (5–6 weeks prior)",
        "historical_indicator": "Marks major auspicious buying in Karnataka, Andhra, Telangana & Maharashtra for new utensils, gold/brass gifting, apparel, and fresh pantry restocking.",
        "categories": ["Copper/brass pooja & drinkware sets", "Dry fruit & jaggery/millet hampers", "Casual apparel & summer bottles"],
        "target_buyers": "Households and regional B2B traders in Karnataka (Bengaluru/Mysuru), AP, Telangana & Maharashtra",
        "competition": "Low online competition compared to Diwali",
        "sourcing": "Chickpet Bengaluru, Moradabad, local Karnataka FPOs",
        "risks": "Overlaps with early Summer onset — pair gifting stock with Summer hydration",
    },
    "onam": {
        "label": "Onam Harvest Festival",
        "period": "August – Early September (Malayalam Chingam month)",
        "calendar_basis": "Malayalam solar-lunar Kollavarsham calendar (verify exact Thiruvonam date)",
        "prep_window": "Late June – July (6–7 weeks prior)",
        "historical_indicator": "Massive retail spending peak across Kerala and Bengaluru's large Malayali diaspora in kasavu ethnic wear, gifting hampers, kitchenware, and spices.",
        "categories": ["Dry fruit/spice gourmet hampers", "Copper/brass serving & gifting sets", "Breathable cotton apparel"],
        "target_buyers": "Kerala households, Bengaluru/Chennai diaspora families, corporate Onam sadhya/gifting teams",
        "competition": "Low-Medium outside Kerala-specific brands",
        "sourcing": "Kochi/Kozhikode spice & textile suppliers, Tiruppur cotton mills",
        "risks": "Coincides with heavy SW monsoon transit — enforce moisture-sealed outer cartons",
    },
    "ganesh chaturthi": {
        "label": "Ganesh Chaturthi (Gowri-Ganesha)",
        "period": "August – September (Bhadrapada Shukla Chaturthi)",
        "calendar_basis": "Hindu lunar Bhadrapada calendar (verify exact Chaturthi date annually)",
        "prep_window": "July (6–7 weeks ahead)",
        "historical_indicator": "Peak demand across Maharashtra and Karnataka (Bengaluru/Pune/Mumbai) for eco clay idols, eco decor, solar lights, modak/dry-fruit boxes, and eco packaging.",
        "categories": ["Eco clay idol & natural decor kits", "Dry fruit & festive sweet hampers", "Bamboo eco-plates for pandals/prasad", "Solar festive lights"],
        "target_buyers": "Housing societies, pandal committees, families in Maharashtra & Karnataka",
        "competition": "Growing demand for certified eco-friendly/dissolvable kits vs traditional POP",
        "sourcing": "Pen (Maharashtra) & Channapatna/Bengaluru artisan clusters; eco-tableware mills",
        "risks": "Fragile clay shipping requires moulded pulp/foam inserts & local warehousing",
    },
}


_REGIONAL_DEMAND_PROFILES: Dict[str, Dict[str, Any]] = {
    "karnataka": {
        "display_name": "Karnataka (State-Specific Profile)",
        "climate_and_seasons": "Coastal & Malnad districts see intense SW monsoon from late May; Interior Karnataka (Bengaluru/Mysuru/Hubballi) stays mild in winter (15–26°C) and hot in Mar–May (32–38°C).",
        "key_festivals": "Ugadi (Mar–Apr), Gowri-Ganesha / Ganesh Chaturthi (Aug–Sep), Mysuru Dasara (Oct), Deepavali (Oct–Nov), Makara Sankranti (Jan).",
        "regional_nuance": "Do NOT extrapolate North India heavy winter woolens here — mild winters favor light cottons, specialty Coorg coffee, millets (ragi/jowar wellness), and eco-friendly B2B HORECA packaging.",
        "local_sourcing_hubs": "Chickpet & KR Market (Bengaluru wholesale), Peenya & Bommasandra (packaging/plastics), Coorg/Chikmagalur (coffee & spices), Hubballi-Dharwad / Belagavi (agri-food).",
    },
    "bengaluru": {
        "display_name": "Bengaluru / Bangalore (City-Specific Profile)",
        "climate_and_seasons": "Moderate year-round climate (no harsh winter), warm peak in Mar–May, frequent heavy evening rains Jun–Oct.",
        "key_festivals": "Ugadi, Ganesh Chaturthi, Dasara, Diwali, Onam (large diaspora), plus Corporate Secret Santa / Christmas & June School Reopening.",
        "regional_nuance": "Tech-park & apartment ecosystem drives above-average adoption of eco cloud-kitchen packaging, cold-brew/specialty coffee, ergonomic WFH/commuter gear, and organic millets.",
        "local_sourcing_hubs": "Chickpet, Avenue Road, SP Road (electronics), Peenya Industrial Area, Yeshwanthpur APMC, Chikmagalur/Coorg direct estates.",
    },
    "maharashtra": {
        "display_name": "Maharashtra (Mumbai / Pune Profile)",
        "climate_and_seasons": "Intense Jun–Sep coastal & Western Ghats rains; humid summers Mar–May.",
        "key_festivals": "Ganesh Chaturthi (largest regional retail peak), Gudi Padwa (Mar–Apr), Diwali, Monsoon commute season.",
        "regional_nuance": "Waterproof two-wheeler commuter gear in Jun–Sep and eco-friendly Ganesh Chaturthi decor/prasad packaging in Aug–Sep strongly outperform national averages.",
        "local_sourcing_hubs": "Bhiwandi (logistics & textiles), Crawford Market & APMC Vashi (dry fruits/FMCG), Pune/Pimpri-Chinchwad.",
    },
    "tamil nadu": {
        "display_name": "Tamil Nadu (Chennai / Coimbatore Profile)",
        "climate_and_seasons": "Main rainy season is the North-East Monsoon (Oct–Dec), NOT Jul–Sep SW Monsoon! Intense heat Mar–Jul.",
        "key_festivals": "Pongal (Jan 14–17 — primary peak), Tamil New Year (Apr), Aadi discounts (Jul–Aug), Diwali (Oct–Nov).",
        "regional_nuance": "Monsoon inventory timing MUST shift to October–December for Chennai/coastal TN, and Pongal (Jan) rivals Diwali for home/brass/food gifting.",
        "local_sourcing_hubs": "Tiruppur (apparel knitwear), Coimbatore (packaging/machinery), Erode/Salem (turmeric & textiles), Chennai Parrys.",
    },
    "kerala": {
        "display_name": "Kerala (State-Specific Profile)",
        "climate_and_seasons": "Earliest SW Monsoon onset (late May–Sep) plus NE Monsoon showers (Oct–Nov); tropical humid year-round.",
        "key_festivals": "Onam (Aug–Sep — peak annual spend), Vishu (Apr), Christmas/Eid (very strong coastal gifting).",
        "regional_nuance": "Zero demand for heavy winterwear; sustained demand for breathable cottons, anti-humidity packaging, solar backup lighting, and Onam/Christmas gourmet gifting.",
        "local_sourcing_hubs": "Kochi, Kozhikode, Thrissur textile & spice trading belts.",
    },
    "delhi": {
        "display_name": "Delhi / NCR & North India Profile",
        "climate_and_seasons": "Extreme summer heatwaves (Apr–Jun, 42°C+) AND sharp cold winter (Dec–Feb, 5–15°C).",
        "key_festivals": "Diwali, Holi, Karva Chauth, Rakhi, Heavy Nov–Feb Wedding season.",
        "regional_nuance": "Unlike Southern cities, Delhi/NCR sees genuine twin peaks: intense summer cooling (fans/bottles) AND winter thermal/heavyweight apparel demand.",
        "local_sourcing_hubs": "Sadar Bazaar, Chandni Chowk, Bawana/Okhla industrial areas, Panipat (textiles), Moradabad (metalware).",
    },
}


def analyze_regional_seasonality(
    season: Optional[str] = None,
    region: str = "India",
    db: Optional[Session] = None,
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Phase 6 Seasonal, Festival & Regional Demand Intelligence Engine.
    Distinguishes historical observations, upcoming seasonal forecasts, and assumptions.
    """
    season_info = _detect_current_and_upcoming_seasons()
    raw_season = (season or season_info["upcoming_season"]).strip()
    lowered_s = raw_season.lower()
    region_clean = (region or "India").strip()
    reg_key = region_clean.lower()

    # Map festival/season synonyms cleanly
    synonym_map = [
        ("diwali", "diwali"), ("deepavali", "diwali"),
        ("holi", "holi"),
        ("eid", "eid"), ("ramadan", "eid"),
        ("christmas", "christmas"), ("xmas", "christmas"),
        ("new year", "new year"),
        ("pongal", "pongal"), ("sankranti", "pongal"), ("makar", "pongal"),
        ("ugadi", "ugadi"), ("gudi padwa", "ugadi"),
        ("onam", "onam"),
        ("ganesh", "ganesh chaturthi"), ("ganesha", "ganesh chaturthi"),
        ("rainy", "monsoon"), ("monsoon", "monsoon"),
        ("wedding", "wedding"), ("bridal", "wedding"),
        ("school", "school"), ("college", "school"),
        ("summer", "summer"),
        ("winter", "winter"),
    ]
    matched_key = "summer" if "summer" in season_info["upcoming_season"].lower() else "diwali"
    for kw, target_k in synonym_map:
        if kw in lowered_s:
            matched_key = target_k
            break
    if "festival" in lowered_s and matched_key not in _SEASON_EVENT_PROFILES:
        matched_key = "diwali"

    profile = _SEASON_EVENT_PROFILES.get(matched_key, _SEASON_EVENT_PROFILES["summer"])
    reg_profile = _REGIONAL_DEMAND_PROFILES.get(
        reg_key,
        {
            "display_name": f"{region_clean} (Localized Market Profile)",
            "climate_and_seasons": f"Adjust timing for {region_clean}'s local temperature/rain onset rather than relying solely on national dates.",
            "key_festivals": "Mix of national festivals (Diwali, Holi, Eid, Christmas) and state-level harvest/New Year events.",
            "regional_nuance": f"National-level averages mask city/state preferences in {region_clean}; validate local buyer baskets and freight lead times.",
            "local_sourcing_hubs": f"Nearest regional B2B wholesale mandi + Moradabad / Tiruppur / Mumbai manufacturing clusters.",
        },
    )

    # Live external seasonal/festival & regional research + search trend suggestions
    geo_code = "US" if region_clean.upper() in {"US", "USA"} else "IN"
    event_query = f"{profile['label']} {region_clean} seasonal demand retail trends"
    news = search_google_news_rss(query=event_query, region=geo_code, limit=5)
    sug = fetch_google_search_suggestions(query=f"{profile['label']} products {region_clean}", region=geo_code)
    trends_rss = fetch_google_trends_rss(geo=geo_code, limit=6)
    ref_cal = fetch_reference_summary(profile["label"]) if matched_key in {"diwali", "holi", "eid", "pongal", "ugadi", "onam", "ganesh chaturthi", "christmas"} else {"citations": [], "summary": ""}

    seen_urls = set()
    citations: List[Dict[str, Any]] = []
    for c in news.get("citations", []) + sug.get("citations", []) + ref_cal.get("citations", []) + trends_rss.get("citations", [])[:2]:
        u = c.get("url")
        if u and u not in seen_urls:
            seen_urls.add(u)
            citations.append(c)

    # Score candidate products for this specific season/festival + region
    scored_cards = []
    for c in _candidate_catalog():
        tags = c["seasons"]
        rel = 0
        if matched_key in tags:
            rel += 25
        if reg_key in tags:
            rel += 12
        if "festival" in tags and matched_key in {"diwali", "holi", "eid", "pongal", "ugadi", "onam", "ganesh chaturthi", "christmas"}:
            rel += 10
        if rel == 0:
            continue
        sc = compute_opportunity_score(*c["scores"])
        scored_cards.append((
            rel,
            sc["opportunity_score"],
            {
                "name": c["name"],
                "category": c["category"],
                "opportunity_score": sc["opportunity_score"],
                "confidence": sc["confidence"],
                "estimated_demand": c["estimated_demand"],
                "competition": c["competition"],
                "wholesale_price_range": c["wholesale_range"],
                "selling_price_range": c["selling_range"],
                "margin_potential": f"~{c['margin_pct']:.0f}% gross margin (estimate)",
                "investment_required": f"₹{c['min_budget_inr']:,}+ initial batch",
                "sourcing_difficulty": c["sourcing_difficulty"],
                "risk_level": c["risk"],
                "market_evidence": f"Seasonal fit: {profile['label']} in {region_clean} | Live news status: {news['live_status']}",
                "score_breakdown": sc["breakdown"],
                "target_customers": c.get("target_customers") or profile["target_buyers"],
                "advantages": c.get("advantages", []),
                "disadvantages": c.get("disadvantages", []),
                "trend_signal": ", ".join(sug.get("suggestions", [])[:2]) or f"{profile['label']} search queries",
            },
        ))

    scored_cards.sort(key=lambda x: (x[0], x[1]), reverse=True)
    top_cards = [x[2] for x in scored_cards[:4]]

    # Optional internal DemandFlow DB historical check (when db session provided)
    db_seasonal_signal = None
    if db is not None:
        q_cnt = db.query(Product).filter(Product.is_active == True)
        if workspace_id is not None:
            q_cnt = q_cnt.filter(Product.workspace_id == workspace_id)
        active_cnt = q_cnt.count()
        if active_cnt > 0:
            db_seasonal_signal = (
                f"Verified Internal DB: {active_cnt} active wholesale staples tracked; internal ML seasonality captures weekday/rolling volume trends, "
                f"while festival surges rely on external calendar & B2B market indicators below."
            )

    prep_timeline = [
        ["8–10 Weeks Before Peak", "Supplier Shortlisting & Samples", f"Request GST quotes & paid samples from {reg_profile['local_sourcing_hubs']}."],
        ["5–6 Weeks Before Peak", "Bulk PO & Custom Packaging", "Confirm MOQ, quality/moisture QC specs, and lock initial batch before factory backlog."],
        ["2–3 Weeks Before Peak", "Inventory Inward & Listings", f"Receive stock locally in {region_clean}, publish SEO/WhatsApp B2B catalogs, seed creator demos."],
        ["Peak Window -> Final 10 Days", "Reorder & Markdown Guard", "Scale ads on winning SKUs; halt fresh POs 10 days before event cutoff to prevent dead stock."],
    ]

    report_rows = [
        ["Upcoming Event / Season", profile["label"]],
        ["Relevant Period", profile["period"]],
        ["Calendar Date Basis", profile["calendar_basis"]],
        ["Regional Focus", reg_profile["display_name"]],
        ["Regional Demand Nuance", reg_profile["regional_nuance"]],
        ["Historical Observations", profile["historical_indicator"] + (f" ({db_seasonal_signal})" if db_seasonal_signal else "")],
        ["Target Customer Segments", profile["target_buyers"]],
        ["Competition Overview", profile["competition"]],
        ["Sourcing Considerations", f"{profile['sourcing']} | Local: {reg_profile['local_sourcing_hubs']}"],
        ["Key Seasonal Risks", profile["risks"]],
        ["Recommended Prep Period", profile["prep_window"]],
    ]

    chart_payload = (
        {
            "title": f"{profile['label']} Opportunity Scores ({region_clean})",
            "chart_type": "bar",
            "labels": [c["name"][:28] for c in top_cards],
            "datasets": [
                {
                    "label": "Opportunity Score (0-100 Estimate)",
                    "data": [c["opportunity_score"] for c in top_cards],
                    "backgroundColor": "#8b5cf6",
                }
            ],
        }
        if top_cards
        else None
    )

    return {
        "facts": {
            "current_date": season_info["reference_date"],
            "current_season": season_info["current_season"],
            "upcoming_season": season_info["upcoming_season"],
            "upcoming_event_or_season": profile["label"],
            "relevant_period": profile["period"],
            "calendar_basis": profile["calendar_basis"],
            "preparation_period": profile["prep_window"],
            "region": region_clean,
            "regional_profile": reg_profile,
            "regional_differentiation_note": reg_profile["regional_nuance"],
            "live_news_status": news["live_status"],
            "retrieved_at": news.get("retrieved_at"),
            "search_trend_queries": sug.get("suggestions", []),
            "calendar_reference_summary": ref_cal.get("summary", ""),
            "historical_observations": profile["historical_indicator"],
            "forecasts_and_upcoming_outlook": (
                f"Projected opportunity across {', '.join(profile['categories'])} in {region_clean} during {profile['period']} "
                f"(assumes buyer sentiment follows historical seasonal patterns and sourcing begins during {profile['prep_window']})."
            ),
            "preparation_timeline": prep_timeline,
            "assumptions_and_limitations": [
                "Lunar festival dates (Diwali, Holi, Eid, Ugadi, Onam, Ganesh Chaturthi) shift annually and should be verified against official regional Panchang / moon-sighting announcements.",
                "Regional demand in states/cities (e.g., Karnataka monsoon onset & mild winter vs North India) must NOT be inferred from national-level averages.",
                "Wholesale/selling prices and margins are indicative benchmarks, not guaranteed live quotes.",
            ],
            "report_sections": dict(report_rows),
        },
        "product_cards": top_cards,
        "citations": citations[:10],
        "table": {
            "title": f"Seasonal & Festival Opportunity Report — {profile['label']} ({region_clean})",
            "columns": ["Intelligence Dimension", "Verified Evidence, Regional Context & Preparation Plan"],
            "rows": report_rows,
        },
        "chart": chart_payload,
    }


def research_competitors_and_market(
    product_or_category: str,
    region: str = "India",
) -> Dict[str, Any]:
    """Retrieve live public competitor listings, prices, ratings, features, and market gaps."""
    clean_topic = (product_or_category or "wholesale FMCG").strip()
    geo = "IN" if "india" in region.lower() or "bangalore" in region.lower() else "US"
    amz = fetch_live_amazon_in_competitors(clean_topic, limit=6)
    research = run_external_market_research(
        query=f"{clean_topic} brands competitors price customer review {region}",
        region=geo,
        include_trends=False,
    )

    competitors = amz.get("competitors", [])
    seen_urls = set()
    citations: List[Dict[str, Any]] = []
    for c in amz.get("citations", []) + research.get("citations", []):
        u = c.get("url")
        if u and u not in seen_urls:
            seen_urls.add(u)
            citations.append(c)

    numeric_prices = [c["price_value"] for c in competitors if c.get("price_value") is not None]
    min_p = min(numeric_prices) if numeric_prices else None
    max_p = max(numeric_prices) if numeric_prices else None
    avg_p = amz.get("avg_observed_price_inr")

    market_gaps = []
    low_rated = [c["competitor_name"] for c in competitors if c.get("rating_value") is not None and c["rating_value"] < 4.0]
    if low_rated:
        market_gaps.append(
            f"Quality/durability gap: {', '.join(low_rated[:3])} scored below 4.0/5 on Amazon India listings, indicating room for stricter QC or warranty backing."
        )
    if min_p and max_p and max_p > min_p * 1.8:
        market_gaps.append(
            f"Mid-tier value gap between ₹{min_p:,.0f} entry items and ₹{max_p:,.0f} premium brands (observed avg ₹{avg_p:,.0f})."
        )
    if not market_gaps:
        market_gaps.append(
            "Bundle differentiation, transparent certifications/spec sheets, and faster regional fulfillment stand out where listings look uniform."
        )

    if competitors:
        table_payload = {
            "title": f"Live Competitor Price & Feature Comparison — {clean_topic}",
            "columns": ["Competitor", "Product Listing", "Listed Price", "Rating / Feedback", "Key Features", "Advantage / Gap"],
            "rows": [
                [
                    c["competitor_name"],
                    c["product"][:68],
                    c["listed_price"],
                    c["customer_feedback"],
                    ", ".join(c.get("features", [])[:3]),
                    (c["advantages"][0] if c.get("advantages") else "Listed"),
                ]
                for c in competitors
            ],
        }
    else:
        table_payload = {
            "title": f"Competitive Positioning Matrix — {clean_topic} (Live Listings Unavailable)",
            "columns": ["Market Tier", "Pricing Position", "Saturation & Margin Benchmark", "Differentiation Opportunity"],
            "rows": [
                ["Mass / Unbranded Marketplace", "Entry (Lowest price)", "High saturation, thin margins (12-18%), price wars", "Bundle packs, reliability warranty, faster local delivery"],
                ["Mid-Market D2C / Regional Brands", "Mid-tier (Value + Quality)", "Moderate competition, healthy margins (32-48%)", "Eco-certified packaging, regional design, B2B+D2C hybrid"],
                ["Premium / Specialty Niche", "Premium (Highest ASP)", "Lower volume, strong brand loyalty (45-60% margin)", "Verified lab/certification reports, gifting"],
            ],
        }

    priced_comps = [c for c in competitors if c.get("price_value") is not None]
    chart_payload = (
        {
            "title": f"Observed Competitor Listed Prices (₹) — {clean_topic}",
            "chart_type": "bar",
            "labels": [c["competitor_name"][:22] for c in priced_comps],
            "datasets": [
                {
                    "label": "Listed Price (INR)",
                    "data": [c["price_value"] for c in priced_comps],
                    "backgroundColor": "#3b82f6",
                }
            ],
        }
        if len(priced_comps) >= 2
        else None
    )

    return {
        "facts": {
            "topic": clean_topic,
            "region": region,
            "live_competitor_status": amz.get("live_status"),
            "live_research_status": "live" if (amz.get("live_status") == "live" or research.get("live_status") == "live") else "unavailable",
            "retrieved_at": amz.get("retrieved_at") or research.get("retrieved_at"),
            "competitors_found": len(competitors),
            "price_summary_inr": {
                "min": min_p,
                "max": max_p,
                "avg": avg_p,
            },
            "market_gaps": market_gaps,
            "competitors": competitors,
            "reference_summary": research.get("reference_summary", ""),
            "transparency_note": "Competitor names, prices, ratings, and URLs above come strictly from live public Amazon India search results & news feeds; unavailable metrics are omitted rather than invented.",
        },
        "competitor_cards": competitors,
        "citations": citations[:10],
        "table": table_payload,
        "chart": chart_payload,
    }


def research_suppliers_and_sourcing(
    db: Session,
    product_query: str,
    region: str = "India",
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Combine verified internal DemandFlow suppliers with live B2B supplier directory listings & portal access transparency."""
    clean_q = (product_query or "").strip()
    geo = "IN" if "india" in region.lower() or "bangalore" in region.lower() else "US"

    # 1. Check existing DemandFlow DB suppliers & products first
    db_matches = []
    supplier_cards: List[Dict[str, Any]] = []
    prod_q = db.query(Product).filter(Product.is_active == True)
    if workspace_id is not None:
        prod_q = prod_q.filter(Product.workspace_id == workspace_id)
    all_products = prod_q.all()
    for p in all_products:
        if any(tok in p.name.lower() or tok in p.category.lower() for tok in clean_q.lower().split() if len(tok) >= 3):
            sup = p.supplier
            db_matches.append({
                "product": p.name,
                "supplier_name": sup.name,
                "location": sup.location,
                "lead_time_days": sup.lead_time_days,
                "reliability_score": sup.reliability_score,
                "unit_cost_usd": p.unit_cost,
                "source": "DemandFlow Internal MySQL/SQL DB",
            })
            supplier_cards.append({
                "supplier_name": sup.name,
                "product": p.name,
                "location": sup.location,
                "listed_price": f"₹{p.unit_cost:.2f} / {p.unit} (internal cost)",
                "price_numeric": float(p.unit_cost),
                "moq": "Internal Vendor Contract",
                "website": None,
                "contact_info": sup.contact_email or "Internal Procurement Contact",
                "source_url": "/inventory",
                "source_name": "DemandFlow Internal DB",
                "verification_status": f"Internal Partner ({sup.reliability_score}% reliability)",
                "availability": "Active Warehouse SKU",
                "shipping_info": f"Lead time: {sup.lead_time_days} days",
                "reputation_indicators": f"{sup.reliability_score}% historical reliability",
            })

    # 2. Live public ExportersIndia B2B supplier extraction
    ei = fetch_live_exportersindia_suppliers(clean_q, limit=6)
    live_suppliers = ei.get("suppliers", [])
    supplier_cards.extend(live_suppliers)

    # 3. Live news & industry feed
    news = search_google_news_rss(
        query=f"{clean_q} wholesale manufacturer supplier {region}",
        region=geo,
        limit=5,
    )

    q_enc = quote_plus(clean_q)
    portal_links = {
        "exportersindia": {"status": ei.get("live_status"), "url": ei.get("search_url")},
        "indiamart": {"status": "js_rendered_direct_link_only", "url": f"https://dir.indiamart.com/search.mp?ss={q_enc}"},
        "tradeindia": {"status": "js_rendered_direct_link_only", "url": f"https://www.tradeindia.com/search.html?keyword={q_enc}"},
        "alibaba": {"status": "bot_check_direct_link_only", "url": f"https://www.alibaba.com/trade/search?SearchText={q_enc}"},
        "udaan": {"status": "login_required_b2b_app", "url": "https://udaan.com/"},
    }

    seen_urls = set()
    citations: List[Dict[str, Any]] = []
    for c in ei.get("citations", []) + news.get("citations", []):
        u = c.get("url")
        if u and u not in seen_urls:
            seen_urls.add(u)
            citations.append(c)

    if supplier_cards:
        table_payload = {
            "title": f"Retrieved Wholesale Suppliers & Manufacturers — {clean_q}",
            "columns": ["Supplier Name", "Product", "Location", "Listed Price", "MOQ", "Verification / Source"],
            "rows": [
                [
                    s["supplier_name"],
                    s["product"][:58],
                    s["location"],
                    s["listed_price"],
                    s["moq"],
                    f"{s['source_name']} ({s['verification_status']})",
                ]
                for s in supplier_cards
            ],
        }
    else:
        table_payload = {
            "title": f"Wholesale Directory Coverage — {clean_q} (No Direct Live Listings Returned)",
            "columns": ["B2B Platform", "Access Status", "Official Search / Portal URL"],
            "rows": [
                ["ExportersIndia", str(ei.get("live_status")), ei.get("search_url") or "https://www.exportersindia.com/"],
                ["IndiaMART", "JS-hydrated (verify manually via portal)", f"https://dir.indiamart.com/search.mp?ss={q_enc}"],
                ["TradeIndia", "JS-hydrated (verify manually via portal)", f"https://www.tradeindia.com/search.html?keyword={q_enc}"],
                ["Alibaba", "Protected (verify manually via portal)", f"https://www.alibaba.com/trade/search?SearchText={q_enc}"],
                ["Udaan", "Requires registered B2B buyer login", "https://udaan.com/"],
            ],
        }

    return {
        "facts": {
            "product_query": clean_q,
            "region": region,
            "internal_db_suppliers": db_matches,
            "live_directory_status": ei.get("live_status"),
            "live_research_status": "live" if (ei.get("live_status") == "live" or news.get("live_status") == "live") else "unavailable",
            "retrieved_at": ei.get("retrieved_at") or news.get("retrieved_at"),
            "suppliers_found": len(supplier_cards),
            "suppliers": supplier_cards,
            "portal_access_matrix": portal_links,
            "note": "Displayed external suppliers are strictly live listings retrieved from ExportersIndia without fabricated company names, prices, or contacts. IndiaMART, TradeIndia, Udaan, and Alibaba status is shown honestly.",
        },
        "supplier_cards": supplier_cards,
        "citations": citations[:10],
        "table": table_payload,
    }


def generate_marketing_strategy(
    product_name: str,
    region: str = "India",
    budget_inr: Optional[float] = None,
    channel_focus: Optional[str] = None,
    is_total_capital: bool = False,
) -> Dict[str, Any]:
    """Delegate Phase 8 marketing strategy, selective channels, 30-day calendar, creatives, KPIs, and risks."""
    return build_marketing_strategy_report(
        product_name=product_name,
        region=region,
        budget_inr=budget_inr,
        channel_focus=channel_focus,
        is_total_capital=is_total_capital,
    )


def calculate_investment_and_financials(
    investment_amount: Optional[float] = 200000.0,
    currency: str = "INR",
    wholesale_unit_cost: Optional[float] = None,
    selling_unit_price: Optional[float] = None,
    packaging_per_unit: float = 18.0,
    shipping_per_unit: float = 32.0,
    packaging_cost: Optional[float] = None,
    shipping_cost: Optional[float] = None,
    marketing_pct: float = 15.0,
    product_name: str = "Selected Product",
    units_purchased: Optional[int] = None,
    units_sold: Optional[int] = None,
    marketing_cost: Optional[float] = None,
    platform_fee_pct: float = 0.0,
    tax_pct: float = 0.0,
    operating_expenses: float = 0.0,
    other_expenses: float = 0.0,
    target_margin_pct: float = 30.0,
    recommend_opportunities: bool = False,
) -> Dict[str, Any]:
    """Compute validated Phase 7 revenue, total cost, gross/net profit, margin, ROI, break-even, selling price, and 3 scenarios."""
    matched = _match_catalog_entry(product_name)
    resolved_cost = float(wholesale_unit_cost) if wholesale_unit_cost is not None else (
        _extract_benchmark_val(matched["wholesale_range"], 220.0) if matched else 220.0
    )
    resolved_sell = (
        float(selling_unit_price)
        if selling_unit_price is not None
        else (_extract_benchmark_val(matched["selling_range"], 420.0) if matched else 420.0)
    )
    display_name = matched["name"] if matched and product_name.lower() not in {"selected product", "top pick"} else product_name

    result = compute_business_financials(
        product_name=display_name,
        investment_amount=investment_amount,
        units_purchased=units_purchased,
        units_sold=units_sold,
        wholesale_unit_cost=resolved_cost,
        selling_unit_price=resolved_sell,
        packaging_per_unit=packaging_per_unit,
        shipping_per_unit=shipping_per_unit,
        packaging_cost=packaging_cost,
        shipping_cost=shipping_cost,
        marketing_cost=marketing_cost,
        marketing_pct=marketing_pct,
        platform_fee_pct=platform_fee_pct,
        tax_pct=tax_pct,
        operating_expenses=operating_expenses,
        other_expenses=other_expenses,
        target_margin_pct=target_margin_pct,
        currency=currency,
    )

    if recommend_opportunities and investment_amount:
        budget = float(investment_amount)
        fitting = [c for c in _candidate_catalog() if c["min_budget_inr"] <= budget]
        cards = []
        for c in fitting[:4]:
            sc = compute_opportunity_score(*c["scores"])
            cards.append({
                "name": c["name"],
                "category": c["category"],
                "opportunity_score": sc["opportunity_score"],
                "confidence": sc["confidence"],
                "estimated_demand": c["estimated_demand"],
                "competition": c["competition"],
                "wholesale_price_range": c["wholesale_range"],
                "selling_price_range": c["selling_range"],
                "margin_potential": f"~{c['margin_pct']:.0f}% gross margin (estimate)",
                "investment_required": f"₹{c['min_budget_inr']:,}+ initial batch",
                "sourcing_difficulty": c["sourcing_difficulty"],
                "risk_level": c["risk"],
                "market_evidence": f"Fits ₹{budget:,.0f} capital budget benchmark.",
                "score_breakdown": sc["breakdown"],
                "target_customers": c.get("target_customers"),
                "advantages": c.get("advantages", []),
                "disadvantages": c.get("disadvantages", []),
            })
        result["product_cards"] = cards
        result["facts"]["fitting_products_count"] = len(cards)
        if not cards:
            result["facts"]["budget_limitation_note"] = (
                f"At ₹{budget:,.0f}, standard factory wholesale MOQs in our benchmarked catalog start at ₹32,000+. "
                f"Consider micro-test batches via local wholesalers (Udaan/local markets) or dropship/pre-order validation before committing bulk POs."
            )

    return result


def _extract_benchmark_val(range_str: str, fallback: float) -> float:
    nums = [float(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*(?:\.\d+)?)", range_str or "")]
    if len(nums) >= 2:
        return round((nums[0] + nums[1]) / 2.0, 2)
    if len(nums) == 1:
        return round(nums[0], 2)
    return fallback


def predict_growth_scenarios(
    db: Session,
    product_name: str,
    horizon_months: int = 12,
    initial_monthly_units: int = 120,
    unit_selling_price: float = 420.0,
    currency: str = "INR",
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Use internal ML forecast for existing DemandFlow products, or transparent
    3/6/12-month Conservative/Expected/Optimistic scenario trajectories for new market products.
    """
    horizon_months = max(3, min(int(horizon_months or 12), 12))
    sym = "₹" if currency.upper() == "INR" else "$"

    # Check if product exists in DemandFlow DB first
    matched_prod = None
    prod_q = db.query(Product).filter(Product.is_active == True)
    if workspace_id is not None:
        prod_q = prod_q.filter(Product.workspace_id == workspace_id)
    for p in prod_q.all():
        if p.name.lower() in product_name.lower() or product_name.lower() in p.name.lower():
            matched_prod = p
            break

    if matched_prod:
        fc = generate_product_forecast(db, matched_prod.id, horizon_days=30, persist=False)
        if fc.get("sufficient_data"):
            base_monthly_units = float(fc["total_predicted_demand"])
            unit_selling_price = float(matched_prod.selling_price)
            sym = "₹"
            currency = "INR"
            source_type = f"Internal ML Forecast ({fc['model_name']}, MAE={fc['mae']})"
        else:
            base_monthly_units = float(initial_monthly_units)
            source_type = "Scenario Estimate (insufficient internal sales history)"
    else:
        base_monthly_units = float(initial_monthly_units)
        source_type = "Scenario-Based Projection (new external market product — no internal sales history)"

    # Monthly compounding rates: Conservative 3%/mo, Expected 7%/mo, Optimistic 12%/mo
    labels = [f"Month {m}" for m in range(1, horizon_months + 1)]
    cons_rev, exp_rev, opt_rev = [], [], []
    cons_units, exp_units, opt_units = [], [], []

    for m in range(horizon_months):
        cu = round(base_monthly_units * ((1.03) ** m), 1)
        eu = round(base_monthly_units * ((1.07) ** m), 1)
        ou = round(base_monthly_units * ((1.12) ** m), 1)
        cons_units.append(cu)
        exp_units.append(eu)
        opt_units.append(ou)
        cons_rev.append(round(cu * unit_selling_price, 2))
        exp_rev.append(round(eu * unit_selling_price, 2))
        opt_rev.append(round(ou * unit_selling_price, 2))

    milestones = []
    for m_idx in [2, 5, 11]:
        if m_idx < horizon_months:
            milestones.append([
                f"{m_idx + 1}-Month Horizon",
                f"{sym}{sum(cons_rev[: m_idx + 1]):,.0f} ({sum(cons_units[: m_idx + 1]):,.0f} units)",
                f"{sym}{sum(exp_rev[: m_idx + 1]):,.0f} ({sum(exp_units[: m_idx + 1]):,.0f} units)",
                f"{sym}{sum(opt_rev[: m_idx + 1]):,.0f} ({sum(opt_units[: m_idx + 1]):,.0f} units)",
            ])

    return {
        "facts": {
            "product_name": matched_prod.name if matched_prod else product_name,
            "methodology": source_type,
            "horizon_months": horizon_months,
            "starting_monthly_units": round(base_monthly_units, 1),
            "unit_selling_price": unit_selling_price,
            "currency": currency,
            "assumptions": [
                "Conservative: 3% MoM unit growth (organic repeat + minimal ad scaling).",
                "Expected: 7% MoM unit growth (consistent marketplace + B2B repeat orders).",
                "Optimistic: 12% MoM unit growth (viral creator traction + festive/seasonal tailwinds).",
                "External market scenarios are sensitivity models, NOT validated historical ML predictions.",
            ],
            "milestones": milestones,
        },
        "table": {
            "title": f"3 / 6 / 12-Month Growth Scenarios — {matched_prod.name if matched_prod else product_name}",
            "columns": ["Horizon", "Conservative (3%/mo)", "Expected (7%/mo)", "Optimistic (12%/mo)"],
            "rows": milestones,
        },
        "chart": {
            "title": f"12-Month Revenue Trajectory ({currency})",
            "chart_type": "line",
            "labels": labels,
            "datasets": [
                {"label": "Conservative", "data": cons_rev, "borderColor": "#94a3b8", "tension": 0.35},
                {"label": "Expected", "data": exp_rev, "borderColor": "#3b82f6", "backgroundColor": "rgba(59,130,246,0.14)", "tension": 0.35, "fill": True},
                {"label": "Optimistic", "data": opt_rev, "borderColor": "#10b981", "tension": 0.35},
            ],
        },
    }


def _match_catalog_entry(query: str) -> Optional[Dict[str, Any]]:
    q = (query or "").lower()
    best = None
    best_hits = 0
    for c in _candidate_catalog():
        words = [w for w in (c["name"] + " " + c["category"]).lower().replace("&", " ").split() if len(w) >= 4]
        hits = sum(1 for w in words if w in q)
        if hits > best_hits:
            best_hits = hits
            best = c
    return best if best_hits >= 1 else None


def research_google_trends_tool(
    keywords: List[str],
    region: str = "IN",
    timeframe: str = "today 12-m",
) -> Dict[str, Any]:
    """Query permitted Google Trends & search-intent signals with explicit metric explanation."""
    geo = "IN" if "india" in (region or "IN").lower() or "bangalore" in (region or "").lower() or (region or "").upper() == "IN" else "US"
    trends_data = research_google_trends_comprehensive(keywords=keywords, geo=geo, timeframe=timeframe)
    profiles = trends_data["keyword_profiles"]

    rows = [
        [
            p["keyword"],
            ", ".join(t["title"] for t in p["tracked_trends_entities"][:2]) or "General search term",
            ", ".join(p["related_queries"][:3]) or "N/A",
            ", ".join(p["buyer_and_seasonal_queries"][:3]) or "N/A",
            p["news_coverage_count"],
        ]
        for p in profiles
    ]

    chart_payload = None
    if profiles:
        chart_payload = {
            "title": f"Observable Search Query & News Coverage Count ({geo})",
            "chart_type": "bar",
            "labels": [p["keyword"] for p in profiles],
            "datasets": [
                {
                    "label": "Related Search Queries",
                    "data": [p["related_query_count"] for p in profiles],
                    "backgroundColor": "#3b82f6",
                },
                {
                    "label": "Recent News Mentions",
                    "data": [p["news_coverage_count"] for p in profiles],
                    "backgroundColor": "#10b981",
                },
            ],
        }

    return {
        "facts": {
            "keywords": trends_data["keywords"],
            "region": geo,
            "timeframe": timeframe,
            "retrieved_at": trends_data["retrieved_at"],
            "live_status": trends_data["live_status"],
            "metric_explanation": trends_data["metric_explanation"],
            "source_access_status": trends_data["source_access_status"],
            "keyword_profiles": profiles,
            "daily_trending_topics": trends_data["daily_trending_topics"][:6],
        },
        "citations": trends_data["citations"],
        "table": {
            "title": f"Google Trends & Live Search Signals ({geo})",
            "columns": ["Keyword", "Tracked Entities", "Related Queries", "Buyer / Seasonal Queries", "News Mentions"],
            "rows": rows,
        },
        "chart": chart_payload,
    }


def generate_product_research_report(
    product_name: str,
    region: str = "India",
) -> Dict[str, Any]:
    """Generate a full 11-section transparent Product Research Report combining live external sources and benchmarks."""
    clean_prod = (product_name or "Insulated Water Bottles").strip()
    geo = "IN" if "india" in region.lower() or "bangalore" in region.lower() else "US"

    market_res = run_external_market_research(query=f"{clean_prod} market demand price India", region=geo, include_trends=True)
    trends_res = research_google_trends_comprehensive(keywords=[clean_prod], geo=geo)
    matched = _match_catalog_entry(clean_prod)
    profile = trends_res["keyword_profiles"][0] if trends_res["keyword_profiles"] else {}

    seen_urls = set()
    citations: List[Dict[str, Any]] = []
    for c in market_res.get("citations", []) + trends_res.get("citations", []):
        u = c.get("url")
        if u and u not in seen_urls:
            seen_urls.add(u)
            citations.append(c)

    if matched:
        score_obj = compute_opportunity_score(*matched["scores"])
        card = {
            "name": matched["name"],
            "category": matched["category"],
            "opportunity_score": score_obj["opportunity_score"],
            "confidence": score_obj["confidence"],
            "estimated_demand": matched["estimated_demand"],
            "competition": matched["competition"],
            "wholesale_price_range": matched["wholesale_range"],
            "selling_price_range": matched["selling_range"],
            "margin_potential": f"~{matched['margin_pct']:.0f}% gross margin (estimate)",
            "investment_required": f"₹{matched['min_budget_inr']:,}+ initial batch",
            "sourcing_difficulty": matched["sourcing_difficulty"],
            "risk_level": matched["risk"],
            "market_evidence": f"Live market feed ({market_res['live_status']}) + {len(citations)} cited external source(s).",
            "score_breakdown": score_obj["breakdown"],
            "target_customers": matched.get("target_customers"),
            "advantages": matched.get("advantages", []),
            "disadvantages": matched.get("disadvantages", []),
            "trend_signal": ", ".join(profile.get("related_queries", [])[:3]) or "Search queries tracked",
        }
        category = matched["category"]
        price_info = f"Indicative benchmark: Wholesale {matched['wholesale_range']} -> Retail {matched['selling_range']} (~{matched['margin_pct']:.0f}% gross margin estimate)."
        competition = matched["competition"]
        target_customers = matched.get("target_customers", "Wholesale B2B & urban D2C buyers")
        risks = matched["risk"]
        opportunity = f"Opportunity Score {score_obj['opportunity_score']}/100 ({score_obj['confidence']} confidence); {matched['sourcing_difficulty']}."
    else:
        card = None
        category = "General Wholesale / Market Product"
        price_info = (
            "Live Amazon India / Flipkart / Google Shopping price feeds require official partner APIs; "
            "no unverified wholesale INR price quote is fabricated."
        )
        competition = "Moderate-to-High (verify top marketplace listings before fixing SKU specs)"
        target_customers = f"Urban D2C shoppers and regional B2B resellers in {region}"
        risks = "Unverified unit landed cost, marketplace commission/return fees, and supplier MOQ terms"
        opportunity = "Validate exact GST factory quotes on IndiaMART/TradeIndia and run a small test batch before scaling."

    related_q = ", ".join(profile.get("related_queries", [])[:5]) or "None returned"
    buyer_q = ", ".join(profile.get("buyer_and_seasonal_queries", [])[:4]) or "None returned"
    report_rows = [
        ["Product Name", clean_prod],
        ["Product Category", category],
        ["Market Overview", market_res.get("reference_summary") or f"Evaluated across live India market news ({len(market_res.get('news_articles', []))} articles) and search queries."],
        ["Demand Evidence", f"{len(market_res.get('news_articles', []))} recent articles; Search Suggest signals: {related_q}"],
        ["Search Trend Evidence", f"Buyer/seasonal queries: {buyer_q} | {trends_res['metric_explanation']}"],
        ["Competition", competition],
        ["Available Price Information", price_info],
        ["Target Customers", target_customers],
        ["Business Opportunity", opportunity],
        ["Risks", risks],
        ["Sources Count", f"{len(citations)} cited public source(s) retrieved at {market_res['retrieved_at']}"],
    ]

    return {
        "facts": {
            "product_name": matched["name"] if matched else clean_prod,
            "category": category,
            "region": region,
            "retrieved_at": market_res["retrieved_at"],
            "live_research_status": market_res["live_status"],
            "related_queries": profile.get("related_queries", []),
            "buyer_queries": profile.get("buyer_and_seasonal_queries", []),
            "trends_explore_status": trends_res["source_access_status"].get("google_trends_explore_timeseries"),
            "metric_explanation": trends_res["metric_explanation"],
            "report_sections": dict(report_rows),
            "fact_vs_estimate_note": "News articles, search suggestions, and PIB feeds are retrieved live; wholesale/selling bands and demand projections are indicative estimates unless noted from internal DB.",
        },
        "product_cards": [card] if card else [],
        "citations": citations[:10],
        "table": {
            "title": f"Product Research Report — {clean_prod}",
            "columns": ["Report Section", "Verified Evidence & Benchmark Summary"],
            "rows": report_rows,
        },
    }


def compare_market_products(
    products: List[str],
    region: str = "India",
) -> Dict[str, Any]:
    """Compare 2 to 4 external products or categories on demand, competition, price estimates, investment, pros and cons."""
    clean_items = [" ".join(str(x).strip().split())[:60] for x in (products or []) if str(x).strip()][:4]
    if len(clean_items) < 2:
        clean_items = ["Vacuum-Insulated Stainless Steel Bottles (1L)", "Cold-Pressed Organic Millets & Staples Combo"]

    geo = "IN" if "india" in region.lower() or "bangalore" in region.lower() else "US"
    trends_res = research_google_trends_comprehensive(keywords=clean_items, geo=geo)
    profile_map = {p["keyword"].lower(): p for p in trends_res.get("keyword_profiles", [])}

    rows = []
    cards: List[Dict[str, Any]] = []
    chart_labels = []
    chart_scores = []

    for item in clean_items:
        matched = _match_catalog_entry(item)
        prof = profile_map.get(item.lower(), {})
        q_cnt = prof.get("related_query_count", 0)
        n_cnt = prof.get("news_coverage_count", 0)

        if matched:
            sc = compute_opportunity_score(*matched["scores"])
            score_val = sc["opportunity_score"]
            conf = sc["confidence"]
            demand_txt = matched["estimated_demand"]
            comp_txt = matched["competition"]
            price_txt = f"{matched['wholesale_range']} -> {matched['selling_range']} (~{matched['margin_pct']:.0f}% margin)"
            inv_txt = f"₹{matched['min_budget_inr']:,}+"
            pros_txt = "; ".join(matched.get("advantages", [])[:2])
            cons_txt = "; ".join(matched.get("disadvantages", [matched["risk"]])[:2])
            cards.append({
                "name": matched["name"],
                "category": matched["category"],
                "opportunity_score": score_val,
                "confidence": conf,
                "estimated_demand": demand_txt,
                "competition": comp_txt,
                "wholesale_price_range": matched["wholesale_range"],
                "selling_price_range": matched["selling_range"],
                "margin_potential": f"~{matched['margin_pct']:.0f}% gross margin (estimate)",
                "investment_required": f"₹{matched['min_budget_inr']:,}+ initial batch",
                "sourcing_difficulty": matched["sourcing_difficulty"],
                "risk_level": matched["risk"],
                "market_evidence": f"Live search queries found: {q_cnt} | Recent news coverage: {n_cnt}",
                "score_breakdown": sc["breakdown"],
                "target_customers": matched.get("target_customers"),
                "advantages": matched.get("advantages", []),
                "disadvantages": matched.get("disadvantages", []),
                "trend_signal": ", ".join(prof.get("related_queries", [])[:2]) or "Tracked",
            })
        else:
            score_val = round(min(82.0, 55.0 + q_cnt * 2.0 + n_cnt * 2.5), 1)
            conf = "Medium" if q_cnt >= 4 else "Low"
            demand_txt = f"{q_cnt} live related search queries & {n_cnt} recent news items"
            comp_txt = "Requires marketplace audit (Amazon.in / Flipkart)"
            price_txt = "Not verified (request B2B supplier quotes)"
            inv_txt = "Depends on supplier MOQ"
            pros_txt = "Live search interest observed" if q_cnt else "Emerging niche"
            cons_txt = "Missing verified wholesale/selling price benchmark"

        chart_labels.append(matched["name"] if matched else item)
        chart_scores.append(score_val)
        rows.append([
            matched["name"] if matched else item,
            f"{score_val}/100 ({conf})",
            demand_txt,
            comp_txt,
            price_txt,
            inv_txt,
            pros_txt,
            cons_txt,
        ])

    return {
        "facts": {
            "compared_items": clean_items,
            "region": region,
            "retrieved_at": trends_res["retrieved_at"],
            "live_status": trends_res["live_status"],
            "metric_explanation": trends_res["metric_explanation"],
            "fact_vs_estimate_note": "Search query breadth and news counts are live observations; prices, investments, and opportunity scores for benchmarked items are indicative estimates.",
        },
        "product_cards": cards,
        "citations": trends_res.get("citations", []),
        "table": {
            "title": f"Product & Category Comparison ({region})",
            "columns": [
                "Product / Category",
                "Opportunity Score",
                "Demand Assessment",
                "Competition",
                "Est. Price & Margin",
                "Investment Req.",
                "Advantages",
                "Disadvantages / Risks",
            ],
            "rows": rows,
        },
        "chart": {
            "title": f"Compared Opportunity & Signal Scores ({region})",
            "chart_type": "bar",
            "labels": chart_labels,
            "datasets": [
                {
                    "label": "Score (0-100)",
                    "data": chart_scores,
                    "backgroundColor": ["#3b82f6", "#10b981", "#8b5cf6", "#f59e0b"][: len(chart_labels)],
                }
            ],
        },
    }


def compare_wholesale_suppliers(
    db: Session,
    product_query: str = "",
    suppliers_data: Optional[List[Dict[str, Any]]] = None,
    region: str = "India",
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Compare retrieved wholesale suppliers on price, MOQ, location, availability, shipping, reputation, and suitability."""
    citations: List[Dict[str, Any]] = []
    cards: List[Dict[str, Any]] = list(suppliers_data or [])
    clean_q = (product_query or "").strip()

    if not cards and clean_q:
        sup_res = research_suppliers_and_sourcing(
            db,
            product_query=clean_q,
            region=region,
            workspace_id=workspace_id,
        )
        cards = sup_res.get("supplier_cards", [])
        citations = sup_res.get("citations", [])

    if not cards:
        return {
            "facts": {
                "product_query": clean_q or "wholesale products",
                "suppliers_compared": 0,
                "live_status": "no_results",
                "note": "No live suppliers were available to compare for this query. Search for suppliers on a specific product first or verify B2B directory reachability.",
            },
            "supplier_cards": [],
            "citations": citations,
        }

    compared = cards[:6]
    rows = []
    priced_labels = []
    priced_vals = []

    for s in compared:
        ver_str = s.get("verification_status", "")
        moq_str = str(s.get("moq", "Not listed"))
        moq_nums = [int(n) for n in re.findall(r"\b(\d+)\b", moq_str)]
        moq_val = moq_nums[0] if moq_nums else None

        if "Verified" in ver_str or "Internal" in ver_str:
            suitability = (
                "Strong for starter test batch (low MOQ)" if (moq_val and moq_val <= 100)
                else "Well suited for structured wholesale PO (verify GST & sample)"
            )
        else:
            suitability = "Verify GSTIN, factory registration, and paid sample before ordering"

        rows.append([
            s.get("supplier_name", "Supplier"),
            s.get("listed_price", "Ask supplier"),
            moq_str,
            s.get("location", "India"),
            s.get("availability", "Listed catalog item"),
            s.get("shipping_info", "Direct dispatch / Ex-works"),
            s.get("reputation_indicators") or ver_str,
            suitability,
        ])
        p_num = s.get("price_numeric")
        if isinstance(p_num, (int, float)) and p_num > 0:
            priced_labels.append(str(s.get("supplier_name", "Supplier"))[:24])
            priced_vals.append(float(p_num))

        if s.get("source_url") and str(s["source_url"]).startswith("http"):
            citations.append({
                "title": f"{s.get('supplier_name')} — {s.get('product', clean_q)[:65]}",
                "source_name": s.get("source_name", "B2B Directory"),
                "url": s["source_url"],
                "findings": f"Price: {s.get('listed_price')} | MOQ: {moq_str} | Location: {s.get('location')}",
                "published_at": None,
                "retrieved_at": s.get("retrieved_at") or date.today().isoformat(),
                "geographic_coverage": s.get("location"),
                "data_period": "Live Supplier Comparison",
            })

    dedup_cits = []
    seen_u = set()
    for c in citations:
        if c["url"] not in seen_u:
            seen_u.add(c["url"])
            dedup_cits.append(c)

    chart_payload = (
        {
            "title": "Supplier Entry Listed Price Comparison",
            "chart_type": "bar",
            "labels": priced_labels,
            "datasets": [
                {
                    "label": "Listed Min Price",
                    "data": priced_vals,
                    "backgroundColor": "#10b981",
                }
            ],
        }
        if len(priced_vals) >= 2
        else None
    )

    return {
        "facts": {
            "product_query": clean_q or (compared[0].get("product") if compared else "Wholesale Product"),
            "suppliers_compared": len(compared),
            "comparison_rows": rows,
            "note": "Comparison built strictly from retrieved supplier listings and internal DB records; missing MOQs or prices are shown as reported.",
        },
        "supplier_cards": compared,
        "citations": dedup_cits[:8],
        "table": {
            "title": f"Wholesale Supplier Comparison ({len(compared)} Suppliers)",
            "columns": [
                "Supplier",
                "Listed Price",
                "MOQ",
                "Location",
                "Availability",
                "Shipping Info",
                "Reputation / Verification",
                "Business Suitability",
            ],
            "rows": rows,
        },
        "chart": chart_payload,
    }


def compare_product_profitability_tool(
    db: Session,
    products: List[str],
    investment_amount: float = 100000.0,
    currency: str = "INR",
    workspace_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Compare profitability, gross/net profit, margin, break-even, and ROI between 2+ products."""
    return compare_profitability_engine(
        db=db,
        products=products,
        catalog=_candidate_catalog(),
        investment_amount=float(investment_amount or 100000.0),
        currency=currency,
        workspace_id=workspace_id,
    )
