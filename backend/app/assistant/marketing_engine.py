from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


ALL_MARKETING_CHANNELS = [
    "Instagram",
    "Facebook",
    "YouTube",
    "WhatsApp Business",
    "Google Ads",
    "SEO",
    "Email marketing",
    "Influencer marketing",
]


def _classify_product_archetype(product_name: str) -> str:
    pl = (product_name or "").lower()
    if any(k in pl for k in ["packaging", "mailer", "pouch", "carton", "wholesale", "rice 25", "sugar 50", "dal", "flour 50", "salt 50", "lentil", "chickpea", "palm oil", "cooking oil"]):
        return "b2b_wholesale"
    if any(k in pl for k in ["millet", "organic", "coffee", "tea", "spice", "honey", "hamper", "dry fruit"]):
        return "health_food_wellness"
    if any(k in pl for k in ["shirt", "tee", "apparel", "clothing", "sleeve", "hat", "wear", "rainwear"]):
        return "apparel_lifestyle"
    if any(k in pl for k in ["fan", "solar", "light", "cleaning", "microfiber", "foldable", "bottle", "flask", "copper", "brass", "gulal", "clay"]):
        return "visual_consumer"
    return "visual_consumer"


def _select_channels_and_budget(
    product_name: str,
    archetype: str,
    budget_inr: float,
    region: str,
    channel_focus: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """
    Recommend ONLY relevant channels from the 8 standard channels based on product type,
    budget tier (₹5k/₹10k/₹25k/₹50k+), and explicit channel focus.
    """
    focus_clean = (channel_focus or "").strip().lower()
    low_budget = budget_inr <= 12000

    if focus_clean == "instagram":
        selected_specs = [
            ("Instagram", 0.65, f"Primary Reels, carousel demos & click-to-DM/profile ads showcasing {product_name}"),
            ("Influencer marketing", 0.20, "Micro-creator product seeding (barter + small boost) for authentic UGC Reels"),
            ("WhatsApp Business", 0.15, "Convert Instagram DM/bio leads with quick-reply catalog & UPI payment links"),
        ]
    elif archetype == "b2b_wholesale":
        if low_budget:
            selected_specs = [
                ("WhatsApp Business", 0.45, f"Direct catalog broadcasts & repeat order follow-ups to {region} B2B buyers & kiranas"),
                ("Google Ads", 0.35, f"Exact-match high-intent search ads for '{product_name} wholesale {region}'"),
                ("SEO", 0.20, "Optimize Google Business Profile, IndiaMART keywords & GST wholesale landing page"),
            ]
        else:
            selected_specs = [
                ("WhatsApp Business", 0.30, "Segmented B2B dealer broadcast lists, MOQ tier sheets & reorder reminders"),
                ("Google Ads", 0.35, f"High-intent search campaigns capturing bulk & commercial buyers in {region}"),
                ("Email marketing", 0.20, "Automated B2B sample-request follow-ups, monthly price slabs & GST invoice trust"),
                ("SEO", 0.15, "Long-term B2B product category pages & regional distributor search visibility"),
            ]
    elif archetype == "health_food_wellness":
        if low_budget:
            selected_specs = [
                ("Instagram", 0.45, "Nutrition/preparation Reels & benefit carousels targeting health-conscious households"),
                ("WhatsApp Business", 0.35, "Repeat refill reminders & family-pack broadcast offers"),
                ("SEO", 0.20, "Recipe/benefit blog posts & Google Business visibility in local metro pin codes"),
            ]
        else:
            selected_specs = [
                ("Instagram", 0.30, "Short-form recipe/unboxing Reels & retargeting ads"),
                ("Influencer marketing", 0.25, "Regional nutritionists, home chefs & fitness micro-creators (10k–80k followers)"),
                ("YouTube", 0.20, "YouTube Shorts + detailed taste/purity review collaborations"),
                ("WhatsApp Business", 0.15, "21-day subscription/refill nudges for high repeat LTV"),
                ("Email marketing", 0.10, "Welcome nutrition guide & monthly combo restock emails"),
            ]
    elif archetype == "apparel_lifestyle":
        if low_budget:
            selected_specs = [
                ("Instagram", 0.55, "Fabric-feel, fit & styling Reels + creator collab posts"),
                ("WhatsApp Business", 0.25, "Direct DM-to-WhatsApp size confirmation & festive combo broadcasts"),
                ("Influencer marketing", 0.20, "College & lifestyle micro-creator barter/UGC seeding"),
            ]
        else:
            selected_specs = [
                ("Instagram", 0.35, "Lookbook Reels, dynamic catalog carousel ads & Story polls"),
                ("Influencer marketing", 0.25, "Streetwear/apparel creators for try-on hauls in metro hubs"),
                ("Facebook", 0.20, "Lookalike & dynamic cart-abandonment retargeting ads"),
                ("YouTube", 0.10, "YouTube Shorts styling transitions & fabric durability tests"),
                ("WhatsApp Business", 0.10, "Back-in-stock size alerts & multi-pack upsells"),
            ]
    else:  # visual_consumer / seasonal_utility
        if low_budget:
            selected_specs = [
                ("Instagram", 0.50, f"High-contrast problem/solution demo Reels highlighting {product_name} USP"),
                ("WhatsApp Business", 0.30, "Fast order closing, Cash-on-Delivery confirmation & local group sharing"),
                ("Google Ads", 0.20, "High-intent branded/problem search ads only on proven keywords"),
            ]
        else:
            selected_specs = [
                ("Instagram", 0.30, "Product-in-action Reels & benefit-driven carousel campaigns"),
                ("YouTube", 0.20, "YouTube Shorts stress/durability demos + comparison search videos"),
                ("Google Ads", 0.20, f"High-intent Google Search & Shopping capture for '{product_name}'"),
                ("Influencer marketing", 0.15, "Niche gadget/lifestyle micro-creators with affiliate discount codes"),
                ("Facebook", 0.15, "Broad audience testing & 7-day engagement retargeting"),
            ]

    selected_names = {s[0] for s in selected_specs}
    allocated: List[Dict[str, Any]] = []
    running_sum = 0.0
    for idx, (ch_name, share, role) in enumerate(selected_specs):
        amt = round(budget_inr - running_sum, 2) if idx == len(selected_specs) - 1 else round(budget_inr * share, 2)
        running_sum += amt
        allocated.append({
            "channel": ch_name,
            "share_pct": round(share * 100, 1),
            "budget_inr": amt,
            "role": role,
        })

    deferred_reasons = {
        "Instagram": "Lower ROI for industrial/bulk staple B2B buying vs direct search and WhatsApp.",
        "Facebook": "Deferred at micro-budget or B2B focus to avoid spreading ad auction spend too thin.",
        "YouTube": "Requires stronger video production spend; prioritize once core Reels/search creatives validate.",
        "WhatsApp Business": "Included indirectly for lead closing; primary focus placed on top-of-funnel acquisition.",
        "Google Ads": "High CPC auction cost can exhaust budgets under ₹10k rapidly unless strictly long-tail.",
        "SEO": "Important long-term organic asset, deferred in paid budget split toward faster initial validation.",
        "Email marketing": "Requires an existing opted-in customer list first; activate once initial 100+ buyers are acquired.",
        "Influencer marketing": "Deferred for utilitarian bulk B2B items where procurement buyers evaluate price/MOQ over lifestyle creators.",
    }
    not_prioritized = [
        {"channel": ch, "reason": deferred_reasons[ch]}
        for ch in ALL_MARKETING_CHANNELS
        if ch not in selected_names
    ]
    return allocated, not_prioritized


def build_marketing_strategy_report(
    product_name: str,
    region: str = "India",
    budget_inr: Optional[float] = None,
    channel_focus: Optional[str] = None,
    is_total_capital: bool = False,
) -> Dict[str, Any]:
    """
    Phase 8 AI Product Marketing Strategy Engine.
    Supports ₹5k/₹10k/₹25k/₹50k/custom budgets, selective 8-channel mix, positioning/USP,
    pricing & differentiation strategy, 30-day calendar, creatives, KPIs, and risks.
    """
    prod = (product_name or "Selected Wholesale Product").strip()
    region_clean = (region or "India").strip()

    if budget_inr is not None and float(budget_inr) > 0:
        mkt_budget = round(float(budget_inr) * 0.20, 2) if is_total_capital else round(float(budget_inr), 2)
    else:
        mkt_budget = 25000.0

    archetype = _classify_product_archetype(prod)
    channels_alloc, not_prioritized = _select_channels_and_budget(
        product_name=prod,
        archetype=archetype,
        budget_inr=mkt_budget,
        region=region_clean,
        channel_focus=channel_focus,
    )

    # Audience, Personas, Positioning & Differentiation
    if archetype == "b2b_wholesale":
        target_audience = f"Kirana stores, cloud kitchens, D2C merchants, institutional buyers, and regional wholesalers in {region_clean}."
        personas = [
            f"Procurement Manager / Owner (SME, {region_clean}): prioritizes GST invoicing, consistent carton quality, and reliable 3–5 day dispatch.",
            "E-Commerce & Cloud-Kitchen Operator: needs standardized sizing, moisture/damage protection, and predictable monthly reorder slabs.",
        ]
        usp = f"Consistent factory-grade quality, transparent GST bulk pricing tiers, and low starter MOQ for {prod}."
        positioning = f"Position {prod} as the reliable, margin-friendly wholesale partner that eliminates quality inconsistency and stockout delays."
        pricing_strategy = "3-tier slab pricing: Trial MOQ Pack (list price), Growth Carton Pack (6–8% off), Repeat Monthly Contract (12% off + priority dispatch)."
        differentiator = "Offer paid sample kits, clear spec sheets, and faster regional fulfillment than anonymous marketplace traders."
    elif archetype == "health_food_wellness":
        target_audience = f"Health-conscious urban families, working professionals, fitness enthusiasts, and specialty grocers in {region_clean}."
        personas = [
            f"Urban Wellness Household (28–45 yrs, {region_clean}): checks ingredient purity, certifications, and clean sealed packaging.",
            "Fitness & Busy Professional: buys convenient ready-to-use packs and subscribes for monthly refills.",
        ]
        usp = f"Clean-label, lab/FSSAI-backed quality with convenient daily-use packaging for {prod}."
        positioning = f"Position {prod} as an honest, everyday wellness upgrade bridging artisanal purity and modern convenience."
        pricing_strategy = "Penetration Trial Pack + Value 2-Pack / Monthly Family Refill Bundle (15% lower per-unit price to lift AOV and cover shipping)."
        differentiator = "Publish origin/testing transparency and nutrition usage recipes on every pack via QR/WhatsApp."
    elif archetype == "apparel_lifestyle":
        target_audience = f"Young professionals, college commuters, online shoppers, and boutique retailers in {region_clean}."
        personas = [
            "Style-Conscious Metro Commuter (20–34 yrs): wants breathable, durable daily wear that washes well without shrinking.",
            "Value Bundle Shopper: converts strongly on 'Buy 2 / Pack of 3' multi-color combo discounts.",
        ]
        usp = f"All-day breathable comfort, pre-shrunk durability, and curated multi-pack value for {prod}."
        positioning = f"Position {prod} as smart everyday functional style built for Indian weather and daily movement."
        pricing_strategy = "Anchor single SKU price high enough for margin, drive 60%+ volume via 2-pack / 3-pack combos + free shipping threshold."
        differentiator = "Highlight GSM/fabric spec honesty, true-to-size fit chart, and stress-free size exchange."
    else:
        target_audience = f"Daily commuters, urban households, corporate gifting teams, and online shoppers in {region_clean}."
        personas = [
            f"Daily Utility Buyer (22–40 yrs, {region_clean}): actively searches for durable upgrades over flimsy cheap alternatives.",
            "Gifting & Festive Bulk Coordinator: seeks attractive box packaging and custom branding for team/family orders.",
        ]
        usp = f"Noticeably sturdier build, practical daily ergonomics, and reliable warranty/QC backing on {prod}."
        positioning = f"Position {prod} in the accessible 'smart quality' sweet spot — better finish than unbranded cheap listings, fairer price than legacy brands."
        pricing_strategy = "Charm retail pricing (₹X99), 2-unit Gift/Family Combo discount (10–12% off), and B2B corporate slab above 25 units."
        differentiator = "Solve the top 1-star marketplace complaint (durability/leaks/packaging) right in the hero image & Reel."

    # 30-Day Content & Execution Calendar (Days 1-30)
    calendar_30d = [
        ["Days 1–3", "Foundation & Creative Shoot", f"Lock USP, shoot 5 short vertical Reels + 8 clean product/feature photos, configure {channels_alloc[0]['channel']} & WhatsApp catalog."],
        ["Days 4–7", "Soft Launch & Social Proof", f"Publish brand positioning carousel, collect first 10 real buyer/beta testimonials, launch micro-budget A/B test creatives."],
        ["Days 8–12", "Pain-Point Reels & Comparison", f"Post 'Cheap vs. Quality' durability demo Reel + customer problem-solution short video; target high-intent queries."],
        ["Days 13–17", "Creator Seeding & Testimonials", "Distribute creator sample kits / affiliate codes; remix top-performing creator clip into retargeting ad."],
        ["Days 18–22", "Bundle & Festive/B2B Push", "Launch Combo/2-Pack Launch Offer + WhatsApp Business broadcast to warm leads and regional bulk buyers."],
        ["Days 23–26", "Retargeting & Objection Handling", "Run FAQ/unboxing creatives answering durability, warranty & delivery concerns for website/DM visitors."],
        ["Days 27–30", "Review, Scale & Repeat Loops", "Audit channel CAC/CTR, pause bottom 50% creatives, trigger Day-30 WhatsApp feedback & repeat discount code."],
    ]

    post_ideas = [
        f"Carousel: '5 Checks Before Buying {prod}' (educational checklist establishing trust without hard-selling).",
        f"Before/After Customer Utility Post showing how {prod} solves a real daily annoyance.",
        f"Behind-the-Scenes Quality Inspection & Packaging Post (highlight batch QC / certifications).",
    ]
    reel_ideas = [
        f"Hook (0–3s): 'Don't waste money on cheap {prod} until you test this...' -> side-by-side durability/feature test.",
        f"Unboxing + 15-Second Day-in-the-Life Demo in {region_clean} commute/home setting.",
        "Customer Review Reaction / Packing Orders ASMR Reel building social trust.",
    ]
    ad_concepts = [
        f"Problem-Agitate-Solve Video Ad: Highlight #1 buyer frustration with low-grade {prod}, reveal your tested solution + launch bundle.",
        "Comparison Static Ad: Checkmark matrix comparing warranty, material quality & bundle price vs typical marketplace sellers.",
        "Retargeting Offer Ad: Limited-time combo savings + verified buyer rating snippet for warm profile visitors.",
    ]
    promo_offers = [
        "Combo Saver: 'Buy 2 / Family Pack & Save 12% + Free Shipping'",
        "First-Order Launch Perk: Complimentary gift/accessory sample or ₹50 instant UPI prepaid bonus",
        "B2B Bulk Slab: Extra 8–12% off on 20+ units with GST tax invoice",
    ]
    engagement_strategy = (
        "Reply to every comment/DM within 30 minutes via saved WhatsApp/Instagram quick replies, attach a QR/WhatsApp card inside every parcel "
        "inviting unboxing feedback for a 10% repeat order coupon, and send a Day-21 refill/cross-sell check-in."
    )

    kpis_to_track = [
        "Click-Through Rate (CTR) & Hook Retention (3-second video hold rate)",
        "Cost Per Click (CPC) / Cost Per Lead (DM or WhatsApp inquiry)",
        "Landing Page / WhatsApp Conversion Rate & Average Order Value (AOV)",
        "Blended Customer Acquisition Cost (CAC) vs. Contribution Margin per unit",
        "30-Day Repeat Purchase / B2B Reorder Rate",
    ]
    risks = [
        "Budget fragmentation across too many paid platforms before creative-market fit is validated.",
        "Ad fatigue after 10–14 days if fresh UGC/Reel hooks are not rotated.",
        "High Cash-on-Delivery (RTO) return rates on social ads unless confirmed via WhatsApp OTP/nudge.",
        "Planned spend allocation does NOT guarantee impressions, clicks, ROAS, or revenue; real auction CPC/CPM fluctuates by season and competition.",
    ]

    channel_rows = [
        [c["channel"], f"{c['share_pct']:.0f}%", f"₹{c['budget_inr']:,.0f}", c["role"]]
        for c in channels_alloc
    ]

    kpi_cards = [
        {"label": "Planned Marketing Spend", "value": f"₹{mkt_budget:,.0f}", "tone": "blue"},
        {"label": "Selected Channels", "value": f"{len(channels_alloc)} of 8", "tone": "violet"},
        {"label": "Top Channel Share", "value": f"{channels_alloc[0]['channel']} ({channels_alloc[0]['share_pct']:.0f}%)", "tone": "emerald"},
        {"label": "Campaign Horizon", "value": "30 Days", "tone": "amber"},
    ]

    return {
        "facts": {
            "product": prod,
            "region": region_clean,
            "product_archetype": archetype,
            "assumed_marketing_budget_inr": mkt_budget,
            "budget_note": "Planned budget allocation only — NOT a guarantee of ad reach, clicks, or ROAS.",
            "target_audience": target_audience,
            "target_personas": personas,
            "positioning_statement": positioning,
            "usp": usp,
            "pricing_strategy": pricing_strategy,
            "competitor_differentiation": differentiator,
            "customer_acquisition_strategy": f"Combine short-form trust creatives on {channels_alloc[0]['channel']} with fast closing and repeat bundles on WhatsApp/direct slabs.",
            "recommended_channels": channels_alloc,
            "channels_not_prioritized": not_prioritized,
            "channels": channel_rows,
            "content_calendar": calendar_30d,
            "social_post_ideas": post_ideas,
            "reel_ideas": reel_ideas,
            "ad_concepts": ad_concepts,
            "promotional_offers": promo_offers,
            "engagement_strategy": engagement_strategy,
            "kpis_to_track": kpis_to_track,
            "risks": risks,
        },
        "kpis": kpi_cards,
        "tables": [
            {
                "title": f"Recommended Channel & Budget Split — {prod} (₹{mkt_budget:,.0f})",
                "columns": ["Selected Channel", "Budget Share", "Planned Spend (INR)", "Strategic Role"],
                "rows": channel_rows,
            },
            {
                "title": f"30-Day Marketing & Content Calendar — {prod}",
                "columns": ["Days", "Campaign Phase", "Actionable Content & Execution"],
                "rows": calendar_30d,
            },
        ],
        "table": {
            "title": f"Recommended Channel & Budget Split — {prod} (₹{mkt_budget:,.0f})",
            "columns": ["Selected Channel", "Budget Share", "Planned Spend (INR)", "Strategic Role"],
            "rows": channel_rows,
        },
        "chart": {
            "title": f"Planned Marketing Budget Allocation (₹{mkt_budget:,.0f})",
            "chart_type": "doughnut",
            "labels": [c["channel"] for c in channels_alloc],
            "datasets": [
                {
                    "label": "Planned Spend (INR)",
                    "data": [c["budget_inr"] for c in channels_alloc],
                    "backgroundColor": ["#3b82f6", "#8b5cf6", "#10b981", "#f59e0b", "#06b6d4"][: len(channels_alloc)],
                }
            ],
        },
    }
