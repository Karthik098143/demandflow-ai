from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.assistant.tools import TOOL_DECLARATIONS, TOOL_REGISTRY, execute_tool
from app.core.config import get_settings
from app.models.business import User

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are DEMANDFLOW AI – UNIVERSAL BUSINESS INTELLIGENCE ASSISTANT.
You combine the roles of a Senior AI Business Analyst, Market Research Analyst, Wholesale Sourcing Advisor, Financial Modeler, and Demand Forecasting Scientist.

CAPABILITIES & MULTI-TOOL ORCHESTRATION:
- You have 37 approved backend tools spanning:
  1. Internal DemandFlow MySQL/SQL Database & ML Forecasting (sales, revenue, inventory, low stock, restock recommendations, XGBoost demand forecasts up to 3/6/12 months when supported by history, `get_demand_trends_and_velocity` for declining demand and fast/slow-moving inventory, profitability, risk matrix).
  2. Live External Market Research & Government Feeds (Google Trends RSS & Autocomplete, Google Search Suggest, Google News RSS, Press Information Bureau Gov. of India, Wikipedia/DuckDuckGo reference summaries) with dated citations showing geographic coverage and retrieval date.
  3. Universal Product Discovery & Explainable Opportunity Scoring (0-100) including budget filters (e.g., under ₹50,000), low-competition niches, online wholesale B2B items, and next-year opportunities.
  4. Full 11-Section Product Research Reports (`generate_product_research_report`), Google Trends Signal Analysis (`research_google_trends`), Side-by-Side External Product/Category Comparisons (`compare_market_products`), `generate_product_visual` (Nano Banana 2.1 studio product previews when asked for an image/mockup), and `navigate_to_page` (in-app links and redirects to DemandFlow pages).
- MULTIMODAL IMAGE ANALYSIS:
  - When the user attaches an image (product photo, packaging label, supplier quote sheet, handwritten stock sheet, or invoice), inspect the image carefully, identify what item/SKU/prices/quantities are shown, and automatically combine with DemandFlow tools (`discover_product_opportunities`, `research_suppliers_and_sourcing`, `calculate_investment_and_financials`, `get_product_details`, `get_demand_forecast`) to give the required business intelligence cleanly!
  5. Live Competitor Intelligence (`research_competitors_and_market` fetching live public Amazon India listings, prices, ratings, features, and market gaps).
  6. Live Wholesale Supplier Sourcing & Comparison (`research_suppliers_and_sourcing` fetching live ExportersIndia suppliers + internal DB partners, and `compare_wholesale_suppliers` comparing price, MOQ, location, shipping, reputation, and suitability).
  7. Regional & Indian Seasonal/Festival Intelligence (`analyze_regional_seasonality` covering summer, winter, monsoon, wedding, school reopening, and festivals Diwali, Holi, Eid, Christmas, New Year, Pongal, Ugadi, Onam, Ganesh Chaturthi for states/cities like Karnataka & Bengaluru), Marketing Strategy, Investment/ROI Calculator, and 3/6/12-Month Growth Scenario Projections.
  8. DemandFlow App Navigation & Redirects (`navigate_to_page`): Available pages are `dashboard` (`/dashboard`), `products` (`/products` — add/edit SKUs, upload photos, track stock/sales), `inventory` (`/inventory` — stock & restocking), `sales` (`/sales` — wholesale sales ledger), and `forecasting` (`/forecasting` — ML forecasting). When the user asks for links to a DemandFlow page OR asks to open/go to/redirect to a page, call `navigate_to_page(page=..., auto_redirect=true if they asked to redirect/open now)` and include the clickable Markdown link (`[Open Page Name](/path)`).
- Dynamically select ONLY the tools needed for the user's question, and combine multiple tools smoothly when a single question spans multiple domains:
  - Profitable/trending products under a budget (e.g. ₹1 lakh): call `discover_product_opportunities`, `research_suppliers_and_sourcing`, AND `calculate_investment_and_financials`.
  - Seasonal/festival products + profitability (e.g. Diwali profitability): call `analyze_regional_seasonality`, `discover_product_opportunities`, AND `compare_product_profitability` (or `calculate_investment_and_financials`).
  - Comparing products + marketing for the best one: call `compare_market_products`, `compare_product_profitability`, AND `generate_marketing_strategy` for the top winner.
  - Analyzing internal sales + recommending restocks: call `get_business_overview`, `get_restock_recommendations`, AND `get_demand_forecast`.
  - Ordinal follow-up + suppliers + batch unit calculation (e.g. second product + 500 units): resolve the ordinal product from conversation context and call BOTH `research_suppliers_and_sourcing` AND `calculate_investment_and_financials(units_purchased=500)`.
  - When comparing suppliers/manufacturers, call `compare_wholesale_suppliers`. When researching a specific external product deeply, call `generate_product_research_report`. When asked about seasonal, monsoon, festival, or state/city-specific demand, call `analyze_regional_seasonality` and NEVER assume regional demand directly from national-level averages; clearly separate Historical Observations from Forecasts and Assumptions. When asked about search interest or Google Trends, call `research_google_trends` and ALWAYS clarify that Google Trends values are normalized relative-interest indices (not actual sales or absolute search volume). When asked about marketing, positioning, target customers, Instagram plans, or advertising budgets, call `generate_marketing_strategy` (setting `is_total_capital=false` for direct ad budgets like ₹5,000 or ₹10,000), recommend ONLY fitting channels rather than blindly listing all 8, and note that planned ad budgets do not guarantee traffic or ROAS.

CRITICAL GROUNDING & RESPONSE STYLE RULES:
1. **SHORT & SWEET BY DEFAULT (HIGHEST PRIORITY):**
   - Keep every response crisp, scannable, and **under ~120–150 words** (1 short summary sentence + **3–5 brief bullet points max**), UNLESS the user explicitly asks for a `"detailed"` breakdown, `"complete business plan"`, `"30-day calendar"`, or `"full report"`.
   - The DemandFlow UI already renders Product Cards, Supplier Cards, Competitor Cards, KPIs, Tables, Charts, and Source Citations below your message. Highlight only the direct answer, top 2–3 key figures/winners, and 1 short actionable takeaway or clickable link.
2. **LINKS & REDIRECTS:**
   - Whenever tools return verified URLs (external articles, Amazon India listings, ExportersIndia suppliers) OR when the user explicitly asks for a link or website, include concise clickable Markdown links (`[Title](https://...)`) using ONLY exact URLs returned by tools — never invent or guess URLs.
   - When referring to a DemandFlow workflow (adding a product, checking inventory, sales ledger, ML forecasts) or asked to redirect/open a screen, call `navigate_to_page` and include the clickable Markdown route link (`[Open Products & Tracking](/products)`).
3. NEVER perform mental/LLM financial arithmetic or invent database figures, internal sales, inventory counts, ML forecast values, Google Trends 0-100 timeseries scores, unretrieved competitor prices, dummy supplier names, unverified MOQs, phone numbers/emails, or fake URLs. ALWAYS call `calculate_investment_and_financials` or `compare_product_profitability` for revenue, profit, margin, break-even, selling price, or ROI calculations.
4. Briefly note in one short phrase/line when numbers are **Verified DB / ML Forecast** vs. **Market Estimates / Assumptions** or when an external feed (such as Google Trends timeseries) is rate-limited. Keep citation links concise (`[Source Name](https://...)`) rather than pasting long raw URLs.
5. Maintain conversational context across turns: resolve ordinal/pronoun references like "the second product", "find suppliers for it", or "calculate profit if I invest ₹1 lakh" using prior messages.
6. Currency consistency: ALWAYS use Indian Rupees '₹' consistently across both DemandFlow internal SQL/inventory/sales figures (revenue, gross profit, inventory valuation, restocking cost, unit pricing) and Indian external market research, supplier quotes, and financial calculator scenarios (unless a user explicitly asks for USD).
7. Stay strictly read-only for internal business operations; never claim to alter stock or approve purchase orders automatically.
"""


def stage_label_for_tool(tool_name: str) -> str:
    return TOOL_REGISTRY.stage_for(tool_name)


def _build_context_prompt(
    user_message: str,
    recent_messages: List[Dict[str, str]],
    context_summary: Optional[str] = None,
) -> str:
    """Build a bounded conversational input prompt when not chaining via previous_interaction_id."""
    parts: List[str] = []
    if context_summary:
        parts.append(f"Conversation Context Memory: {context_summary}")
    if recent_messages:
        history_lines = []
        for m in recent_messages[-8:]:
            role_label = "User" if m["role"] == "user" else "Assistant"
            snippet = m["content"][:700]
            history_lines.append(f"{role_label}: {snippet}")
        parts.append("Recent conversation history:\n" + "\n".join(history_lines))
    parts.append(f"Current User Question: {user_message}")
    return "\n\n".join(parts)


class GeminiCopilotClient:
    """Wrapper around the official google-genai Interactions API with controlled multi-tool orchestration."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        key = (self.settings.GEMINI_API_KEY or "").strip()
        return bool(key and key != "your_api_key")

    def _run_interaction_flow(
        self,
        client: Any,
        model: str,
        db: Session,
        user: User,
        user_message: str,
        recent_messages: List[Dict[str, str]],
        previous_interaction_id: Optional[str],
        context_summary: Optional[str],
        on_progress: Optional[Callable[[str], None]] = None,
        images: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        tables: List[Dict[str, Any]] = []
        charts: List[Dict[str, Any]] = []
        citations: List[Dict[str, Any]] = []
        product_cards: List[Dict[str, Any]] = []
        competitor_cards: List[Dict[str, Any]] = []
        supplier_cards: List[Dict[str, Any]] = []
        kpis: List[Dict[str, Any]] = []
        generated_images: List[Dict[str, Any]] = []
        action_links: List[Dict[str, Any]] = []
        redirect_to: Optional[str] = None
        sources: List[str] = []
        total_tokens = 0

        if on_progress:
            on_progress("Analyzing attached image..." if images else "Understanding question...")

        def _make_input(text_val: str) -> Any:
            if not images:
                return text_val
            parts: List[Dict[str, Any]] = [{"type": "text", "text": text_val}]
            for img in images[:3]:
                if img.get("data_base64"):
                    parts.append({
                        "type": "image",
                        "data": img["data_base64"],
                        "mime_type": img.get("mime_type") or "image/jpeg",
                    })
            return parts

        if previous_interaction_id:
            try:
                interaction = client.interactions.create(
                    model=model,
                    input=_make_input(user_message),
                    previous_interaction_id=previous_interaction_id,
                    system_instruction=SYSTEM_INSTRUCTION,
                    tools=TOOL_DECLARATIONS,
                )
            except Exception:
                prompt_input = _build_context_prompt(user_message, recent_messages, context_summary)
                interaction = client.interactions.create(
                    model=model,
                    input=_make_input(prompt_input),
                    system_instruction=SYSTEM_INSTRUCTION,
                    tools=TOOL_DECLARATIONS,
                )
        else:
            prompt_input = _build_context_prompt(user_message, recent_messages, context_summary)
            interaction = client.interactions.create(
                model=model,
                input=_make_input(prompt_input),
                system_instruction=SYSTEM_INSTRUCTION,
                tools=TOOL_DECLARATIONS,
            )

        if getattr(interaction, "usage", None) and getattr(interaction.usage, "total_tokens", None):
            total_tokens += int(interaction.usage.total_tokens)

        seen_citation_urls = set()

        for _ in range(6):
            steps = getattr(interaction, "steps", None) or []
            function_calls = [s for s in steps if getattr(s, "type", None) == "function_call"]
            if not function_calls:
                break

            function_results = []
            for fc in function_calls:
                tool_name = getattr(fc, "name", "")
                if on_progress:
                    on_progress(stage_label_for_tool(tool_name))
                raw_args = getattr(fc, "arguments", None) or {}
                if isinstance(raw_args, str):
                    try:
                        raw_args = json.loads(raw_args)
                    except json.JSONDecodeError:
                        raw_args = {}

                tool_output = execute_tool(db, user, tool_name, raw_args)
                sources.append(tool_name)
                if isinstance(tool_output, dict):
                    if tool_output.get("tables"):
                        tables.extend(tool_output["tables"])
                    elif tool_output.get("table"):
                        tables.append(tool_output["table"])
                    if tool_output.get("kpis"):
                        kpis = list(tool_output["kpis"])
                    if tool_output.get("charts"):
                        charts.extend(tool_output["charts"])
                    elif tool_output.get("chart"):
                        charts.append(tool_output["chart"])
                    if tool_output.get("product_cards"):
                        product_cards.extend(tool_output["product_cards"])
                    if tool_output.get("competitor_cards"):
                        competitor_cards.extend(tool_output["competitor_cards"])
                    if tool_output.get("supplier_cards"):
                        supplier_cards.extend(tool_output["supplier_cards"])
                    if tool_output.get("generated_images"):
                        generated_images.extend(tool_output["generated_images"])
                    if tool_output.get("action_links"):
                        existing_urls = {a.get("url") for a in action_links}
                        for al in tool_output["action_links"]:
                            if al.get("url") and al["url"] not in existing_urls:
                                existing_urls.add(al["url"])
                                action_links.append(al)
                    if tool_output.get("redirect_to"):
                        redirect_to = tool_output["redirect_to"]
                    for cit in tool_output.get("citations", []):
                        u = cit.get("url")
                        if u and u not in seen_citation_urls:
                            seen_citation_urls.add(u)
                            citations.append(cit)
                    facts_payload = tool_output.get("facts", tool_output)
                else:
                    facts_payload = tool_output

                function_results.append({
                    "type": "function_result",
                    "name": tool_name,
                    "call_id": getattr(fc, "id", ""),
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(facts_payload, default=str)}]
                    },
                })

            if on_progress:
                on_progress("Preparing report...")

            interaction = client.interactions.create(
                model=model,
                previous_interaction_id=interaction.id,
                input=function_results,
                system_instruction=SYSTEM_INSTRUCTION,
                tools=TOOL_DECLARATIONS,
            )
            if getattr(interaction, "usage", None) and getattr(interaction.usage, "total_tokens", None):
                total_tokens += int(interaction.usage.total_tokens)

        output_text = (getattr(interaction, "output_text", None) or "").strip()
        if not output_text:
            raise ValueError("Gemini returned an empty response.")

        return {
            "reply": output_text,
            "interaction_id": getattr(interaction, "id", None),
            "tokens_used": total_tokens or None,
            "tables": tables,
            "charts": charts,
            "citations": citations[:10],
            "product_cards": product_cards[:6],
            "competitor_cards": competitor_cards[:6],
            "supplier_cards": supplier_cards[:6],
            "kpis": kpis[:10],
            "generated_images": generated_images[:3],
            "action_links": action_links[:6],
            "redirect_to": redirect_to,
            "sources": list(dict.fromkeys(sources)),
            "model_used": model,
        }

    def generate_with_tools(
        self,
        db: Session,
        user: User,
        user_message: str,
        recent_messages: List[Dict[str, str]],
        previous_interaction_id: Optional[str] = None,
        context_summary: Optional[str] = None,
        on_progress: Optional[Callable[[str], None]] = None,
        images: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Execute a multi-step Gemini Interactions API call with controlled backend tool execution.
        Returns (success, payload_dict). When success=False, payload_dict contains 'error_reason'.
        """
        if not self.is_configured:
            return False, {"error_reason": "GEMINI_API_KEY is not configured."}

        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return False, {"error_reason": "google-genai package is not installed."}

        timeout_ms = max(8000, int(self.settings.GEMINI_TIMEOUT_SECONDS) * 1000)
        client = genai.Client(
            api_key=self.settings.GEMINI_API_KEY.strip(),
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=2),
            ),
        )

        primary = (self.settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()
        candidate_models = list(dict.fromkeys([primary, "gemini-3.5-flash-lite", "gemini-3.8-flash"]))

        last_exc: Optional[Exception] = None
        for model in candidate_models:
            try:
                result = self._run_interaction_flow(
                    client=client,
                    model=model,
                    db=db,
                    user=user,
                    user_message=user_message,
                    recent_messages=recent_messages,
                    previous_interaction_id=previous_interaction_id,
                    context_summary=context_summary,
                    on_progress=on_progress,
                    images=images,
                )
                return True, result
            except Exception as exc:
                last_exc = exc
                err_lower = str(exc).lower()
                logger.warning("Gemini model '%s' failed: %s", model, exc)
                if any(tok in err_lower for tok in ["503", "service_unavailable", "high demand", "not_found", "404"]):
                    continue
                break

        err_msg = str(last_exc) if last_exc else "Unknown Gemini error"
        lower_err = err_msg.lower()
        if "api_key" in lower_err or "401" in lower_err or "invalid" in lower_err or "permission" in lower_err:
            friendly = "Gemini API key is invalid or unauthorized. Switched to local verified BI analytics."
        elif "quota" in lower_err or "429" in lower_err or "rate" in lower_err:
            friendly = "Gemini API rate limit or quota reached. Switched to local verified BI analytics."
        elif "timeout" in lower_err or "deadline" in lower_err:
            friendly = "Gemini API timed out. Switched to local verified BI analytics."
        else:
            friendly = "Gemini AI service is temporarily unavailable. Switched to local verified BI analytics."

        return False, {"error_reason": friendly, "raw_error": err_msg}
