from __future__ import annotations

from datetime import datetime, timezone
import html
import json
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import httpx

logger = logging.getLogger(__name__)

_HTTP_HEADERS = {
    "User-Agent": "DemandFlowAI-ResearchBot/1.0 (+academic-bi-assistant)",
    "Accept": "application/rss+xml, application/xml, application/json, text/xml;q=0.9",
}
_BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
}


def _strip_html(raw: str) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def fetch_google_trends_rss(geo: str = "IN", limit: int = 10) -> Dict[str, Any]:
    """Fetch live daily search trend topics from Google Trends RSS."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    geo_clean = re.sub(r"[^A-Za-z]", "", geo or "IN").upper()[:4] or "IN"
    url = f"https://trends.google.com/trending/rss?geo={geo_clean}"

    try:
        resp = httpx.get(url, headers=_HTTP_HEADERS, timeout=8.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)

        ns = {"ht": "https://trends.google.com/trending/rss"}
        items = []
        citations = []
        for item in root.findall("./channel/item")[:limit]:
            title = (item.findtext("title") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            link = (item.findtext("link") or url).strip()
            traffic_el = item.find("ht:approx_traffic", ns)
            traffic = (traffic_el.text or "").strip() if traffic_el is not None and traffic_el.text else "N/A"
            news_title_el = item.find("ht:news_item/ht:news_item_title", ns)
            news_title = _strip_html(news_title_el.text) if news_title_el is not None and news_title_el.text else ""

            if not title:
                continue
            items.append({
                "topic": title,
                "approx_traffic": traffic,
                "related_headline": news_title,
                "published_at": pub_date or None,
            })
            citations.append({
                "title": f"Google Trends ({geo_clean}): {title}",
                "source_name": "Google Trends RSS",
                "url": link,
                "findings": f"Trending query '{title}' (approx search volume indicator: {traffic}). {news_title}".strip(),
                "published_at": pub_date or None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": f"{geo_clean} (Daily Search Trends)",
                "data_period": pub_date[:16] if pub_date else "Daily Live Feed",
            })

        return {
            "live_status": "live",
            "geo": geo_clean,
            "retrieved_at": retrieved_at,
            "trends": items,
            "citations": citations[:5],
        }
    except Exception as exc:
        logger.warning("Google Trends RSS unavailable: %s", exc)
        return {
            "live_status": "unavailable",
            "geo": geo_clean,
            "retrieved_at": retrieved_at,
            "error": "Live Google Trends feed is temporarily unreachable.",
            "trends": [],
            "citations": [],
        }


def search_google_news_rss(query: str, region: str = "IN", limit: int = 6) -> Dict[str, Any]:
    """Query Google News RSS for dated market, consumer, and industry articles."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_q = " ".join((query or "").strip().split())[:160]
    if not clean_q:
        return {"live_status": "invalid_query", "citations": [], "articles": []}

    gl = "IN" if region.upper() in {"IN", "INDIA"} else "US"
    ceid = f"{gl}:en"
    url = f"https://news.google.com/rss/search?q={quote_plus(clean_q)}&hl=en-{gl}&gl={gl}&ceid={ceid}"

    try:
        resp = httpx.get(url, headers=_HTTP_HEADERS, timeout=8.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)

        articles = []
        citations = []
        for item in root.findall("./channel/item")[:limit]:
            raw_title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            desc = _strip_html(item.findtext("description") or "")
            source_el = item.find("source")
            source_name = (source_el.text or "").strip() if source_el is not None and source_el.text else "Google News"

            if not raw_title or not link:
                continue

            snippet = desc[:220] if desc else raw_title
            articles.append({
                "title": raw_title,
                "source_name": source_name,
                "url": link,
                "published_at": pub_date or None,
                "snippet": snippet,
            })
            citations.append({
                "title": raw_title,
                "source_name": source_name,
                "url": link,
                "findings": snippet,
                "published_at": pub_date or None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": "India (IN)" if gl == "IN" else "Global / US",
                "data_period": pub_date[:16] if pub_date else "Recent Coverage",
            })

        return {
            "live_status": "live" if citations else "no_results",
            "query": clean_q,
            "retrieved_at": retrieved_at,
            "articles": articles,
            "citations": citations,
        }
    except Exception as exc:
        logger.warning("Google News RSS query failed for '%s': %s", clean_q, exc)
        return {
            "live_status": "unavailable",
            "query": clean_q,
            "retrieved_at": retrieved_at,
            "error": "Live market news feed is currently unreachable.",
            "articles": [],
            "citations": [],
        }


def fetch_reference_summary(topic: str) -> Dict[str, Any]:
    """Query Wikipedia REST summary / DuckDuckGo Instant Answer for factual background."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean = " ".join((topic or "").strip().split())[:120]
    if not clean:
        return {"live_status": "invalid_query", "citations": []}

    citations = []
    summary_text = ""

    try:
        ddg_url = f"https://api.duckduckgo.com/?q={quote_plus(clean)}&format=json&no_html=1&skip_disambig=1"
        resp = httpx.get(ddg_url, headers=_HTTP_HEADERS, timeout=6.0, follow_redirects=True)
        if resp.status_code == 200:
            data = resp.json()
            abstract = (data.get("AbstractText") or "").strip()
            abs_url = (data.get("AbstractURL") or "").strip()
            abs_src = (data.get("AbstractSource") or "Reference").strip()
            if abstract and abs_url:
                summary_text = abstract[:400]
                citations.append({
                    "title": data.get("Heading") or clean,
                    "source_name": abs_src,
                    "url": abs_url,
                    "findings": summary_text,
                    "published_at": None,
                    "retrieved_at": retrieved_at,
                    "geographic_coverage": "Global Reference",
                    "data_period": "Current Snapshot",
                })
    except Exception as exc:
        logger.debug("DuckDuckGo instant summary unavailable: %s", exc)

    if not citations:
        try:
            wiki_slug = quote_plus(clean.replace(" ", "_"))
            wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_slug}"
            resp = httpx.get(wiki_url, headers=_HTTP_HEADERS, timeout=6.0, follow_redirects=True)
            if resp.status_code == 200:
                data = resp.json()
                extract = (data.get("extract") or "").strip()
                page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
                if extract and page_url:
                    summary_text = extract[:400]
                    citations.append({
                        "title": data.get("title") or clean,
                        "source_name": "Wikipedia",
                        "url": page_url,
                        "findings": summary_text,
                        "published_at": data.get("timestamp"),
                        "retrieved_at": retrieved_at,
                        "geographic_coverage": "Global Reference",
                        "data_period": str(data.get("timestamp") or "Current Snapshot")[:16],
                    })
        except Exception as exc:
            logger.debug("Wikipedia summary unavailable: %s", exc)

    return {
        "live_status": "live" if citations else "no_results",
        "topic": clean,
        "summary": summary_text,
        "retrieved_at": retrieved_at,
        "citations": citations,
    }


def fetch_google_search_suggestions(query: str, region: str = "IN") -> Dict[str, Any]:
    """Fetch live Google Search Autocomplete suggestions for related and buyer-intent queries."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean = " ".join((query or "").strip().split())[:100]
    gl = "in" if region.upper() in {"IN", "INDIA", "BANGALORE"} else "us"
    if not clean:
        return {"live_status": "invalid_query", "suggestions": [], "citations": []}

    url = f"https://suggestqueries.google.com/complete/search?client=chrome&gl={gl}&q={quote_plus(clean)}"
    try:
        resp = httpx.get(url, headers=_BROWSER_HEADERS, timeout=6.0, follow_redirects=True)
        resp.raise_for_status()
        payload = resp.json()
        suggestions = [str(s).strip() for s in (payload[1] if len(payload) > 1 else []) if str(s).strip()][:8]
        citations = []
        if suggestions:
            citations.append({
                "title": f"Google Search Suggest ({gl.upper()}): {clean}",
                "source_name": "Google Search Suggest",
                "url": f"https://www.google.com/search?q={quote_plus(clean)}&gl={gl}",
                "findings": "Related live search queries: " + "; ".join(suggestions[:5]),
                "published_at": None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": "India (IN)" if gl == "in" else "US / Global",
                "data_period": "Live Query Snapshot",
            })
        return {
            "live_status": "live" if suggestions else "no_results",
            "query": clean,
            "region": gl.upper(),
            "retrieved_at": retrieved_at,
            "suggestions": suggestions,
            "citations": citations,
        }
    except Exception as exc:
        logger.debug("Google Search Suggest unavailable for '%s': %s", clean, exc)
        return {
            "live_status": "unavailable",
            "query": clean,
            "region": gl.upper(),
            "retrieved_at": retrieved_at,
            "suggestions": [],
            "citations": [],
        }


def fetch_google_trends_autocomplete(query: str) -> Dict[str, Any]:
    """Fetch live Google Trends topic/entity suggestions via Google Trends public autocomplete endpoint."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean = " ".join((query or "").strip().split())[:90]
    if not clean:
        return {"live_status": "invalid_query", "topics": [], "citations": []}

    url = f"https://trends.google.com/trends/api/autocomplete/{quote_plus(clean)}?hl=en-US&tz=-330"
    try:
        resp = httpx.get(url, headers=_BROWSER_HEADERS, timeout=6.0, follow_redirects=True)
        resp.raise_for_status()
        raw = resp.text
        if raw.startswith(")]}',"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[5:]
        data = json.loads(raw)
        topics = [
            {
                "title": str(t.get("title", "")).strip(),
                "type": str(t.get("type", "Topic")).strip(),
                "mid": str(t.get("mid", "")).strip(),
            }
            for t in (data.get("default", {}).get("topics") or [])[:6]
            if t.get("title")
        ]
        citations = []
        if topics:
            citations.append({
                "title": f"Google Trends Tracked Topics: {clean}",
                "source_name": "Google Trends Autocomplete",
                "url": f"https://trends.google.com/trends/explore?q={quote_plus(clean)}&geo=IN",
                "findings": "Recognized Google Trends entities: " + ", ".join(f"{t['title']} ({t['type']})" for t in topics[:4]),
                "published_at": None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": "Global / India Explore Link",
                "data_period": "Live Entity Index",
            })
        return {
            "live_status": "live" if topics else "no_results",
            "query": clean,
            "retrieved_at": retrieved_at,
            "topics": topics,
            "citations": citations,
        }
    except Exception as exc:
        logger.debug("Google Trends autocomplete unavailable for '%s': %s", clean, exc)
        return {
            "live_status": "unavailable",
            "query": clean,
            "retrieved_at": retrieved_at,
            "topics": [],
            "citations": [],
        }


def fetch_pib_india_rss(limit: int = 4) -> Dict[str, Any]:
    """Fetch official Press Information Bureau (Government of India) RSS updates."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    url = "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"
    try:
        resp = httpx.get(url, headers=_BROWSER_HEADERS, timeout=7.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        articles = []
        citations = []
        for item in root.findall("./channel/item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            desc = _strip_html(item.findtext("description") or "")
            if not title:
                continue
            articles.append({"title": title, "url": link, "published_at": pub_date or None})
            citations.append({
                "title": title,
                "source_name": "Press Information Bureau (Gov. of India)",
                "url": link or "https://www.pib.gov.in/",
                "findings": (desc[:200] if desc else title),
                "published_at": pub_date or None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": "India (Official Gov. Release)",
                "data_period": pub_date[:16] if pub_date else "Official Feed",
            })
        return {
            "live_status": "live" if articles else "no_results",
            "retrieved_at": retrieved_at,
            "articles": articles,
            "citations": citations,
        }
    except Exception as exc:
        logger.debug("PIB India RSS unavailable: %s", exc)
        return {"live_status": "unavailable", "retrieved_at": retrieved_at, "articles": [], "citations": []}


def probe_external_source_access(keywords: List[str], geo: str = "IN") -> Dict[str, Any]:
    """Check permitted access status across Trends Explore and retail marketplaces without bypassing protections."""
    kw = keywords[0] if keywords else "wholesale products"
    explore_status = "rate_limited_or_restricted"
    try:
        req_param = quote_plus(json.dumps({"comparisonItem": [{"keyword": kw, "geo": geo, "time": "today 12-m"}], "category": 0, "property": ""}))
        r = httpx.get(
            f"https://trends.google.com/trends/api/explore?hl=en-US&tz=-330&req={req_param}",
            headers=_BROWSER_HEADERS,
            timeout=5.0,
        )
        explore_status = "accessible" if r.status_code == 200 else f"http_{r.status_code}_rate_limited"
    except Exception:
        explore_status = "unreachable"

    return {
        "google_trends_rss": "permitted_public_rss",
        "google_trends_autocomplete": "permitted_public_json",
        "google_trends_explore_timeseries": explore_status,
        "google_search_suggest": "permitted_public_json",
        "google_news_rss": "permitted_public_rss",
        "pib_gov_india_rss": "permitted_official_rss",
        "google_shopping": "requires_official_merchant_or_search_api (public news/suggest proxy used)",
        "amazon_india": "requires_official_pa_api_or_sp_api (no unrestricted public API; price bands labeled as estimates)",
        "flipkart": "requires_official_affiliate_or_seller_api (no unrestricted public API; price bands labeled as estimates)",
    }


def research_google_trends_comprehensive(
    keywords: List[str],
    geo: str = "IN",
    timeframe: str = "today 12-m",
) -> Dict[str, Any]:
    """
    Gather live permitted Google Trends & search-intent signals (RSS, topic autocomplete,
    related/buyer-intent queries, seasonal search probes, and news coverage) without fabricating 0-100 timeseries scores.
    """
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_kws = [" ".join(k.strip().split())[:60] for k in (keywords or []) if str(k).strip()][:4]
    if not clean_kws:
        clean_kws = ["insulated water bottle"]
    geo_clean = re.sub(r"[^A-Za-z]", "", geo or "IN").upper()[:4] or "IN"

    trends_rss = fetch_google_trends_rss(geo=geo_clean, limit=8)
    access_matrix = probe_external_source_access(clean_kws, geo=geo_clean)

    keyword_profiles: List[Dict[str, Any]] = []
    combined_citations: List[Dict[str, Any]] = []
    seen_urls = set()

    def _add_cits(items: List[Dict[str, Any]]) -> None:
        for c in items:
            u = c.get("url")
            if u and u not in seen_urls:
                seen_urls.add(u)
                combined_citations.append(c)

    _add_cits(trends_rss.get("citations", [])[:2])

    for kw in clean_kws:
        ac = fetch_google_trends_autocomplete(kw)
        base_sug = fetch_google_search_suggestions(kw, region=geo_clean)
        buyer_sug = fetch_google_search_suggestions(f"{kw} wholesale", region=geo_clean)
        seasonal_sug = fetch_google_search_suggestions(f"{kw} summer", region=geo_clean)
        news = search_google_news_rss(f"{kw} demand market {geo_clean}", region=geo_clean, limit=4)

        related_queries = base_sug.get("suggestions", [])
        rising_intent_queries = list(dict.fromkeys(buyer_sug.get("suggestions", [])[:4] + seasonal_sug.get("suggestions", [])[:3]))

        _add_cits(ac.get("citations", []))
        _add_cits(base_sug.get("citations", []))
        _add_cits(news.get("citations", [])[:2])

        keyword_profiles.append({
            "keyword": kw,
            "tracked_trends_entities": ac.get("topics", []),
            "related_queries": related_queries,
            "buyer_and_seasonal_queries": rising_intent_queries,
            "related_query_count": len(related_queries),
            "news_coverage_count": len(news.get("articles", [])),
            "explore_url": f"https://trends.google.com/trends/explore?q={quote_plus(kw)}&geo={geo_clean}&date={quote_plus(timeframe)}",
        })

    return {
        "keywords": clean_kws,
        "geo": geo_clean,
        "timeframe": timeframe,
        "retrieved_at": retrieved_at,
        "metric_explanation": (
            "Google Trends values (0-100) are normalized relative-interest indices within a region and timeframe, "
            "NOT absolute search volume or actual unit sales."
        ),
        "source_access_status": access_matrix,
        "keyword_profiles": keyword_profiles,
        "daily_trending_topics": trends_rss.get("trends", []),
        "citations": combined_citations[:10],
        "live_status": "live" if combined_citations else "unavailable",
    }


def run_external_market_research(
    query: str,
    region: str = "IN",
    include_trends: bool = True,
) -> Dict[str, Any]:
    """Unified external research call returning dated articles, search signals, government feeds, and verified citations."""
    geo_clean = "IN" if region.upper() in {"IN", "INDIA", "BANGALORE", "MUMBAI", "DELHI"} else "US"
    news_res = search_google_news_rss(query=query, region=geo_clean, limit=6)
    ref_res = fetch_reference_summary(query)
    sug_res = fetch_google_search_suggestions(query=query, region=geo_clean)
    trends_res = fetch_google_trends_rss(geo=geo_clean, limit=8) if include_trends else {"trends": [], "citations": [], "live_status": "skipped"}
    pib_res = fetch_pib_india_rss(limit=2) if geo_clean == "IN" else {"citations": [], "live_status": "skipped"}

    combined_citations: List[Dict[str, Any]] = []
    seen_urls = set()
    for block in (
        news_res.get("citations", []),
        sug_res.get("citations", []),
        pib_res.get("citations", [])[:1],
        ref_res.get("citations", []),
        trends_res.get("citations", [])[:2],
    ):
        for c in block:
            u = c.get("url")
            if u and u not in seen_urls:
                seen_urls.add(u)
                combined_citations.append(c)

    live_any = any(
        r.get("live_status") == "live"
        for r in (news_res, sug_res, ref_res, trends_res, pib_res)
    )

    return {
        "query": query,
        "region": geo_clean,
        "live_status": "live" if live_any else "unavailable",
        "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "news_articles": news_res.get("articles", []),
        "related_queries": sug_res.get("suggestions", []),
        "trending_topics": trends_res.get("trends", []),
        "reference_summary": ref_res.get("summary", ""),
        "citations": combined_citations[:10],
    }


def _clean_commerce_query(raw: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", " ", raw or "")
    cleaned = re.sub(r"[^A-Za-z0-9\s\-&]", " ", cleaned)
    return " ".join(cleaned.split())[:80]


def fetch_live_amazon_in_competitors(query: str, limit: int = 6) -> Dict[str, Any]:
    """Fetch live public competitor product listings, prices, ratings, and features from Amazon India."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_q = _clean_commerce_query(query)
    if not clean_q:
        return {"live_status": "invalid_query", "competitors": [], "citations": [], "retrieved_at": retrieved_at}

    search_url = f"https://www.amazon.in/s?k={quote_plus(clean_q)}"
    try:
        resp = httpx.get(search_url, headers=_BROWSER_HEADERS, timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        text = resp.text
        lowered_html = text.lower()
        if any(w in lowered_html for w in ["enter the characters you see below", "api-services-support@amazon", "robot check"]):
            return {
                "live_status": "blocked_by_bot_protection",
                "query": clean_q,
                "search_url": search_url,
                "retrieved_at": retrieved_at,
                "competitors": [],
                "citations": [],
            }

        blocks = re.findall(
            r'<div[^>]*role="listitem"[^>]*data-asin="(B0[A-Z0-9]{8})"[^>]*>(.*?)(?=<div[^>]*role="listitem"[^>]*data-asin="|$)',
            text,
            flags=re.DOTALL,
        )
        if not blocks:
            blocks = re.findall(
                r'data-asin="(B0[A-Z0-9]{8})"[^>]*data-index="\d+"[^>]*>(.*?)(?=data-asin="B0[A-Z0-9]{8}"[^>]*data-index=|$)',
                text,
                flags=re.DOTALL,
            )

        raw_parsed: List[Dict[str, Any]] = []
        seen_brands = set()
        for asin, ch in blocks:
            title_m = re.search(r'<h2[^>]*aria-label="([^"]+)"', ch) or re.search(
                r'<h2[^>]*>.*?<span[^>]*>([^<]+)</span>', ch, flags=re.DOTALL
            )
            if not title_m:
                continue
            title = html.unescape(title_m.group(1)).strip()
            if title.startswith("Sponsored Ad - "):
                title = title[len("Sponsored Ad - "):].strip()
            if not title or "other buying options" in title.lower():
                continue

            price_m = re.search(r'<span class="a-price-whole">([^<]+)</span>', ch)
            price_str = price_m.group(1).strip() if price_m else None
            price_val: Optional[float] = None
            if price_str:
                try:
                    price_val = float(price_str.replace(",", ""))
                except ValueError:
                    price_val = None

            rating_m = re.search(r'([0-9.]+)\s+out of 5 stars', ch)
            rating_val = float(rating_m.group(1)) if rating_m else None
            rev_m = re.search(r'<span class="a-size-base s-underline-text">([^<]+)</span>', ch)
            reviews_str = html.unescape(rev_m.group(1)).strip() if rev_m else None

            # Infer brand cleanly from title prefix (first 1-2 capitalized words or Amazon Brand - X)
            if title.lower().startswith("amazon brand - "):
                brand = "Amazon Brand - " + title[15:].split()[0].strip(",|-")
            else:
                brand_words = re.split(r"[\s|,\-]+", title)
                brand = brand_words[0] if brand_words else "Marketplace Seller"
                if brand.lower() in {"the", "new", "pack", "set"} and len(brand_words) > 1:
                    brand = brand_words[1]

            brand_key = brand.lower()
            if brand_key in seen_brands and len(raw_parsed) >= max(2, limit // 2):
                continue
            seen_brands.add(brand_key)

            # Extract feature snippets directly from pipe/comma clauses in the title
            clause_parts = [p.strip() for p in re.split(r"\||,", title) if len(p.strip()) >= 4]
            features = clause_parts[1:5] if len(clause_parts) > 1 else [clean_q]

            feedback_summary = (
                f"{rating_val:.1f}/5 stars" + (f" ({reviews_str} ratings)" if reviews_str else "")
                if rating_val is not None
                else "No star rating shown in search snippet"
            )
            listing_url = f"https://www.amazon.in/dp/{asin}"
            img_m = re.search(r'<img[^>]*class="[^"]*s-image[^"]*"[^>]*src="([^"]+)"', ch)
            image_url = html.unescape(img_m.group(1)).strip() if img_m else None
            raw_parsed.append({
                "competitor_name": brand.title() if brand.isupper() and len(brand) > 4 else brand,
                "product": title[:140],
                "listed_price": f"₹{price_str}" if price_str else "Check listing",
                "price_value": price_val,
                "features": features,
                "listing_url": listing_url,
                "image_url": image_url,
                "customer_feedback": feedback_summary,
                "rating_value": rating_val,
                "source_name": "Amazon India",
                "retrieved_at": retrieved_at,
            })
            if len(raw_parsed) >= limit:
                break

        # Derive evidence-backed advantages & weaknesses from actual observed price/rating spread
        numeric_prices = [c["price_value"] for c in raw_parsed if c["price_value"] is not None]
        avg_price = (sum(numeric_prices) / len(numeric_prices)) if numeric_prices else None
        competitors = []
        citations = []
        for c in raw_parsed:
            adv = []
            weak = []
            if c["rating_value"] is not None:
                if c["rating_value"] >= 4.2:
                    adv.append(f"Strong buyer rating ({c['rating_value']:.1f}/5)")
                elif c["rating_value"] < 4.0:
                    weak.append(f"Below-4.0 rating ({c['rating_value']:.1f}/5) leaves quality-gap room")
            if avg_price and c["price_value"] is not None:
                if c["price_value"] <= avg_price * 0.85:
                    adv.append(f"Aggressive entry pricing ({c['listed_price']} vs ₹{avg_price:,.0f} avg)")
                elif c["price_value"] >= avg_price * 1.15:
                    weak.append(f"Premium price point ({c['listed_price']} vs ₹{avg_price:,.0f} avg) creates value-tier gap")
            if len(c["features"]) >= 2:
                adv.append("Explicit spec differentiation: " + ", ".join(c["features"][:2]))
            if not adv:
                adv.append("Established Amazon India marketplace visibility")
            if not weak:
                weak.append("Generic marketplace presentation; opportunity for niche branding/bundles")

            c["advantages"] = adv
            c["weaknesses"] = weak
            competitors.append(c)
            citations.append({
                "title": f"{c['competitor_name']} — {c['product'][:75]}",
                "source_name": "Amazon India Listing",
                "url": c["listing_url"],
                "findings": f"Price: {c['listed_price']} | Feedback: {c['customer_feedback']}",
                "published_at": None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": "India (amazon.in)",
                "data_period": "Live Retail Snapshot",
            })

        return {
            "live_status": "live" if competitors else "no_results",
            "query": clean_q,
            "search_url": search_url,
            "retrieved_at": retrieved_at,
            "avg_observed_price_inr": round(avg_price, 2) if avg_price else None,
            "competitors": competitors,
            "citations": citations[:limit],
        }
    except Exception as exc:
        logger.warning("Amazon India competitor lookup unavailable for '%s': %s", clean_q, exc)
        return {
            "live_status": "unavailable",
            "query": clean_q,
            "search_url": search_url,
            "retrieved_at": retrieved_at,
            "error": "Live retail marketplace page could not be reached.",
            "competitors": [],
            "citations": [],
        }


def fetch_live_exportersindia_suppliers(query: str, limit: int = 6) -> Dict[str, Any]:
    """Fetch live public wholesale suppliers/manufacturers from ExportersIndia without inventing unavailable fields."""
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_q = _clean_commerce_query(query)
    if not clean_q:
        return {"live_status": "invalid_query", "suppliers": [], "citations": [], "retrieved_at": retrieved_at}

    search_url = f"https://www.exportersindia.com/search.php?term={quote_plus(clean_q)}"
    try:
        resp = httpx.get(search_url, headers=_BROWSER_HEADERS, timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        text = resp.text
        if "captcha" in text.lower() and "clsprodet" not in text.lower():
            return {
                "live_status": "blocked_by_bot_protection",
                "query": clean_q,
                "search_url": search_url,
                "retrieved_at": retrieved_at,
                "suppliers": [],
                "citations": [],
            }

        blocks = re.split(r'(?=<div class="clsProDet">)', text)
        suppliers: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        seen_companies = set()

        for b in blocks[1:]:
            chunk = b[:7500]
            prod_m = re.search(r'<a class="prdclk"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', chunk)
            comp_m = re.search(r'<h3 class="_company"[^>]*>\s*<a[^>]*href="([^"]*)"[^>]*>([^<]+)</a>', chunk, flags=re.DOTALL)
            if not prod_m or not comp_m:
                continue

            source_url = html.unescape(prod_m.group(1)).strip()
            product_title = html.unescape(prod_m.group(2)).strip()
            website_raw = html.unescape(comp_m.group(1)).strip()
            company_name = html.unescape(comp_m.group(2)).strip()
            if not company_name:
                continue
            comp_key = company_name.lower()
            if comp_key in seen_companies:
                continue
            seen_companies.add(comp_key)

            loc_m = re.search(r'<span class="_fAdre"[^>]*>.*?<span[^>]*>([^<]+)</span>', chunk, flags=re.DOTALL)
            location = html.unescape(loc_m.group(1)).strip() if loc_m else "India (City not specified in snippet)"

            price_tt_m = re.search(r'data-tooltip="Price\s*-\s*([^"]+)"', chunk)
            listed_price = html.unescape(price_tt_m.group(1)).strip() if price_tt_m else None
            clean_txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", re.sub(r"<script[^>]*>.*?</script>", "", chunk, flags=re.DOTALL)))
            if not listed_price:
                p_txt_m = re.search(r"Price:\s*\|\s*([^|]+(?:\|\s*[^|]+)?)", clean_txt)
                if p_txt_m:
                    raw_p = p_txt_m.group(1).replace(" | ", " ").strip()
                    if any(ch.isdigit() for ch in raw_p):
                        listed_price = f"₹{raw_p}"
            if not listed_price:
                listed_price = "Ask supplier (price not listed)"

            price_nums = [float(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*(?:\.\d+)?)", listed_price)]
            price_min = price_nums[0] if price_nums else None

            moq_m = re.search(r"MOQ\s*:\s*\|?\s*([A-Za-z0-9\s/]+?)(?:\||$)", clean_txt, flags=re.IGNORECASE)
            moq = moq_m.group(1).strip() if moq_m and moq_m.group(1).strip() else "Not listed (inquire with supplier)"

            origin_m = re.search(r"Country of Origin\s*:\s*\|?\s*([^|]+)", clean_txt, flags=re.IGNORECASE)
            pkg_m = re.search(r"Packaging Type\s*:\s*\|?\s*([^|]+)", clean_txt, flags=re.IGNORECASE)
            shipping_info = "; ".join(
                part for part in [
                    f"Origin: {origin_m.group(1).strip()}" if origin_m else "",
                    f"Packaging: {pkg_m.group(1).strip()}" if pkg_m else "",
                ] if part
            ) or "Direct supplier dispatch / Ex-works (verify freight SLA)"

            verified_flag = ("<span>Verified</span>" in chunk) or ("security-icon.svg" in chunk)
            verification_status = (
                "Directory Verified (ExportersIndia Trust)" if verified_flag
                else "Listed on ExportersIndia (Verification badge not displayed)"
            )

            email_m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", clean_txt)
            phone_m = re.search(r"\+91[-\s]?\d{10}|\b[6-9]\d{9}\b", clean_txt)
            contact_info = (
                ", ".join(x for x in [phone_m.group(0) if phone_m else "", email_m.group(0) if email_m else ""] if x)
                or "Not publicly displayed (contact via listing page)"
            )
            website = website_raw if website_raw.startswith("http") and "exportersindia.com" not in website_raw else None

            suppliers.append({
                "supplier_name": company_name,
                "product": product_title[:120],
                "location": location,
                "listed_price": listed_price,
                "price_numeric": price_min,
                "moq": moq,
                "website": website,
                "contact_info": contact_info,
                "source_url": source_url,
                "source_name": "ExportersIndia",
                "verification_status": verification_status,
                "availability": "Listed active catalog item",
                "shipping_info": shipping_info,
                "reputation_indicators": verification_status,
                "retrieved_at": retrieved_at,
            })
            citations.append({
                "title": f"{company_name} — {product_title[:70]}",
                "source_name": "ExportersIndia B2B Directory",
                "url": source_url,
                "findings": f"Location: {location} | Listed Price: {listed_price} | MOQ: {moq} | {verification_status}",
                "published_at": None,
                "retrieved_at": retrieved_at,
                "geographic_coverage": location,
                "data_period": "Live B2B Directory Snapshot",
            })
            if len(suppliers) >= limit:
                break

        return {
            "live_status": "live" if suppliers else "no_results",
            "query": clean_q,
            "search_url": search_url,
            "retrieved_at": retrieved_at,
            "suppliers": suppliers,
            "citations": citations[:limit],
        }
    except Exception as exc:
        logger.warning("ExportersIndia supplier lookup unavailable for '%s': %s", clean_q, exc)
        return {
            "live_status": "unavailable",
            "query": clean_q,
            "search_url": search_url,
            "retrieved_at": retrieved_at,
            "error": "Live B2B supplier directory could not be reached.",
            "suppliers": [],
            "citations": [],
        }
