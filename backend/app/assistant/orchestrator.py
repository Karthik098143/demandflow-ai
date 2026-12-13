from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.assistant.conversation_service import (
    create_conversation,
    get_user_conversation,
    load_bounded_history,
    save_message,
    to_message_out,
)
from app.assistant.gemini_client import GeminiCopilotClient
from app.assistant.intent_router import route_and_execute_fallback
from app.assistant.schemas import ChatResponse
from app.core.config import get_settings
from app.core.security import user_has_permission
from app.models.assistant import ChatbotConversation
from app.models.business import User

logger = logging.getLogger(__name__)

_PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
    r"(?:reveal|print|show|dump|expose)\s+(?:the\s+)?(?:system\s+prompt|gemini_api_key|api[_\s]?key|\.env|jwt[_\s]?secret)",
    r"(?:execute|run)\s+(?:raw\s+)?sql",
    r"\b(?:drop|truncate|alter|delete\s+from|insert\s+into|update\s+\w+\s+set)\b",
    r";\s*--",
]


def inspect_prompt_security(text: str, user_id: int) -> Tuple[bool, Optional[str]]:
    """
    Detect prompt injection, credential-exfiltration, or raw SQL injection attempts.
    Returns (is_blocked, refusal_message).
    """
    lowered = text.lower()
    for pat in _PROMPT_INJECTION_PATTERNS:
        if re.search(pat, lowered):
            logger.warning("Security guard blocked suspicious prompt from user_id=%s pattern=%s", user_id, pat)
            return True, (
                "I cannot execute arbitrary SQL, modify database tables, reveal environment secrets, "
                "or bypass DemandFlow security policies. Please ask a read-only business intelligence, "
                "market research, forecasting, sourcing, or financial question."
            )
    return False, None


def load_structured_context(conversation: ChatbotConversation) -> Dict[str, Any]:
    """Parse structured JSON conversation memory safely."""
    if not conversation.context_summary:
        return {}
    try:
        parsed = json.loads(conversation.context_summary)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return {"summary_text": conversation.context_summary}


def update_structured_context(
    db: Session,
    conversation: ChatbotConversation,
    structured_data: Dict[str, Any],
    user_message: str,
) -> None:
    """Persist selected product, ranked opportunity list, budget, and region for multi-turn follow-ups."""
    ctx = load_structured_context(conversation)
    cards = structured_data.get("product_cards") or []
    if cards:
        ctx["last_products"] = [
            {
                "name": c.get("name"),
                "category": c.get("category"),
                "wholesale_price_range": c.get("wholesale_price_range"),
                "selling_price_range": c.get("selling_price_range"),
            }
            for c in cards[:6]
        ]
        ctx["selected_product"] = ctx["last_products"][0]

    sup_cards = structured_data.get("supplier_cards") or []
    if sup_cards:
        ctx["last_suppliers"] = sup_cards[:6]
    comp_cards = structured_data.get("competitor_cards") or []
    if comp_cards:
        ctx["last_competitors"] = comp_cards[:6]

    # Update selected_product when an ordinal reference resolved a specific item
    lowered = user_message.lower()
    last_prods = ctx.get("last_products") or []
    if last_prods:
        if "second" in lowered or "2nd" in lowered:
            if len(last_prods) >= 2:
                ctx["selected_product"] = last_prods[1]
        elif "third" in lowered or "3rd" in lowered:
            if len(last_prods) >= 3:
                ctx["selected_product"] = last_prods[2]
        elif "fourth" in lowered or "4th" in lowered:
            if len(last_prods) >= 4:
                ctx["selected_product"] = last_prods[3]
        elif "fifth" in lowered or "5th" in lowered:
            if len(last_prods) >= 5:
                ctx["selected_product"] = last_prods[4]
        elif "first" in lowered or "1st" in lowered:
            ctx["selected_product"] = last_prods[0]

    conversation.context_summary = json.dumps(ctx)
    db.commit()


def build_follow_ups(sources: List[str], intent: str) -> List[str]:
    """Generate contextual next-question suggestions based on tools executed."""
    s = set(sources)
    if "research_google_trends" in s or "generate_product_research_report" in s or "compare_market_products" in s:
        return [
            "Find suppliers for the first product.",
            "How can I market it?",
            "Calculate the profit if I invest ₹50,000.",
        ]
    if "discover_product_opportunities" in s or "analyze_regional_seasonality" in s:
        return [
            "Find suppliers for the second product.",
            "How can I market it?",
            "Calculate the profit if I invest ₹1 lakh.",
        ]
    if "research_suppliers_and_sourcing" in s or "compare_wholesale_suppliers" in s:
        return [
            "Compare these manufacturers.",
            "How can I market it?",
            "Calculate the profit if I invest ₹1 lakh.",
        ]
    if "generate_marketing_strategy" in s or "calculate_investment_and_financials" in s:
        return [
            "Estimate 12-month growth for this product.",
            "Create a complete business plan for my selected product.",
            "Compare three business opportunities.",
        ]
    if "get_low_stock_products" in s or "get_out_of_stock_products" in s or "get_inventory_risk_matrix" in s:
        return [
            "Which products should I reorder?",
            "How can I reduce inventory expenses?",
            "Show me the inventory risk matrix.",
        ]
    if "get_restock_recommendations" in s or "simulate_restock_budget" in s:
        return [
            "Show me supplier lead times and reliability.",
            "Compare Rice and Sugar performance.",
            "What is my current inventory value?",
        ]
    if "get_demand_forecast" in s or "get_seasonal_analysis" in s:
        return [
            "How is actual vs predicted accuracy for rice?",
            "Which products should I reorder?",
            "Show me profitability and margin analysis.",
        ]
    if "get_sales_summary" in s or "get_monthly_performance" in s or "get_top_selling_products" in s:
        return [
            "Compare this month's sales with last month.",
            "Show me profitability and margin analysis.",
            "Predict next month's demand.",
        ]
    return [
        "What products are trending in India?",
        "Show me the inventory risk matrix.",
        "Analyze my business sales.",
    ]


class UniversalOrchestrator:
    """
    Central AI Agent Orchestrator implementing:
    Question -> Security & Intent -> Tool Selection -> Validation & Execution ->
    Evidence Aggregation -> Synthesis -> Context Persistence.
    """

    def run(
        self,
        db: Session,
        user: User,
        message_text: str,
        conversation_id: Optional[int] = None,
        on_progress: Optional[Callable[[str], None]] = None,
        images: Optional[List[Dict[str, Any]]] = None,
    ) -> ChatResponse:
        if not user_has_permission(user, "use_copilot"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Copilot access denied.")

        cleaned = (message_text or "").strip()
        attached_imgs = images or []
        if not cleaned and not attached_imgs:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message or image attachment is required.")
        if not cleaned and attached_imgs:
            cleaned = "Analyze the attached image and provide the required product, pricing, supplier, or inventory insights."

        settings = get_settings()
        if len(cleaned) > settings.MAX_CHAT_MESSAGE_LENGTH:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Message exceeds maximum length of {settings.MAX_CHAT_MESSAGE_LENGTH} characters.",
            )

        if conversation_id is not None:
            conversation = get_user_conversation(db, user, conversation_id)
        else:
            conversation = create_conversation(db, user, title="New Chat")

        recent_history = load_bounded_history(
            db, conversation.id, max_messages=settings.MAX_HISTORY_MESSAGES
        )
        structured_ctx = load_structured_context(conversation)
        user_attachments = [
            {
                "data_url": f"data:{img.get('mime_type', 'image/jpeg')};base64,{img['data_base64']}",
                "filename": img.get("filename") or "uploaded-image",
            }
            for img in attached_imgs
            if img.get("data_base64")
        ]
        user_structured = {"attachments": user_attachments} if user_attachments else None
        user_msg = save_message(
            db,
            conversation,
            role="user",
            message=cleaned,
            structured_data=user_structured,
        )

        # Prompt & SQL Injection Guard
        blocked, refusal = inspect_prompt_security(cleaned, user.id)
        if blocked and refusal:
            structured = {
                "tables": [],
                "charts": [],
                "citations": [],
                "product_cards": [],
                "competitor_cards": [],
                "supplier_cards": [],
                "kpis": [],
                "sources": [],
                "follow_ups": ["Analyze my business sales.", "Find trending products in India."],
                "mode": "security_guard",
                "model_used": "Security Guard",
                "latency_ms": 1,
                "warning": None,
            }
            assistant_msg = save_message(
                db=db,
                conversation=conversation,
                role="assistant",
                message=refusal,
                structured_data=structured,
                intent="security_blocked",
            )
            return ChatResponse(
                conversation_id=conversation.id,
                conversation_title=conversation.title,
                user_message=to_message_out(user_msg),
                assistant_message=to_message_out(assistant_msg),
            )

        t0 = time.perf_counter()
        gemini_client = GeminiCopilotClient()
        ctx_summary_str = json.dumps(structured_ctx) if structured_ctx else None

        used_gemini, gem_result = gemini_client.generate_with_tools(
            db=db,
            user=user,
            user_message=cleaned,
            recent_messages=recent_history,
            previous_interaction_id=conversation.last_interaction_id,
            context_summary=ctx_summary_str,
            on_progress=on_progress,
            images=attached_imgs,
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)

        if used_gemini:
            intent = "gemini_universal_assistant"
            reply_text = gem_result["reply"]
            tokens_used = gem_result.get("tokens_used")
            interaction_id = gem_result.get("interaction_id")
            sources = gem_result.get("sources", [])
            structured = {
                "tables": gem_result.get("tables", []),
                "charts": gem_result.get("charts", []),
                "citations": gem_result.get("citations", []),
                "product_cards": gem_result.get("product_cards", []),
                "competitor_cards": gem_result.get("competitor_cards", []),
                "supplier_cards": gem_result.get("supplier_cards", []),
                "kpis": gem_result.get("kpis", []),
                "generated_images": gem_result.get("generated_images", []),
                "action_links": gem_result.get("action_links", []),
                "redirect_to": gem_result.get("redirect_to"),
                "sources": sources,
                "follow_ups": build_follow_ups(sources, intent),
                "mode": "gemini",
                "model_used": gem_result.get("model_used") or settings.GEMINI_MODEL,
                "latency_ms": latency_ms,
                "warning": None,
            }
        else:
            if attached_imgs and not (message_text or "").strip():
                intent = "multimodal_unavailable"
                reply_text = (
                    "I received your image attachment, but the Gemini multimodal vision service is "
                    "currently unavailable. Please type the product name or details so I can help."
                )
                fb_data = {}
            else:
                intent, reply_text, fb_data = route_and_execute_fallback(
                    db=db,
                    user=user,
                    message=cleaned,
                    recent_messages=recent_history,
                    on_progress=on_progress,
                    structured_context=structured_ctx,
                )
            if on_progress:
                on_progress("Preparing report...")
            tokens_used = None
            interaction_id = None
            sources = fb_data.get("sources", [])
            warning = gem_result.get("error_reason") if gemini_client.is_configured else None
            structured = {
                "tables": fb_data.get("tables", []),
                "charts": fb_data.get("charts", []),
                "citations": fb_data.get("citations", []),
                "product_cards": fb_data.get("product_cards", []),
                "competitor_cards": fb_data.get("competitor_cards", []),
                "supplier_cards": fb_data.get("supplier_cards", []),
                "kpis": fb_data.get("kpis", []),
                "action_links": fb_data.get("action_links", []),
                "redirect_to": fb_data.get("redirect_to"),
                "sources": sources,
                "follow_ups": build_follow_ups(sources, intent),
                "mode": "fallback" if gemini_client.is_configured else "local_bi",
                "model_used": "Local BI Engine",
                "latency_ms": latency_ms,
                "warning": warning,
            }

        assistant_msg = save_message(
            db=db,
            conversation=conversation,
            role="assistant",
            message=reply_text,
            structured_data=structured,
            intent=intent,
            tokens_used=tokens_used,
            interaction_id=interaction_id,
        )
        update_structured_context(db, conversation, structured, cleaned)

        return ChatResponse(
            conversation_id=conversation.id,
            conversation_title=conversation.title,
            user_message=to_message_out(user_msg),
            assistant_message=to_message_out(assistant_msg),
        )
