from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ChatbotConversation(Base):
    __tablename__ = "chatbot_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False, default="New Chat")
    last_interaction_id = Column(String(180), nullable=True)
    context_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("idx_chatbot_conv_user_updated", "user_id", "updated_at"),
    )

    user = relationship("User", back_populates="conversations")
    messages = relationship(
        "ChatbotMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatbotMessage.created_at",
    )


class ChatbotMessage(Base):
    __tablename__ = "chatbot_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        Integer,
        ForeignKey("chatbot_conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    role = Column(String(24), nullable=False)  # 'user' | 'assistant'
    message = Column(Text, nullable=False)
    structured_data_json = Column(Text, nullable=True)
    intent = Column(String(80), nullable=True)
    tokens_used = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        Index("idx_chatbot_msg_conv_created", "conversation_id", "created_at"),
    )

    conversation = relationship("ChatbotConversation", back_populates="messages")


class SavedProduct(Base):
    __tablename__ = "saved_products"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(Integer, ForeignKey("chatbot_conversations.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(200), nullable=False)
    category = Column(String(120), nullable=False)
    opportunity_score = Column(Float, nullable=False, default=0.0)
    confidence = Column(String(24), nullable=False, default="Medium")
    wholesale_price_range = Column(String(120), nullable=True)
    selling_price_range = Column(String(120), nullable=True)
    margin_potential = Column(String(120), nullable=True)
    investment_required = Column(String(120), nullable=True)
    estimated_demand = Column(String(300), nullable=True)
    risk_level = Column(String(300), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        Index("idx_saved_products_user", "user_id", "created_at"),
    )


class ResearchReport(Base):
    __tablename__ = "research_reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(Integer, ForeignKey("chatbot_conversations.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(220), nullable=False)
    summary = Column(Text, nullable=False)
    report_markdown = Column(Text, nullable=False)
    structured_data_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        Index("idx_research_reports_user", "user_id", "created_at"),
    )

    sources = relationship(
        "ResearchSource",
        back_populates="report",
        cascade="all, delete-orphan",
    )


class ResearchSource(Base):
    __tablename__ = "research_sources"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    source_name = Column(String(120), nullable=False)
    url = Column(String(500), nullable=False)
    findings = Column(Text, nullable=True)
    published_at = Column(String(80), nullable=True)
    retrieved_at = Column(String(80), nullable=False)

    report = relationship("ResearchReport", back_populates="sources")


class SavedSupplier(Base):
    __tablename__ = "saved_suppliers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(Integer, ForeignKey("chatbot_conversations.id", ondelete="SET NULL"), nullable=True)
    supplier_name = Column(String(200), nullable=False)
    product = Column(String(220), nullable=False)
    location = Column(String(180), nullable=True)
    listed_price = Column(String(120), nullable=True)
    moq = Column(String(120), nullable=True)
    website = Column(String(300), nullable=True)
    contact_info = Column(String(220), nullable=True)
    source_url = Column(String(500), nullable=True)
    source_name = Column(String(120), nullable=False, default="ExportersIndia")
    verification_status = Column(String(160), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        Index("idx_saved_suppliers_user", "user_id", "created_at"),
    )
