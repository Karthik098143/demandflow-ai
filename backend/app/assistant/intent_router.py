from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.assistant.tools import execute_tool
from app.models.business import Product, Supplier, User


def extract_product_from_text(
    db: Session,
    text: str,
    workspace_id: Optional[int] = None,
) -> Optional[str]:
    """Match an internal DemandFlow product name, SKU, or dynamic keyword from user text."""
    lowered = text.lower()
    prod_q = db.query(Product).filter(Product.is_active == True)
    if workspace_id is not None:
        prod_q = prod_q.filter(Product.workspace_id == workspace_id)
    products = prod_q.all()
    if not products:
        return None

    full_matches = [p for p in products if p.name.lower() in lowered or p.sku.lower() in lowered]
    if full_matches:
        full_matches.sort(key=lambda p: len(p.name), reverse=True)
        return full_matches[0].name

    active_names = {p.name for p in products}
    keyword_map = [
        ("basmati", "Basmati Rice 10 KG"),
        ("palm oil", "Palm Oil 20L"),
        ("cooking oil", "Cooking Oil 15L"),
        ("red lentils", "Red Lentils 25 KG"),
        ("toor dal", "Toor Dal 30 KG"),
        ("wheat", "Wheat Flour 50 KG"),
        ("flour", "Wheat Flour 50 KG"),
        ("chickpea", "Chickpeas 25 KG"),
        ("coffee", "Roasted Coffee Beans 10 KG"),
        ("tea", "Assam Bulk Tea 10 KG"),
        ("salt", "Refined Salt 50 KG"),
        ("rice", "Rice 25 KG"),
        ("sugar", "Sugar 50 KG"),
        ("oil", "Cooking Oil 15L"),
        ("dal", "Toor Dal 30 KG"),
        ("lentil", "Red Lentils 25 KG"),
    ]
    for kw, prod_name in keyword_map:
        if prod_name in active_names and re.search(rf"\b{re.escape(kw)}s?\b", lowered):
            return prod_name

    stopwords = {
        "what", "which", "with", "that", "this", "from", "have", "about", "stock",
        "price", "sales", "demand", "forecast", "predict", "next", "days", "month",
        "week", "product", "products", "market", "india", "summer", "winter",
    }
    tokens = [t for t in re.findall(r"[a-z0-9]{3,}", lowered) if t not in stopwords and not t.isdigit()]
    for tok in tokens:
        for p in products:
            name_words = re.findall(r"[a-z0-9]+", p.name.lower())
            if tok in name_words:
                return p.name

    return None


def extract_supplier_from_text(
    db: Session,
    text: str,
    workspace_id: Optional[int] = None,
) -> Optional[str]:
    lowered = text.lower()
    sup_q = db.query(Supplier)
    if workspace_id is not None:
        sup_q = sup_q.filter(Supplier.workspace_id == workspace_id)
    suppliers = sup_q.all()
    for sup in suppliers:
        if sup.name.lower() in lowered:
            return sup.name
        first_word = sup.name.split()[0].lower()
        if len(first_word) >= 4 and re.search(rf"\b{re.escape(first_word)}\b", lowered):
            return sup.name
    return None


def extract_inr_budget(text: str) -> Optional[float]:
    """Parse INR amounts such as '₹2 lakh', '2 lakh', '₹1.5 lakh', '₹50,000', or '1 crore'."""
    lowered = text.lower().replace(",", "")
    lakh_match = re.search(r"₹?\s*(\d+(?:\.\d+)?)\s*lakhs?", lowered)
    if lakh_match:
        return float(lakh_match.group(1)) * 100000.0
    cr_match = re.search(r"₹?\s*(\d+(?:\.\d+)?)\s*crores?", lowered)
    if cr_match:
        return float(cr_match.group(1)) * 10000000.0
    inr_match = re.search(r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)", lowered)
    if inr_match:
        return float(inr_match.group(1))
    return None


def extract_region(text: str, default: str = "India") -> str:
    lowered = text.lower()
    region_aliases = [
        ("karnataka", "Karnataka"),
        ("bengaluru", "Bengaluru"),
        ("bangalore", "Bangalore"),
        ("mysuru", "Karnataka"),
        ("mysore", "Karnataka"),
        ("maharashtra", "Maharashtra"),
        ("tamil nadu", "Tamil Nadu"),
        ("kerala", "Kerala"),
        ("telangana", "Telangana"),
        ("gujarat", "Gujarat"),
        ("rajasthan", "Rajasthan"),
        ("mumbai", "Maharashtra"),
        ("pune", "Maharashtra"),
        ("chennai", "Tamil Nadu"),
        ("kochi", "Kerala"),
        ("hyderabad", "Telangana"),
        ("delhi", "Delhi"),
        ("kolkata", "Kolkata"),
        ("ahmedabad", "Ahmedabad"),
        ("jaipur", "Jaipur"),
        ("india", "India"),
        ("usa", "US"),
        ("us", "US"),
    ]
    for token, canonical in region_aliases:
        if re.search(rf"\b{re.escape(token)}\b", lowered):
            return canonical
    return default


def extract_season(text: str) -> Optional[str]:
    lowered = text.lower()
    events_and_seasons = [
        "ganesh chaturthi", "ganesha", "makar sankranti", "new year", "school reopening",
        "diwali", "deepavali", "holi", "eid", "christmas", "pongal", "sankranti",
        "ugadi", "onam", "dasara", "navratri", "summer", "monsoon", "rainy",
        "winter", "wedding", "school", "festival",
    ]
    for s in events_and_seasons:
        if re.search(rf"\b{re.escape(s)}\b", lowered):
            return s
    return None


def extract_horizon_days(text: str, default: int = 30) -> int:
    lowered = text.lower()
    match = re.search(r"\b(\d{1,3})\s*[- ]?\s*days?\b", lowered)
    if match:
        return max(1, min(int(match.group(1)), 365))
    month_num = re.search(r"\b(\d{1,2})\s*[- ]?\s*months?\b", lowered)
    if month_num:
        return max(30, min(int(month_num.group(1)) * 30, 365))
    word_months = {
        "three": 90,
        "six": 180,
        "twelve": 365,
        "two": 60,
    }
    for word, val in word_months.items():
        if re.search(rf"\b{word}\s+months?\b", lowered):
            return val
    if "next quarter" in lowered or "3-month" in lowered:
        return 90
    if "next year" in lowered or "1 year" in lowered or "12-month" in lowered:
        return 365
    word_numbers = {"seven": 7, "fifteen": 15, "thirty": 30, "fourteen": 14}
    for word, val in word_numbers.items():
        if re.search(rf"\b{word}\s+days?\b", lowered):
            return val
    if "next week" in lowered or "weekly" in lowered:
        return 7
    if "next month" in lowered or "monthly" in lowered:
        return 30
    return default


def resolve_market_topic_from_context(
    message: str,
    recent_messages: List[Dict[str, str]],
    structured_context: Optional[Dict[str, Any]] = None,
) -> str:
    """Resolve ordinal/pronoun follow-up references like 'the second product' or 'how can I market it?'."""
    lowered = message.lower()

    ordinal_idx = None
    if "second" in lowered or "2nd" in lowered:
        ordinal_idx = 1
    elif "first" in lowered or "1st" in lowered:
        ordinal_idx = 0
    elif "third" in lowered or "3rd" in lowered:
        ordinal_idx = 2
    elif "fourth" in lowered or "4th" in lowered:
        ordinal_idx = 3
    elif "fifth" in lowered or "5th" in lowered:
        ordinal_idx = 4

    if ordinal_idx is None:
        explicit_patterns = [
            r"(?:suppliers?|manufacturers?|market|marketing plan|growth|business plan|competitors?|demand)\s+(?:for|of|on)\s+([a-z0-9\s\-]{3,45})",
        ]
        for pat in explicit_patterns:
            m = re.search(pat, lowered)
            if m:
                candidate = re.split(r"\b(?:and\s+calculate|to\s+calculate|if\s+i\s+purchase|if\s+i\s+invest|with\s+₹)\b", m.group(1))[0].strip(" .?!,")
                skip_candidates = {
                    "it", "this", "that", "this product", "that product", "their products",
                    "these manufacturers", "these suppliers", "my selected product",
                    "the best one", "best one", "these products", "the winner",
                    "the second product", "the first product", "the third product",
                    "the fourth product", "the fifth product", "this product and",
                }
                if len(candidate) >= 3 and candidate not in skip_candidates and not any(
                    ord_w in candidate for ord_w in ["first", "second", "third", "fourth", "fifth", "1st", "2nd", "3rd", "4th", "5th"]
                ):
                    return candidate

    # 1. Prefer persisted structured conversation context (exact product cards from prior turns)
    if structured_context:
        last_prods = structured_context.get("last_products") or []
        if ordinal_idx is not None and ordinal_idx < len(last_prods):
            name = last_prods[ordinal_idx].get("name")
            if name:
                return name
        selected = structured_context.get("selected_product")
        if selected and selected.get("name"):
            return selected["name"]
        if last_prods and last_prods[0].get("name"):
            return last_prods[0]["name"]

    # 2. Fall back to scanning recent assistant messages
    for msg in reversed(recent_messages):
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content", "")
        # Extract numbered/bold product titles from assistant reply
        found_items = re.findall(r"\*\*([A-Z][^*\n]{3,65})\*\*", content)
        filtered = [
            item for item in found_items
            if not any(skip in item.lower() for skip in ["verified", "live", "demandflow", "opportunity", "score", "budget", "margin", "revenue", "conservative", "expected", "optimistic"])
        ]
        if filtered:
            if ordinal_idx is not None and ordinal_idx < len(filtered):
                return filtered[ordinal_idx]
            return filtered[0]

    for kw in ["insulated water bottles", "organic products", "organic millets", "mini fans", "bamboo packaging", "cold-brew coffee"]:
        if kw.split()[0] in lowered:
            return kw

    return "Vacuum-Insulated Stainless Steel Bottles (1L)"


def resolve_context_product(
    db: Session,
    message: str,
    recent_messages: List[Dict[str, str]],
    workspace_id: Optional[int] = None,
) -> Optional[str]:
    """Extract internal DB product from the current message, or fall back to recent conversation messages."""
    found = extract_product_from_text(db, message, workspace_id=workspace_id)
    if found:
        return found

    followup_cues = ["next month", "next week", "that product", "it", "same product", "7 days", "15 days", "30 days", "why is", "forecast", "margin", "stock"]
    lowered = message.lower()
    if any(cue in lowered for cue in followup_cues):
        for msg in reversed(recent_messages):
            candidate = extract_product_from_text(db, msg.get("content", ""), workspace_id=workspace_id)
            if candidate:
                return candidate
    return None


def route_and_execute_fallback(
    db: Session,
    user: User,
    message: str,
    recent_messages: List[Dict[str, str]],
    on_progress: Optional[Callable[[str], None]] = None,
    structured_context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, Dict[str, Any]]:
    """
    Universal Multi-Tool Orchestrator Fallback.
    Selects and combines internal DB/ML tools + live external research + financial/sourcing/marketing/growth tools.
    """
    from app.assistant.gemini_client import stage_label_for_tool

    if on_progress:
        on_progress("Understanding question...")

    lowered = message.lower().strip()
    today = date.today()
    ws_id = user.workspace_id
    explicit_db_product = extract_product_from_text(db, message, workspace_id=ws_id)
    product_name = resolve_context_product(db, message, recent_messages, workspace_id=ws_id)
    supplier_name = extract_supplier_from_text(db, message, workspace_id=ws_id)
    horizon = extract_horizon_days(message, default=30)
    inr_budget = extract_inr_budget(message)
    region = extract_region(message, default="India")
    season = extract_season(message)

    tables: List[Dict[str, Any]] = []
    charts: List[Dict[str, Any]] = []
    citations: List[Dict[str, Any]] = []
    product_cards: List[Dict[str, Any]] = []
    competitor_cards: List[Dict[str, Any]] = []
    supplier_cards: List[Dict[str, Any]] = []
    kpis: List[Dict[str, Any]] = []
    action_links: List[Dict[str, Any]] = []
    redirect_to: Optional[str] = None
    sources: List[str] = []
    seen_cits = set()
    seen_action_urls = set()

    def _run(tool_name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        nonlocal kpis, redirect_to
        if on_progress:
            on_progress(stage_label_for_tool(tool_name))
        res = execute_tool(db, user, tool_name, args or {})
        sources.append(tool_name)
        if res.get("tables"):
            tables.extend(res["tables"])
        elif res.get("table"):
            tables.append(res["table"])
        if res.get("kpis"):
            kpis = list(res["kpis"])
        if res.get("charts"):
            charts.extend(res["charts"])
        elif res.get("chart"):
            charts.append(res["chart"])
        if res.get("product_cards"):
            product_cards.extend(res["product_cards"])
        if res.get("competitor_cards"):
            competitor_cards.extend(res["competitor_cards"])
        if res.get("supplier_cards"):
            supplier_cards.extend(res["supplier_cards"])
        for al in res.get("action_links", []):
            au = al.get("url")
            if au and au not in seen_action_urls:
                seen_action_urls.add(au)
                action_links.append(al)
        if res.get("redirect_to"):
            redirect_to = res["redirect_to"]
        for c in res.get("citations", []):
            u = c.get("url")
            if u and u not in seen_cits:
                seen_cits.add(u)
                citations.append(c)
        return res

    def _bundle() -> Dict[str, Any]:
        return {
            "tables": tables,
            "charts": charts,
            "citations": citations,
            "product_cards": product_cards,
            "competitor_cards": competitor_cards,
            "supplier_cards": supplier_cards,
            "kpis": kpis,
            "action_links": action_links,
            "redirect_to": redirect_to,
            "sources": sources,
        }

    # === U0. IN-APP NAVIGATION / REDIRECT ===
    nav_triggers = [
        "redirect me to", "redirect to", "take me to", "go to", "navigate to",
        "open the ", "open my ", "switch to ", "where can i add product", "where do i add product",
    ]
    nav_page_map = [
        ("products", ["products page", "product page", "products & tracking", "products and tracking", "add product", "add a product", "catalog page", "tracking page", "products"]),
        ("inventory", ["inventory page", "restocking page", "stock page", "inventory", "restocking"]),
        ("sales", ["sales page", "sales ledger", "invoices page", "orders page", "sales"]),
        ("forecasting", ["forecasting page", "forecast page", "ml forecasting", "forecasting"]),
        ("dashboard", ["dashboard", "overview page", "home page", "main page", "overview"]),
    ]
    wants_nav_only = (
        any(t in lowered for t in nav_triggers)
        or re.match(r"^(open|redirect|go|navigate)\s+(to\s+)?(dashboard|overview|products|inventory|sales|forecasting)(\s+page)?[.!?]*$", lowered) is not None
    )
    if wants_nav_only and not any(k in lowered for k in ["trending", "supplier", "profit", "calculate", "forecast demand", "analyze my"]):
        chosen_page = None
        for page_key, kws in nav_page_map:
            if any(k in lowered for k in kws):
                chosen_page = page_key
                break
        if chosen_page:
            auto_go = any(k in lowered for k in ["redirect", "take me", "go to", "navigate", "open ", "switch to"])
            nav = _run("navigate_to_page", {"page": chosen_page, "auto_redirect": auto_go})
            nf = nav["facts"]
            verb = "Redirecting you now to" if auto_go else "You can access this section here:"
            reply = (
                f"### {nf['title']}\n\n"
                f"{verb} **[{nf['title']}]({nf['path']})**\n\n"
                f"- **What you can do there:** {nf['description']}"
            )
            return "navigation_redirect", reply, _bundle()

    # === UNIVERSAL COMPOSITE & EXTERNAL BUSINESS INTELLIGENCE DOMAINS ===

    # U1. Complete Business Plan (multi-tool orchestration)
    if "business plan" in lowered:
        topic = resolve_market_topic_from_context(message, recent_messages, structured_context)
        budget = inr_budget or 200000.0
        opp = _run("discover_product_opportunities", {"topic": topic, "region": region, "season": season, "budget_inr": budget, "limit": 3})
        sup = _run("research_suppliers_and_sourcing", {"product_query": topic, "region": region})
        fin = _run("calculate_investment_and_financials", {"investment_amount": budget, "currency": "INR", "product_name": topic})
        mkt = _run("generate_marketing_strategy", {"product_name": topic, "region": region, "budget_inr": budget, "is_total_capital": True})
        gro = _run("predict_growth_scenarios", {"product_name": topic, "horizon_months": 12, "currency": "INR"})

        ff = fin["facts"]
        reply = (
            f"### Complete Business Plan — {topic} ({region})\n\n"
            f"**1. Market & Opportunity Evidence**\n"
            f"- Live external feed status: `{opp['facts']['live_research_status']}` ({len(citations)} source citations attached).\n"
            f"- Evaluated top opportunities using weighted Opportunity Scoring.\n\n"
            f"**2. Sourcing & Supply Chain**\n"
            f"- Verified B2B channels & MOQ checklist compiled ({sup['facts']['live_research_status']} web sourcing check).\n\n"
            f"**3. Financial & ROI Model (₹{budget:,.0f} Capital)**\n"
            f"- **Initial Batch:** {ff['units_purchased']:,} units | **Projected Revenue:** ₹{ff['projected_gross_revenue']:,.0f} | **Est. Net Profit:** ₹{ff['projected_net_profit']:,.0f} (**{ff['roi_pct']}% ROI**, break-even at {ff['break_even_units']:,} units).\n\n"
            f"**4. Go-to-Market & 12-Month Growth**\n"
            f"- Marketing budget allocated at ₹{mkt['facts']['assumed_marketing_budget_inr']:,.0f} across Instagram/Reels, WhatsApp B2B, marketplaces, and local SEO.\n"
            f"- 3/6/12-month Conservative/Expected/Optimistic scenario projections generated below."
        )
        return "business_plan", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # U2B. Google Trends & Live Search Interest Signals
    if any(k in lowered for k in ["google trends", "search interest", "related queries", "rising queries", "trending searches", "search pattern"]):
        target_kw = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        if "compare" in lowered and " and " in lowered:
            parts = [p.strip(" .?!,") for p in re.split(r"\band\b|\bvs\b|,", lowered.split("compare", 1)[1]) if p.strip(" .?!,")]
            kws = parts[:3] or [target_kw]
        else:
            cleaned_q = re.sub(r"\b(google trends|search interest|related queries|rising queries|for|of|in india|check|show)\b", " ", lowered)
            cleaned_q = " ".join(cleaned_q.split()).strip(" .?!,")
            kws = [cleaned_q] if len(cleaned_q) >= 3 else [target_kw]
        res = _run("research_google_trends", {"keywords": kws, "region": "IN" if region.lower() in {"india", "bangalore"} else region})
        f = res["facts"]
        reply = (
            f"### Google Trends & Search Intent Analysis ({f['region']})\n\n"
            f"- **Analyzed Keywords:** {', '.join(f['keywords'])}\n"
            f"- **Live Research Status:** `{f['live_status']}` (retrieved {f['retrieved_at']})\n"
            f"- **Important Interpretation:** {f['metric_explanation']}\n"
            f"- **Trends Explore Timeseries Access:** `{f['source_access_status'].get('google_trends_explore_timeseries')}`"
        )
        return "google_trends", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # U3B. Wholesale Supplier Comparison (including multi-turn 'Compare these manufacturers')
    if ("compare" in lowered or "suitability" in lowered) and (
        any(k in lowered for k in ["supplier", "suppliers", "manufacturer", "manufacturers"])
        or (
            any(k in lowered for k in ["these", "those"])
            and bool((structured_context or {}).get("last_suppliers"))
            and not any(k in lowered for k in ["product", "products", "marketing", "strategy", "profitability"])
        )
    ):
        from app.assistant.market_intelligence import compare_wholesale_suppliers
        prev_sups = (structured_context or {}).get("last_suppliers") or []
        target = resolve_market_topic_from_context(message, recent_messages, structured_context)
        if prev_sups and any(w in lowered for w in ["these", "those", "above", "retrieved", "them"]):
            if on_progress:
                on_progress("Comparing wholesale suppliers...")
            res = compare_wholesale_suppliers(db, product_query=target, suppliers_data=prev_sups, region=region)
            sources.append("compare_wholesale_suppliers")
            if res.get("table"):
                tables.append(res["table"])
            if res.get("chart"):
                charts.append(res["chart"])
            if res.get("supplier_cards"):
                supplier_cards.extend(res["supplier_cards"])
            for c in res.get("citations", []):
                u = c.get("url")
                if u and u not in seen_cits:
                    seen_cits.add(u)
                    citations.append(c)
        else:
            res = _run("compare_wholesale_suppliers", {"product_query": target, "region": region})
        f = res["facts"]
        reply = (
            f"### Wholesale Supplier & Manufacturer Comparison ({f['suppliers_compared']} Suppliers)\n\n"
            f"Compared retrieved suppliers for **{f['product_query']}** across listed price, MOQ, location, availability, shipping info, public verification/reputation, and business suitability.\n\n"
            f"*{f['note']}*"
        )
        return "supplier_comparison", reply, _bundle()

    # U7. Competitor Research (prices, features, feedback, advantages, market gaps)
    if any(k in lowered for k in ["competitor", "competitors", "market gap", "market gaps", "saturation", "market share", "differentiation", "advantages of their"]):
        target = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        res = _run("research_competitors_and_market", {"product_or_category": target, "region": region})
        f = res["facts"]
        gaps = "\n".join(f"- {g}" for g in f.get("market_gaps", []))
        ps = f.get("price_summary_inr", {})
        price_line = (
            f"- **Observed Live Price Band ({region}):** ₹{ps['min']:,.0f} – ₹{ps['max']:,.0f} (avg ₹{ps['avg']:,.0f})\n"
            if ps.get("min") and ps.get("max")
            else "- **Observed Live Price Band:** Refer to competitor listings below (live prices shown where available).\n"
        )
        reply = (
            f"### Live Competitor & Market Gap Analysis — {f['topic']} ({region})\n\n"
            f"- **Live Competitor Listings Retrieved:** {f.get('competitors_found', 0)} (`{f.get('live_competitor_status')}`)\n"
            f"{price_line}\n"
            f"**Identified Market Gaps & Differentiation Opportunities:**\n{gaps}\n\n"
            f"*{f.get('transparency_note', '')}*"
        )
        return "competitor_research", reply, _bundle()

    # U5A. Compare Profitability Between Two Products
    if "compare" in lowered and "profitability" in lowered and "business" not in lowered:
        raw_p = re.sub(r"(?i)^.*?\bprofitability\b(?:\s+between|\s+of|\s+for)?", "", message).strip()
        raw_p = re.sub(r"(?i)\b(two products|products)\b", "", raw_p).strip()
        items = [x.strip(" .?!,|:") for x in re.split(r",|\band\b|\bvs\.?\b|\bversus\b", raw_p, flags=re.IGNORECASE) if len(x.strip(" .?!,|:")) >= 3][:4]
        if len(items) < 2:
            items = ["Vacuum-Insulated Stainless Steel Bottles (1L)", "Breathable Bamboo-Cotton Men's & Women's Casual T-Shirts"]
        budget = inr_budget or 100000.0
        res = _run("compare_product_profitability", {"products": items, "investment_amount": budget, "currency": "INR"})
        f = res["facts"]
        reply = (
            f"### Profitability & ROI Comparison (₹{budget:,.0f} Capital)\n\n"
            f"- **Top ROI Performer:** **{f.get('winner_by_roi') or items[0]}**\n"
            f"- Calculated deterministically using validated revenue, cost, margin, break-even, and ROI formulas across identical capital allocation."
        )
        return "profitability_comparison", reply, _bundle()

    # U2A. Composite: Compare these products + Financial Profitability + Marketing Strategy for the Best One
    if "compare" in lowered and any(k in lowered for k in ["marketing", "strategy", "promote"]) and not any(k in lowered for k in ["this month", "last month", "actual"]):
        ctx_products = [p.get("name") for p in ((structured_context or {}).get("last_products") or []) if p.get("name")]
        if len(ctx_products) >= 2 and any(w in lowered for w in ["these", "those", "them", "above"]):
            items = ctx_products[:4]
        else:
            raw_comp = re.sub(r"(?i)^.*?\bcompare\b", "", message).strip()
            raw_comp = re.sub(r"(?i)\band\s+create\b.*$", "", raw_comp).strip()
            items = [x.strip(" .?!,|:") for x in re.split(r",|\band\b|\bvs\.?\b|\bversus\b", raw_comp, flags=re.IGNORECASE) if len(x.strip(" .?!,|:")) >= 3 and "these product" not in x.lower()][:4]
            if len(items) < 2:
                items = ctx_products[:4] if len(ctx_products) >= 2 else ["Vacuum-Insulated Stainless Steel Bottles (1L)", "Diwali LED Decorative Lights & Smart Diyas"]
        budget = inr_budget or 100000.0
        comp_res = _run("compare_market_products", {"products": items, "region": region})
        prof_res = _run("compare_product_profitability", {"products": items, "investment_amount": budget, "currency": "INR"})
        winner = prof_res.get("facts", {}).get("winner_by_roi") or items[0]
        mkt_res = _run("generate_marketing_strategy", {"product_name": winner, "region": region, "budget_inr": budget, "is_total_capital": True})
        mf = mkt_res["facts"]
        pf = prof_res["facts"]
        reply = (
            f"### Product Comparison, Profitability & Marketing Plan ({region})\n\n"
            f"- **Compared Products:** {', '.join(items)}\n"
            f"- **Top ROI Winner (₹{budget:,.0f} Capital):** **{winner}**\n"
            f"- **Go-To-Market Budget (15% Capital):** ₹{mf['assumed_marketing_budget_inr']:,.0f} prioritized across {', '.join(c['channel'] for c in mf['recommended_channels'])}\n"
            f"- **Positioning for {winner}:** {mf['positioning_statement']}\n\n"
            f"*{comp_res['facts'].get('fact_vs_estimate_note', '')}*"
        )
        return "compare_profit_and_market", reply, _bundle()

    # U2C. Side-by-Side External Product / Category Comparison
    if ("compare" in lowered or " vs " in lowered or " versus " in lowered) and not any(k in lowered for k in ["this month", "last month", "month", "actual", "forecast", "predicted", "business opportunit", "competitor", "supplier", "manufacturer"]):
        all_prods = db.query(Product).filter(Product.workspace_id == ws_id, Product.is_active == True).all()
        matched_internal: List[str] = []
        for p in all_prods:
            first_tok = p.name.split()[0].lower()
            if p.name.lower() in lowered or (len(first_tok) >= 3 and re.search(rf"\b{re.escape(first_tok)}\b", lowered)):
                if p.name not in matched_internal:
                    matched_internal.append(p.name)
        if len(matched_internal) < 2:
            ctx_products = [p.get("name") for p in ((structured_context or {}).get("last_products") or []) if p.get("name")]
            if len(ctx_products) >= 2 and any(w in lowered for w in ["these", "those", "them"]):
                items = ctx_products[:4]
            else:
                raw_comp = re.sub(r"(?i)^.*?\bcompare\b", "", message).strip() if "compare" in lowered else message
                raw_comp = re.sub(r"(?i)\b(two|three|product categories|categories|products|between|for profitability|on demand|and competition|in india|these)\b", "|", raw_comp)
                items = [x.strip(" .?!,|:") for x in re.split(r"\||,|\band\b|\bvs\.?\b|\bversus\b", raw_comp, flags=re.IGNORECASE) if len(x.strip(" .?!,|:")) >= 3][:4]
                if len(items) < 2:
                    items = ctx_products[:4] if len(ctx_products) >= 2 else ["Hydration & Lifestyle", "Organic Food & FMCG"]
            res = _run("compare_market_products", {"products": items, "region": region})
            f = res["facts"]
            reply = (
                f"### Side-by-Side Market Product & Category Comparison ({f['region']})\n\n"
                f"- **Compared Options:** {', '.join(f['compared_items'])}\n"
                f"- **Evidence & Transparency:** {f['fact_vs_estimate_note']}\n\n"
                f"Review the comparison table, score chart, product cards, and external sources below."
            )
            return "product_comparison", reply, _bundle()

    # U2D. Deep External Product Research Report
    if any(k in lowered for k in ["research report", "research ", "market overview", "product overview", "market research for"]) and not explicit_db_product and not any(k in lowered for k in ["trending", "suggest", "compare"]):
        cleaned = re.sub(r"^.*?\bresearch(?:\s+report)?(?:\s+for|\s+on|\s+about)?\s+", "", lowered).strip(" .?!,")
        target = cleaned if len(cleaned) >= 3 else resolve_market_topic_from_context(message, recent_messages, structured_context)
        res = _run("generate_product_research_report", {"product_name": target, "region": region})
        f = res["facts"]
        reply = (
            f"### Product Research Report — {f['product_name']} ({f['region']})\n\n"
            f"- **Category:** {f['category']}\n"
            f"- **Live External Status:** `{f['live_research_status']}` (retrieved {f['retrieved_at']})\n"
            f"- **Search Trend Transparency:** {f['metric_explanation']}\n"
            f"- **Facts vs. Estimates:** {f['fact_vs_estimate_note']}"
        )
        return "product_research_report", reply, _bundle()

    # U2E. Seasonal, Festival & State/City Regional Demand Opportunity Report (with optional Profitability Analysis)
    is_seasonal_or_festival = bool(
        (season or any(k in lowered for k in ["seasonal", "festive", "next summer", "rainy season", "school reopening", "wedding season"]))
        and not explicit_db_product
        and not any(k in lowered for k in ["trending", "supplier", "suppliers", "manufacturer", "competitor", "business plan", "under ₹", "under rs", "lakh"])
    )
    if is_seasonal_or_festival:
        res = _run("analyze_regional_seasonality", {"season": season, "region": region})
        f = res["facts"]
        reg_p = f["regional_profile"]
        cards = res.get("product_cards", [])
        picks = "\n".join(
            f"{idx + 1}. **{c['name']}** — Score **{c['opportunity_score']}/100** ({c['wholesale_price_range']} wholesale → {c['selling_price_range']} retail)"
            for idx, c in enumerate(cards)
        )
        profit_section = ""
        if any(k in lowered for k in ["calculate", "profit", "profitability", "roi", "invest"]):
            opp_res = _run("discover_product_opportunities", {"topic": f["upcoming_event_or_season"], "region": region, "season": season, "budget_inr": inr_budget, "limit": 3})
            cand_cards = opp_res.get("product_cards") or cards
            cand_names = [c["name"] for c in cand_cards[:3]] or ["Diwali LED Decorative Lights & Smart Diyas", "Eco-Friendly Festive Gift Hampers"]
            budget = inr_budget or 100000.0
            if len(cand_names) >= 2:
                prof_res = _run("compare_product_profitability", {"products": cand_names, "investment_amount": budget, "currency": "INR"})
                top_win = prof_res.get("facts", {}).get("winner_by_roi") or cand_names[0]
                profit_section = f"\n\n**Profitability Modeling (₹{budget:,.0f} Capital Benchmark):** Top ROI seasonal opportunity is **{top_win}** (see financial breakdown & comparison table below)."
            else:
                fin_res = _run("calculate_investment_and_financials", {"investment_amount": budget, "currency": "INR", "product_name": cand_names[0]})
                ff = fin_res["facts"]
                profit_section = f"\n\n**Profitability Modeling ({ff['product_name']}):** Est. Net Profit **₹{ff['net_profit']:,.2f}** ({ff['roi_pct']:.1f}% ROI, break-even {ff['break_even_units']:,} units)."

        reply = (
            f"### Seasonal & Regional Demand Intelligence — {f['upcoming_event_or_season']} ({f['region']})\n\n"
            f"- **Relevant Window:** {f['relevant_period']} *(Basis: {f['calendar_basis']})*\n"
            f"- **Recommended Preparation Period:** {f['preparation_period']}\n"
            f"- **Regional Profile ({reg_p['display_name']}):** {reg_p['regional_nuance']}\n\n"
            f"**Historical Observations vs. Upcoming Outlook:**\n"
            f"- **Historical Observation:** {f['historical_observations']}\n"
            f"- **Upcoming Forecast / Outlook:** {f['forecasts_and_upcoming_outlook']}\n\n"
            + (f"**Top Seasonal Opportunities:**\n{picks}{profit_section}\n\n" if picks else f"{profit_section}\n\n")
            + f"**Assumptions & Limitations:** {f['assumptions_and_limitations'][0]} {f['assumptions_and_limitations'][1]}"
        )
        return "seasonal_opportunity_report", reply, _bundle()

    # U2. Multi-intent: Trending / Seasonal / City / Budget / Low-Competition / Wholesale / Next-Year Opportunity Discovery
    is_discovery = any(k in lowered for k in [
        "trending", "trend", "suggest", "opportunit", "next summer", "monsoon", "festival",
        "wedding", "school", "bangalore", "india", "under ₹", "under rs", "lakh", "compare three business",
        "low competition", "growing demand", "online wholesale", "next year", "profitable products",
    ]) and not explicit_db_product

    if is_discovery and not any(k in lowered for k in ["my business", "low in stock", "reorder", "inventory value", "invest", "calculate profit", "calculate the profit", "start selling", "what products can i", "selling price", "how much capital", "break-even", "break even", "positioning", "instagram", "advertise"]):
        budget = inr_budget
        limit_num = 5 if ("five" in lowered or "clothing" in lowered or re.search(r"\b5\b", lowered)) else 3
        opp = _run("discover_product_opportunities", {"topic": message[:100], "region": region, "season": season, "budget_inr": budget, "limit": limit_num})
        if season:
            _run("analyze_regional_seasonality", {"season": season, "region": region})

        cards = opp["facts"]["evaluated_products"]
        names_bullets = "\n".join(
            f"{idx + 1}. **{c['name']}** — Score **{c['opportunity_score']}/100** ({c['confidence']} confidence) | Wholesale {c['wholesale_price_range']} → Retail {c['selling_price_range']} ({c['margin_potential']})"
            for idx, c in enumerate(cards)
        )
        extra_sections = ""
        if ("supplier" in lowered or ("profitable" in lowered and budget)) and cards:
            _run("research_suppliers_and_sourcing", {"product_query": cards[0]["name"], "region": region})
            extra_sections += f"\n\n**Supplier Sourcing:** Added B2B wholesale supplier channels & MOQ guidance for **{cards[0]['name']}**."
        if "marketing" in lowered and cards:
            _run("generate_marketing_strategy", {"product_name": cards[0]["name"], "region": region, "budget_inr": budget, "is_total_capital": True})
            extra_sections += f"\n\n**Marketing Plan:** Added channel allocation and launch plan for **{cards[0]['name']}**."
        if budget:
            _run("calculate_investment_and_financials", {"investment_amount": budget, "currency": "INR", "product_name": cards[0]["name"] if cards else "Top Pick"})

        trends_list = opp["facts"].get("trending_search_topics", [])
        trends_note = (
            f"\n\n**Live Search Signals ({region}):** " + ", ".join(t["topic"] for t in trends_list[:4])
            if trends_list else ""
        )
        reply = (
            f"### Market Opportunity & Product Discovery ({region})\n\n"
            f"Evaluated using live external research (`{opp['facts']['live_research_status']}`) and weighted Opportunity Scoring (`25% Demand + 20% Trend + 25% Margin + 15% Competition + 15% Sourcing`):\n\n"
            f"{names_bullets}{trends_note}{extra_sections}\n\n"
            f"*Note: Wholesale/selling prices and margin figures are indicative market estimates; external articles are cited below.*"
        )
        return "product_discovery", reply, _bundle()

    # U3. Suppliers / Manufacturers / Sourcing (+ optional Profitability Batch Calculation)
    if any(k in lowered for k in ["find supplier", "find wholesale", "find manufacturer", "manufacturers for", "suppliers for", "sourcing", "manufacturer", "moq", "where to buy", "wholesale supplier"]):
        target = resolve_market_topic_from_context(message, recent_messages, structured_context)
        res = _run("research_suppliers_and_sourcing", {"product_query": target, "region": region})
        f = res["facts"]
        db_sups = f.get("internal_db_suppliers", [])
        db_note = (
            "\n\n**Verified Internal DemandFlow Suppliers:**\n" + "\n".join(
                f"- **{s['supplier_name']}** ({s['location']}) — Lead time {s['lead_time_days']}d, Reliability {s['reliability_score']}%"
                for s in db_sups
            )
            if db_sups else ""
        )
        fin_note = ""
        qty_m = re.search(r"\b(\d{1,6})\s*units?\b", lowered)
        if qty_m or any(k in lowered for k in ["calculate", "profit", "roi", "invest"]):
            fin_args: Dict[str, Any] = {"currency": "INR", "product_name": target}
            if qty_m:
                fin_args["units_purchased"] = int(qty_m.group(1))
            if inr_budget:
                fin_args["investment_amount"] = inr_budget
            fin_res = _run("calculate_investment_and_financials", fin_args)
            ff = fin_res["facts"]
            be_txt = f"{ff['break_even_units']:,} units" if ff["break_even_units"] is not None else "N/A"
            fin_note = (
                f"\n\n**Batch Profitability Model ({ff['units_purchased']:,} Units of {ff['product_name']}):**\n"
                f"- **Capital Required:** ₹{ff['capital_required']:,.2f} | **Revenue:** ₹{ff['revenue']:,.2f}\n"
                f"- **Net Profit:** **₹{ff['net_profit']:,.2f}** (**{ff['net_margin_pct']:.1f}% margin** | **{ff['roi_pct']:.1f}% ROI** | Break-even: **{be_txt}**)"
            )
        reply = (
            f"### Supplier & Sourcing Intelligence — {target}\n\n"
            f"- **Live B2B Directory Status (ExportersIndia):** `{f.get('live_directory_status')}` (**{f.get('suppliers_found', 0)}** suppliers retrieved)\n"
            f"- **Portal Transparency:** IndiaMART / TradeIndia (direct search links attached), Alibaba (protected), Udaan (login-required).{db_note}{fin_note}\n\n"
            f"*{f.get('note', '')}*"
        )
        return "supplier_sourcing", reply, _bundle()

    # U4. AI Product Marketing Strategy Engine
    is_marketing = any(k in lowered for k in [
        "market it", "how do i market", "market this", "marketing", "promote", "advertise",
        "content calendar", "marketing calendar", "30-day marketing", "30 day marketing", "30-day content", "seo", "social media",
        "instagram", "influencer", "target customer", "target audience", "customer persona",
        "positioning", "unique selling", "increase product sales", "boost product sales", "increase sales",
    ]) and not any(k in lowered for k in ["analyze my business sales", "total sales", "compare this month", "predict", "forecast", "demand for"])
    if is_marketing:
        target = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        ch_focus = "Instagram" if "instagram" in lowered else None
        res = _run(
            "generate_marketing_strategy",
            {
                "product_name": target,
                "region": region,
                "budget_inr": inr_budget,
                "channel_focus": ch_focus,
                "is_total_capital": False,
            },
        )
        f = res["facts"]
        top_channels = ", ".join(f"{c['channel']} ({int(c['share_pct'])}%)" for c in f["recommended_channels"][:3])
        deferred = ", ".join(d["channel"] for d in f["channels_not_prioritized"][:2])
        reply = (
            f"### Marketing Plan — {f['product']} ({region})\n\n"
            f"- **Target Audience:** {f['target_audience']}\n"
            f"- **USP & Positioning:** {f['usp']}\n"
            f"- **Prioritized Channels (₹{f['assumed_marketing_budget_inr']:,.0f}):** {top_channels}"
            + (f" *(Deferred: {deferred})*" if deferred else "")
            + f"\n- **30-Day Execution & Offer:** {f['content_calendar'][0][2]} | {f['promotional_offers'][0]}\n"
            f"- **Note:** {f['budget_note']} *(Full 30-day calendar & channel table below.)*"
        )
        return "marketing_strategy", reply, _bundle()

    # U5. Financial, Investment, Quantity Profit, Selling Price, Capital & Break-Even Engine
    if any(k in lowered for k in [
        "invest", "roi", "break-even", "break even", "calculate the profit", "calculate profit",
        "investment", "selling price", "how much capital", "capital required", "capital is required",
        "start selling", "what products can i",
    ]):
        target = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        qty_m = re.search(r"\b(\d{1,6})\s*units?\b", lowered)
        units_qty = int(qty_m.group(1)) if qty_m else None
        wants_opps = any(k in lowered for k in ["start selling", "what products can i", "what can i sell"])
        wants_price = "selling price" in lowered

        budget = inr_budget or (None if units_qty else 100000.0)
        tool_args: Dict[str, Any] = {
            "currency": "INR",
            "product_name": target if not wants_opps else "Selected Product",
            "recommend_opportunities": wants_opps,
        }
        if budget is not None:
            tool_args["investment_amount"] = budget
        if units_qty is not None:
            tool_args["units_purchased"] = units_qty
        if wants_price:
            tool_args["selling_unit_price"] = None

        res = _run("calculate_investment_and_financials", tool_args)
        f = res["facts"]
        be_str = f"{f['break_even_units']:,} units" if f["break_even_units"] is not None else "Unreachable"
        rp = f.get("recommended_prices", {})
        rec_cards = res.get("product_cards") or []
        cards_note = (
            f"\n- **Top Budget Fit:** **{rec_cards[0]['name']}** (Score {rec_cards[0]['opportunity_score']}/100)"
            if rec_cards
            else (f"\n- **Budget Note:** {f['budget_limitation_note']}" if f.get("budget_limitation_note") else "")
        )
        reply = (
            f"### Financial Summary — {f['product_name']}\n\n"
            f"- **Capital & Revenue:** **₹{f['total_budget']:,.2f}** budget → **₹{f['revenue']:,.2f}** revenue on **₹{f['total_cost']:,.2f}** expenses ({f['units_purchased']:,} units @ ₹{f['selling_unit_price']:,.2f})\n"
            f"- **Net Profit & ROI:** **₹{f['net_profit']:,.2f}** (**{f['net_margin_pct']:.1f}% margin** | **{f['roi_pct']:.1f}% ROI**)\n"
            f"- **Break-Even & Pricing:** **{be_str}** | 25% Margin ₹{rp.get('target_25pct_margin_price', 0):,.2f} | 35% Margin ₹{rp.get('target_35pct_margin_price', 0):,.2f}"
            f"{cards_note}\n"
            f"- *Assumption:* {f['assumptions'][0]}"
        )
        return "financial_analysis", reply, _bundle()

    # U6. Growth Estimation / 3-6-12 Month Scenarios
    if any(k in lowered for k in ["estimate the growth", "future growth", "growth of", "12-month", "6-month", "3-month"]):
        target = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        res = _run("predict_growth_scenarios", {"product_name": target, "horizon_months": 12, "currency": "INR"})
        f = res["facts"]
        assump = "\n".join(f"- {a}" for a in f["assumptions"])
        reply = (
            f"### Future Growth Scenarios — {f['product_name']}\n\n"
            f"- **Methodology:** {f['methodology']}\n"
            f"- **Starting Baseline:** {f['starting_monthly_units']} units/month\n\n"
            f"**Assumptions & Uncertainty:**\n{assump}"
        )
        return "growth_scenarios", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # U7 Duplicate removed (handled earlier before U2C)

    # === EXISTING INTERNAL DEMANDFLOW DB & ML INTELLIGENCE ===

    # 1. Restocking / Budget Simulation / Reorder / Purchase Planning
    budget_match = re.search(r"\$?\s*(\d{3,7}(?:,\d{3})*)", lowered)
    if ("budget" in lowered or "spend" in lowered or "simulate" in lowered) and any(k in lowered for k in ["restock", "reorder", "purchase", "buy", "order"]):
        budget_val = float(budget_match.group(1).replace(",", "")) if budget_match else None
        res = _run("simulate_restock_budget", {"budget_limit": budget_val})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        f = res["facts"]
        reply = (
            f"### Restock Budget Simulation\n\n"
            + (f"- **Budget Limit:** **₹{f['budget_limit']:,.2f}**\n" if f["budget_limit"] else "")
            + f"- **Allocated Purchase Cost:** **₹{f['allocated_cost']:,.2f}** covering **{f['covered_skus']} / {f['total_skus_needing_restock']}** SKUs needing restock\n"
            + (f"- **Remaining Budget:** **₹{f['remaining_budget']:,.2f}**\n" if f["budget_limit"] else "")
            + f"- **Full Unconstrained Restock Cost:** ₹{f['total_full_restock_cost']:,.2f}"
        )
        return "restock_budget", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    if any(k in lowered for k in ["reorder", "restock", "purchase plan", "what should i buy", "shortage", "purchase order", "replenish"]):
        wants_sales_bundle = any(k in lowered for k in ["sales", "analyze", "performance", "revenue", "forecast"])
        if wants_sales_bundle:
            ov = _run("get_business_overview")
            if "error" in ov:
                return "permission_error", ov["error"], _bundle()
        res = _run("get_restock_recommendations")
        if "error" in res:
            return "permission_error", res["error"], _bundle()
        if wants_sales_bundle:
            _run("get_demand_forecast", {"days": 30})
        facts = res["facts"]
        recs = facts.get("recommendations", [])
        sales_prefix = ""
        if wants_sales_bundle:
            ov_f = ov["facts"]
            sales_prefix = (
                f"**Sales Performance Snapshot:** **₹{ov_f['total_revenue']:,.2f}** total revenue "
                f"(**₹{ov_f['gross_profit']:,.2f}** gross profit, **{ov_f['gross_margin_pct']}%** margin) across {ov_f['total_orders']:,} orders; "
                f"this month is **₹{ov_f['this_month_revenue']:,.2f}** ({ov_f['month_over_month_growth_pct']:+.1f}% MoM).\n\n"
            )
        if not recs:
            reply = f"### Sales & Smart Restocking Intelligence\n\n{sales_prefix}All products currently have healthy stock coverage relative to 30-day ML demand forecasts and supplier lead times."
        else:
            critical = [r["product_name"] for r in recs if r["priority"] == "critical"]
            high = [r["product_name"] for r in recs if r["priority"] == "high"]
            reply = (
                f"### {'Sales Analysis & ' if wants_sales_bundle else ''}Smart Restocking Recommendations\n\n"
                f"{sales_prefix}"
                f"Based on actual warehouse stock levels, reorder thresholds, supplier lead times, and 30-day ML demand forecasts, "
                f"**{facts['count']} products** require restocking for a total estimated purchase cost of **₹{facts['total_estimated_purchase_cost']:,.2f}**.\n\n"
                f"- **Critical Priority ({len(critical)}):** {', '.join(critical) if critical else 'None'}\n"
                f"- **High Priority ({len(high)}):** {', '.join(high) if high else 'None'}\n\n"
                f"Review the dashboard metrics, forecast charts, and table below for exact order quantities, costs, and supplier details."
            )
        return "restock_recommendations", reply, _bundle()

    # 2. Out of stock
    if "out of stock" in lowered or "out-of-stock" in lowered or "zero stock" in lowered:
        res = _run("get_out_of_stock_products")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        items = res["facts"].get("items", [])
        reply = (
            "### Out-of-Stock Check\n\nGreat news — there are currently **0 out-of-stock products** in the warehouse."
            if not items
            else f"### Out-of-Stock Alert\n\nThere are **{len(items)} out-of-stock product(s)**: **{', '.join(i['name'] for i in items)}**. Immediate purchase orders are recommended."
        )
        return "out_of_stock", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 3. Low stock
    if any(k in lowered for k in ["low stock", "low in stock", "running low", "stock alert", "low inventory"]):
        res = _run("get_low_stock_products")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        items = res["facts"].get("items", [])
        if not items:
            reply = "### Low-Stock Check\n\nAll active products are currently above their configured reorder thresholds."
        else:
            bullets = "\n".join(
                f"- **{i['name']}**: {i['current_stock']} on hand vs threshold {i['reorder_threshold']} (**{i['status']}**, supplier: {i['supplier']})"
                for i in items
            )
            reply = f"### Low-Stock & Critical Inventory ({len(items)} Products)\n\n{bullets}"
        return "low_stock", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 4. Overstock / Reduce Inventory Expenses
    if any(k in lowered for k in ["overstock", "excess stock", "reduce overstock", "reduce inventory expenses", "inventory cost", "carrying cost"]):
        over = _run("get_overstocked_products")
        if "error" in over:
            return "permission_error", over["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        risk = _run("get_inventory_risk_matrix")
        items = over["facts"].get("items", [])
        total_excess = risk.get("facts", {}).get("total_excess_capital", 0.0) if "error" not in risk else 0.0
        bullets = "\n".join(
            f"- **{i['name']}**: {i['current_stock']} units (max {i['max_stock']}, excess capital **₹{i['tied_capital']:,.2f}**)"
            for i in items
        ) if items else "- No SKUs currently exceed max warehouse limits."
        reply = (
            f"### Reducing Inventory Expenses & Overstock\n\n"
            f"**Overstocked Capital Tied Up (₹{total_excess:,.2f}):**\n{bullets}\n\n"
            f"**Actionable Cost-Reduction Steps:**\n"
            f"1. **Freeze Reorders on Overstocked SKUs:** Pause purchasing until stock drops below reorder thresholds.\n"
            f"2. **Volume Clearance Bundles:** Offer 5-8% tiered wholesale discounts on slow-moving excess items.\n"
            f"3. **Align Reorder Cycles to ML Lead Times:** Order strictly based on 30-day ML demand + supplier lead-time safety buffer."
        )
        return "overstocked", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 4b. Inventory Risk Matrix
    if any(k in lowered for k in ["risk matrix", "days of cover", "stock cover", "stockout risk", "inventory risk"]):
        res = _run("get_inventory_risk_matrix")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        f = res["facts"]
        reply = (
            f"### Inventory Risk & Days-of-Cover Matrix\n\n"
            f"- **Critical Risk SKUs:** {f['critical_count']} | **High Risk SKUs:** {f['high_risk_count']}\n"
            f"- **Overstocked SKUs:** {f['overstock_risk_count']} (excess capital **₹{f['total_excess_capital']:,.2f}**)"
        )
        return "inventory_risk_matrix", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 4c. Compare multiple internal products
    if ("compare" in lowered or " vs " in lowered or "versus" in lowered) and not any(k in lowered for k in ["month", "actual", "predicted"]):
        all_prods = db.query(Product).filter(Product.workspace_id == ws_id, Product.is_active == True).all()
        matched_names: List[str] = []
        for p in all_prods:
            first_tok = p.name.split()[0].lower()
            if p.name.lower() in lowered or (len(first_tok) >= 3 and re.search(rf"\b{re.escape(first_tok)}\b", lowered)):
                if p.name not in matched_names:
                    matched_names.append(p.name)
        res = _run("compare_products", {"product_names": matched_names})
        if "error" in res:
            return "not_found", res["error"], {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        prods = res["facts"]["compared_products"]
        reply = f"### Product Comparison: {', '.join(p['name'] for p in prods)}\n\nComparing historical revenue, gross profit, margin %, stock cover, and 30-day ML demand forecasts."
        return "compare_products", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 4d. Profitability & Margin Analysis
    if any(k in lowered for k in ["profitability", "margin analysis", "highest margin", "profit margin", "most profitable"]):
        res = _run("get_profitability_and_margin_analysis")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        f = res["facts"]
        top_p = f["products"][0] if f["products"] else None
        reply = (
            f"### Profitability & Margin Analysis\n\n"
            f"- **Blended Gross Margin:** **{f['blended_margin_pct']}%** (**₹{f['total_gross_profit']:,.2f}** gross profit on **₹{f['total_revenue']:,.2f}** revenue)\n"
            + (f"- **Top Profit Contributor:** **{top_p['name']}** (**₹{top_p['gross_profit']:,.2f}**, {top_p['margin_pct']}% margin)" if top_p else "")
        )
        return "profitability_analysis", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 5. Inventory Value
    if any(k in lowered for k in ["inventory value", "valuation", "worth", "stock value", "capital tied"]):
        res = _run("get_inventory_value")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        f = res["facts"]
        reply = (
            f"### Inventory Valuation Summary\n\n"
            f"- **Total Units on Hand:** {f['total_units']:,}\n"
            f"- **Total Inventory Cost Value:** **₹{f['total_inventory_cost_value']:,.2f}**\n"
            f"- **Potential Wholesale Revenue Value:** **₹{f['total_potential_retail_value']:,.2f}**\n"
            f"- **Embedded Gross Margin:** **₹{f['potential_gross_margin']:,.2f}**"
        )
        return "inventory_value", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 6. Actual vs Predicted
    if any(k in lowered for k in ["actual vs", "actual versus", "accuracy", "backtest", "mae", "predicted vs"]):
        target_prod = product_name or "Rice 25 KG"
        res = _run("get_forecast_comparison", {"product_name": target_prod})
        if "error" in res:
            return "not_found", res["error"], {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        f = res["facts"]
        if f.get("sufficient_data") is False:
            return "forecast_comparison", f"### Forecast Comparison\n\n{f.get('message')}", {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        reply = (
            f"### Actual vs. Predicted Sales — {f['product_name']}\n\n"
            f"- **ML Model:** `{f['model_name']}`\n"
            f"- **Mean Absolute Error (MAE):** **{f['mae']} units/day**"
        )
        return "forecast_comparison", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 6b. Portfolio Demand Velocity: Declining / Slow-Moving / Fast-Moving Inventory
    if any(k in lowered for k in ["which products have declining", "declining demand", "slow-moving", "slow moving", "fast-moving", "fast moving"]) and not explicit_db_product:
        filt = "declining" if "declining" in lowered else ("slow_moving" if "slow" in lowered else ("fast_moving" if "fast" in lowered else None))
        res = _run("get_demand_trends_and_velocity", {"filter_trend": filt})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "kpis": [], "sources": sources}
        f = res["facts"]
        decl = f.get("declining_products", [])
        fast = f.get("fast_moving_inventory", [])
        slow = f.get("slow_moving_inventory", [])
        decl_str = ", ".join(f"{d['name']} ({d['trend_change_pct']:+.1f}%)" for d in decl[:5]) or "None currently showing >=5% decline"
        fast_str = ", ".join(x["name"] for x in fast[:4]) or "None"
        slow_str = ", ".join(x["name"] for x in slow[:4]) or "None"
        reply = (
            f"### Product Demand Trends & Inventory Velocity ({f['total_skus']} Active SKUs)\n\n"
            f"- **Declining Demand Products:** {decl_str}\n"
            f"- **Fast-Moving Inventory:** {fast_str}\n"
            f"- **Slow-Moving Inventory:** {slow_str}\n\n"
            f"*Evaluated across active warehouse SKUs using actual recent sales velocity and 30-day ML forecasts.*"
        )
        return "demand_velocity", reply, _bundle()

    # 7. Why demand increasing / declining / seasonal (single product or top product)
    if any(k in lowered for k in ["why is", "declining", "increasing", "seasonal", "seasonality", "demand trend", "peak day", "day of the week", "weekday"]):
        res = _run("get_seasonal_analysis", {"product_name": product_name})
        if "error" in res:
            return "not_found", res["error"], {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        f = res["facts"]
        if f.get("sufficient_data") is False:
            return "seasonal_analysis", f"### Demand Analysis\n\n{f.get('message')}", {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        reply = (
            f"### Demand & Seasonality Analysis — {f['product_name']}\n\n"
            f"- **Observed Trend:** **{f['trend_direction'].capitalize()}** ({f['trend_change_pct']:+.1f}% signal)\n"
            f"- **Recent 14-Day Avg:** {f['recent_avg_daily_actual']:.2f} units/day vs prior window {f['prior_avg_daily_actual']:.2f} units/day\n"
            f"- **Peak Wholesale Day:** {f['peak_weekday']} | **Lowest Day:** {f['lowest_weekday']}"
        )
        return "seasonal_analysis", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 8. Demand Forecasting
    if any(k in lowered for k in ["predict", "forecast", "demand for", "next 7", "next 15", "next 30", "next month", "next three months", "next 3 months", "next 6 months", "next six months", "next 12 months", "next week", "future demand"]):
        res = _run("get_demand_forecast", {"product_name": product_name, "days": horizon})
        if "error" in res:
            return "not_found", res["error"], _bundle()
        f = res["facts"]
        if f.get("sufficient_data") is False:
            return "demand_forecast", f"### Demand Forecast — {f.get('product_name')}\n\n{f.get('message')}", _bundle()
        lim_note = f"\n\n> **Data Sufficiency Note:** {f['horizon_limitation']}" if f.get("horizon_limitation") else ""
        if "forecasts" in f:
            top_line = ", ".join(f"{x['product_name']} ({x['predicted_demand']:,.0f})" for x in f["forecasts"][:3])
            model_used = f["forecasts"][0]["model"] if f["forecasts"] else "ML Forecaster"
            hist_d = f["forecasts"][0]["history_days"] if f["forecasts"] else "N/A"
            reply = (
                f"### {f['horizon_days']}-Day ML Demand Forecast (Top Products)\n\n"
                f"- **ML Model:** `{model_used}` (trained on {hist_d} days of sales history)\n"
                f"- **Top Projected Volumes ({f['horizon_days']} days):** **{top_line}**{lim_note}"
            )
        else:
            reply = (
                f"### {f['horizon_days']}-Day ML Demand Forecast — {f['product_name']}\n\n"
                f"- **Model:** `{f['model_name']}` ({f.get('history_days', 'N/A')} days of history)\n"
                f"- **Predicted Total Demand ({f['horizon_days']} days):** **{f['total_predicted_demand']:,.1f} {f['unit']}s**\n"
                f"- **Projected Daily Average:** {f['avg_daily_predicted']:.2f} {f['unit']}s/day (vs {f['recent_avg_daily_actual']:.2f} recent 14d actual)\n"
                f"- **Trend Direction:** **{f['trend_direction'].capitalize()}** ({f['trend_change_pct']:+.1f}%)\n"
                f"- **Backtest MAE & 90% CI:** {f['mae']} units/day (±{f.get('avg_confidence_margin', 0)} avg interval) | **Peak Day:** {f['peak_weekday']}"
                f"{lim_note}"
            )
        return "demand_forecast", reply, _bundle()

    # 9. Payment / Pending Invoices
    if any(k in lowered for k in ["pending", "unpaid", "payment", "invoice", "receivable"]):
        res = _run("get_payment_summary")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        bd = res["facts"].get("breakdown", {})
        paid = bd.get("paid", {"orders": 0, "amount": 0.0})
        pend = bd.get("pending", {"orders": 0, "amount": 0.0})
        reply = (
            f"### Invoice & Payment Summary\n\n"
            f"- **Paid Invoices:** {paid['orders']:,} orders (**₹{paid['amount']:,.2f}**)\n"
            f"- **Pending Invoices:** {pend['orders']:,} orders (**₹{pend['amount']:,.2f}**)"
        )
        return "payment_summary", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 10. Month comparison / monthly performance
    if any(k in lowered for k in ["compare", "last month", "monthly", "growth", "month over month", "mom"]):
        res = _run("get_monthly_performance")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        months = res["facts"].get("months", [])
        if len(months) >= 2:
            cur, prev = months[-1], months[-2]
            reply = (
                f"### Monthly Sales Comparison ({prev['month']} vs {cur['month']})\n\n"
                f"- **{cur['month']} (Current):** **₹{cur['revenue']:,.2f}** across {cur['orders']:,} orders\n"
                f"- **{prev['month']} (Previous):** **₹{prev['revenue']:,.2f}** across {prev['orders']:,} orders\n"
                f"- **Month-over-Month Change:** **{cur['mom_growth_pct']:+.1f}%**"
            )
        else:
            reply = "### Monthly Sales Performance\n\nSee the table and trend chart below."
        return "monthly_performance", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 11. Top / Lowest selling products
    if any(k in lowered for k in ["highest", "top selling", "top-selling", "best selling", "best-selling", "most revenue", "top product"]):
        res = _run("get_top_selling_products", {"limit": 5, "ascending": False})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "kpis": [], "sources": sources}
        prods = res["facts"].get("products", [])
        top = prods[0] if prods else None
        reply = (
            f"### Top-Selling Products by Revenue\n\n**{top['name']}** leads wholesale revenue at **₹{top['revenue']:,.2f}** ({top['units_sold']:,} units sold, **₹{top['gross_profit']:,.2f}** gross profit)."
            if top else "No sales records were found."
        )
        return "top_products", reply, _bundle()

    if any(k in lowered for k in ["lowest selling", "lowest-selling", "worst selling", "least revenue", "slowest", "bottom product", "low sales", "lowest sales"]):
        res = _run("get_top_selling_products", {"limit": 5, "ascending": True})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        prods = res["facts"].get("products", [])
        low = prods[0] if prods else None
        reply = f"### Lowest-Selling Products\n\n**{low['name']}** has the lowest revenue at **₹{low['revenue']:,.2f}**." if low else "No sales records found."
        return "lowest_products", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 12. Category breakdown
    if any(k in lowered for k in ["category", "categories", "grains", "pulses", "edible oil", "beverages", "condiments", "sweeteners"]):
        s_date = (today - timedelta(days=89)).isoformat()
        res = _run("get_sales_summary", {"start_date": s_date, "end_date": today.isoformat()})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        cats = res["facts"].get("category_breakdown", [])
        top_cat = cats[0] if cats else None
        reply = f"### Category Performance Summary\n\n**{top_cat['category']}** leads with **₹{top_cat['revenue']:,.2f}** across {top_cat['units']:,} units sold." if top_cat else "No category sales found."
        return "category_sales", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 13. Internal product details
    if product_name:
        res = _run("get_product_details", {"product_name": product_name})
        if "error" in res:
            return "not_found", res["error"], {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        f = res["facts"]
        reply = (
            f"### Product Intelligence — {f['name']}\n\n"
            f"- **Current Stock:** {f['current_stock']} {f['unit']}s (Reorder Threshold: {f['reorder_threshold']})\n"
            f"- **Total Sales:** {f['total_units_sold']:,} {f['unit']}s generating **₹{f['total_revenue']:,.2f}**\n"
            f"- **Pricing & Margin:** ₹{f['unit_cost']:.2f} cost / ₹{f['selling_price']:.2f} price (**{f['profit_margin_pct']}%** margin)"
        )
        return "product_details", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 14. Revenue / Sales / Profit
    if any(k in lowered for k in ["revenue", "total sales", "sales", "profit", "margin", "orders", "average order", "aov", "today", "this week", "daily", "weekly", "yearly"]):
        if "this week" in lowered or "7 days" in lowered or "weekly" in lowered:
            s_date, e_date, period_label = (today - timedelta(days=6)).isoformat(), today.isoformat(), "Last 7 Days"
        elif "today" in lowered or "daily" in lowered:
            s_date, e_date, period_label = today.isoformat(), today.isoformat(), "Today"
        elif "this year" in lowered or "yearly" in lowered:
            s_date, e_date, period_label = today.replace(month=1, day=1).isoformat(), today.isoformat(), "Year-to-Date"
        elif "this month" in lowered or "current month" in lowered:
            s_date, e_date, period_label = today.replace(day=1).isoformat(), today.isoformat(), "This Month"
        else:
            ov = _run("get_business_overview")
            if "error" in ov:
                return "permission_error", ov["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
            f = ov["facts"]
            reply = (
                f"### Total Revenue & Sales Summary\n\n"
                f"- **All-Time Total Revenue:** **₹{f['total_revenue']:,.2f}** across **{f['total_orders']:,} orders**\n"
                f"- **Gross Profit:** **₹{f['gross_profit']:,.2f}** ({f['gross_margin_pct']}% margin)\n"
                f"- **Current Month Revenue:** **₹{f['this_month_revenue']:,.2f}**\n"
                f"- **Previous Month Revenue:** **₹{f['previous_month_revenue']:,.2f}** ({f['month_over_month_growth_pct']:+.1f}% MoM)"
            )
            return "sales_summary", reply, _bundle()

        res = _run("get_sales_summary", {"start_date": s_date, "end_date": e_date})
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        f = res["facts"]
        reply = (
            f"### Sales Summary — {period_label} ({f['start_date']} to {f['end_date']})\n\n"
            f"- **Total Revenue:** **₹{f['total_revenue']:,.2f}**\n"
            f"- **Gross Profit:** **₹{f['gross_profit']:,.2f}**\n"
            f"- **Wholesale Orders:** {f['total_orders']:,}\n"
            f"- **Average Order Value:** ₹{f['avg_order_value']:,.2f}"
        )
        return "sales_summary", reply, {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}

    # 15. Product catalog / Inventory
    if any(k in lowered for k in ["how many product", "how many sku", "manage", "catalog", "list product", "all product", "inventory", "stock", "warehouse", "zone", "available"]):
        res = _run("get_inventory_summary")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        _run("navigate_to_page", {"page": "inventory", "auto_redirect": False})
        f = res["facts"]
        reply = (
            f"### Product Catalog & Inventory Overview\n\n"
            f"- **Active Managed Products (SKUs):** **{f['total_skus']}**\n"
            f"- **Total Units on Hand:** {f['total_units_on_hand']:,}\n"
            f"- **Inventory Cost Value:** **₹{f['total_inventory_value_cost']:,.2f}**\n"
            f"- **Stock Status:** {f['healthy_count']} Healthy, {f['low_stock_count']} Low Stock, {f['out_of_stock_count']} Out of Stock, {f['overstocked_count']} Overstocked\n"
            f"- **Quick Action:** [Open Inventory](/inventory) • [Products & Tracking](/products)"
        )
        return "inventory_summary", reply, _bundle()

    # 16. Internal Suppliers
    if "supplier" in lowered or "vendor" in lowered or "lead time" in lowered or supplier_name:
        res = _run("get_supplier_details", {"supplier_name": supplier_name})
        if "error" in res:
            return "not_found", res["error"], {"tables": tables, "charts": charts, "citations": citations, "product_cards": product_cards, "sources": sources}
        sups = res["facts"]["suppliers"]
        top_sup = max(sups, key=lambda s: s["reliability_score"])
        reply = f"### Wholesale Suppliers ({len(sups)} Active)\n\nTop reliability partner: **{top_sup['name']}** ({top_sup['reliability_score']}% reliability, {top_sup['lead_time_days']}-day lead time)."
        return "supplier_details", reply, _bundle()

    # 17. Customers
    if any(k in lowered for k in ["customer", "buyer", "client", "retailer", "segment"]):
        res = _run("get_customer_analysis")
        if "error" in res:
            return "permission_error", res["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "sources": sources}
        custs = res["facts"].get("customers", [])
        top_c = custs[0] if custs else None
        reply = f"### Wholesale Customer Analysis ({len(custs)} Accounts)\n\n" + (
            f"Top buyer: **{top_c['customer_name']}** ({top_c['segment']}) with **₹{top_c['revenue']:,.2f}** across {top_c['orders']} orders."
            if top_c else "No customer records found."
        )
        return "customer_analysis", reply, _bundle()

    # 17b. Explicit Link / Website / URL request
    if re.search(r"\b(links?|urls?|websites?|where to buy|source links?|references?)\b", lowered):
        topic = explicit_db_product or resolve_market_topic_from_context(message, recent_messages, structured_context)
        comp = _run("research_competitors_and_market", {"product_or_category": topic, "region": region})
        sup = _run("research_suppliers_and_sourcing", {"product_query": topic, "region": region})
        link_lines: List[str] = []
        for c in (comp.get("competitor_cards") or [])[:3]:
            if c.get("listing_url"):
                link_lines.append(f"- [{c['competitor_name']} — {c['listed_price']}]({c['listing_url']}) *(Listing)*")
                action_links.append({"label": c["competitor_name"][:40], "url": c["listing_url"], "external": True})
        for s in (sup.get("supplier_cards") or [])[:3]:
            u = s.get("website") or s.get("source_url")
            if u and str(u).startswith("http"):
                link_lines.append(f"- [{s['supplier_name']} ({s['location']})]({u}) *(Supplier)*")
                action_links.append({"label": s["supplier_name"][:40], "url": u, "external": True})
        for cit in citations[:3]:
            if cit.get("url"):
                link_lines.append(f"- [{cit['title']} ({cit['source_name']})]({cit['url']})")
        if not link_lines:
            _run("navigate_to_page", {"page": "products", "auto_redirect": False})
            reply = f"No live external listing links matched **{topic}** right now. Manage your catalog at **[Open Products & Tracking](/products)**."
        else:
            reply = f"### Verified Links & Sources — {topic}\n\n" + "\n".join(link_lines[:6])
        return "external_links", reply, _bundle()

    # 18. Comprehensive Business Dashboard in Chat (Overview + Restock + 30d Forecast)
    ov = _run("get_business_overview")
    if "error" in ov:
        return "permission_error", ov["error"], {"tables": [], "charts": [], "citations": [], "product_cards": [], "kpis": [], "sources": sources}
    rec = _run("get_restock_recommendations")
    fc_top = _run("get_demand_forecast", {"days": 30})
    _run("navigate_to_page", {"page": "dashboard", "auto_redirect": False})
    f = ov["facts"]
    recs = rec.get("facts", {}).get("recommendations", []) if "error" not in rec else []
    fc_list = fc_top.get("facts", {}).get("forecasts", []) if "error" not in fc_top else []
    top_prod_name = f["top_products"][0]["name"] if f["top_products"] else "N/A"
    est_budget = rec.get("facts", {}).get("total_estimated_purchase_cost", 0.0) if "error" not in rec else 0.0

    reply = (
        f"### DemandFlow Business Performance Summary\n\n"
        f"- **Revenue & Profitability:** **₹{f['total_revenue']:,.2f}** total revenue (**₹{f['gross_profit']:,.2f}** gross profit, **{f['gross_margin_pct']}%** margin) across {f['total_orders']:,} orders.\n"
        f"- **Monthly Pace:** **₹{f['this_month_revenue']:,.2f}** this month vs **₹{f['previous_month_revenue']:,.2f}** last month ({f['month_over_month_growth_pct']:+.1f}%).\n"
        f"- **Inventory & Catalog:** **{f['active_products']}** active SKUs valued at **₹{f['inventory_value_at_cost']:,.2f}**.\n"
        f"- **Stock Risks:** {f['out_of_stock_count']} out-of-stock ({', '.join(f['out_of_stock_products']) or 'None'}), {f['low_stock_count']} low-stock, {f['overstocked_count']} overstocked ({', '.join(f['overstocked_products']) or 'None'}).\n"
        + (f"- **30-Day ML Forecast Horizon:** Covering top {len(fc_list)} revenue SKUs via `{fc_list[0]['model']}`.\n\n" if fc_list else "\n")
        + f"**Recommended Priorities:**\n"
        f"1. **Restock Critical SKUs:** {len(recs)} items need replenishment (est. purchase budget **₹{est_budget:,.2f}**).\n"
        f"2. **Protect Top Earner:** Maintain buffer stock for **{top_prod_name}**.\n"
        f"3. **Optimize Excess Stock:** Reduce tied capital in overstocked items ({', '.join(f['overstocked_products']) or 'None'})."
    )
    return "business_overview", reply, _bundle()
