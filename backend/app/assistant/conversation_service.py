from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.assistant.schemas import (
    ConversationDetailOut,
    ConversationOut,
    MessageOut,
    StructuredAssistantData,
)
from app.models.assistant import ChatbotConversation, ChatbotMessage
from app.models.business import User


def _parse_structured(raw_json: Optional[str]) -> Optional[StructuredAssistantData]:
    if not raw_json:
        return None
    try:
        data = json.loads(raw_json)
        return StructuredAssistantData(**data)
    except Exception:
        return None


def to_message_out(msg: ChatbotMessage) -> MessageOut:
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        message=msg.message,
        structured_data=_parse_structured(msg.structured_data_json),
        intent=msg.intent,
        tokens_used=msg.tokens_used,
        created_at=msg.created_at,
    )


def create_conversation(db: Session, user: User, title: str = "New Chat") -> ChatbotConversation:
    conv = ChatbotConversation(
        user_id=user.id,
        title=(title or "New Chat").strip()[:200],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_user_conversation(db: Session, user: User, conversation_id: int) -> ChatbotConversation:
    conv = (
        db.query(ChatbotConversation)
        .filter(
            ChatbotConversation.id == conversation_id,
            ChatbotConversation.user_id == user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found or access denied.",
        )
    return conv


def list_conversations(
    db: Session,
    user: User,
    search: Optional[str] = None,
    limit: int = 30,
    offset: int = 0,
) -> List[ConversationOut]:
    query = db.query(ChatbotConversation).filter(ChatbotConversation.user_id == user.id)
    if search and search.strip():
        query = query.filter(func.lower(ChatbotConversation.title).contains(search.strip().lower()))

    convs = (
        query.order_by(ChatbotConversation.updated_at.desc(), ChatbotConversation.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 100)))
        .all()
    )

    results: List[ConversationOut] = []
    for c in convs:
        msg_count = len(c.messages)
        last_preview = c.messages[-1].message[:90] if c.messages else None
        results.append(
            ConversationOut(
                id=c.id,
                title=c.title,
                created_at=c.created_at,
                updated_at=c.updated_at,
                message_count=msg_count,
                last_message_preview=last_preview,
            )
        )
    return results


def get_conversation_detail(db: Session, user: User, conversation_id: int) -> ConversationDetailOut:
    conv = get_user_conversation(db, user, conversation_id)
    return ConversationDetailOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[to_message_out(m) for m in conv.messages],
    )


def rename_conversation(db: Session, user: User, conversation_id: int, title: str) -> ConversationOut:
    conv = get_user_conversation(db, user, conversation_id)
    conv.title = title.strip()[:200]
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages),
        last_message_preview=conv.messages[-1].message[:90] if conv.messages else None,
    )


def delete_conversation(db: Session, user: User, conversation_id: int) -> None:
    conv = get_user_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()


def clear_conversation_messages(db: Session, user: User, conversation_id: int) -> None:
    conv = get_user_conversation(db, user, conversation_id)
    db.query(ChatbotMessage).filter(ChatbotMessage.conversation_id == conv.id).delete()
    conv.last_interaction_id = None
    conv.context_summary = None
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()


def load_bounded_history(
    db: Session,
    conversation_id: int,
    max_messages: int = 12,
) -> List[Dict[str, str]]:
    rows = (
        db.query(ChatbotMessage)
        .filter(ChatbotMessage.conversation_id == conversation_id)
        .order_by(ChatbotMessage.created_at.desc(), ChatbotMessage.id.desc())
        .limit(max_messages)
        .all()
    )
    rows.reverse()
    return [{"role": r.role, "content": r.message} for r in rows]


def save_message(
    db: Session,
    conversation: ChatbotConversation,
    role: str,
    message: str,
    structured_data: Optional[Dict[str, Any]] = None,
    intent: Optional[str] = None,
    tokens_used: Optional[int] = None,
    interaction_id: Optional[str] = None,
) -> ChatbotMessage:
    serialized = json.dumps(structured_data) if structured_data else None
    msg = ChatbotMessage(
        conversation_id=conversation.id,
        role=role,
        message=message,
        structured_data_json=serialized,
        intent=intent,
        tokens_used=tokens_used,
    )
    db.add(msg)

    # Auto-title new conversations from first user message
    if role == "user" and conversation.title == "New Chat":
        clean_title = " ".join(message.strip().split())
        conversation.title = (clean_title[:56] + "...") if len(clean_title) > 56 else clean_title

    if interaction_id:
        conversation.last_interaction_id = interaction_id

    # Preserve structured JSON context_summary when present; only set plain summary if empty
    if len(conversation.messages) >= 8 and role == "assistant" and not conversation.context_summary:
        conversation.context_summary = json.dumps(
            {"topic": conversation.title, "latest_intent": intent or "business_query"}
        )

    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(msg)
    return msg
