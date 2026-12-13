from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional
from pydantic import AfterValidator, BaseModel, Field


def _ensure_utc(dt: datetime) -> datetime:
    """Ensure SQLite-stripped naive UTC datetimes carry explicit UTC tzinfo in API responses."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


UtcDatetime = Annotated[datetime, AfterValidator(_ensure_utc)]


class ImageAttachmentIn(BaseModel):
    data_base64: str = Field(..., min_length=16, max_length=6_000_000)
    mime_type: Literal["image/png", "image/jpeg", "image/webp", "image/gif"] = "image/jpeg"
    filename: Optional[str] = Field(default=None, max_length=180)


class ChatRequest(BaseModel):
    conversation_id: Optional[int] = None
    message: str = Field(default="", max_length=2000)
    images: List[ImageAttachmentIn] = Field(default_factory=list, max_length=3)


class RetryRequest(BaseModel):
    conversation_id: int
    message_id: Optional[int] = None


class TablePayload(BaseModel):
    title: str
    columns: List[str]
    rows: List[List[Any]]


class ChartDataset(BaseModel):
    label: str
    data: List[float]
    borderColor: Optional[str] = None
    backgroundColor: Optional[Any] = None
    tension: Optional[float] = None
    fill: Optional[bool] = None


class ChartPayload(BaseModel):
    title: str
    chart_type: Literal["line", "bar", "doughnut"] = "bar"
    labels: List[str]
    datasets: List[ChartDataset]


class CitationItem(BaseModel):
    title: str
    source_name: str
    url: str
    findings: str
    published_at: Optional[str] = None
    retrieved_at: str
    geographic_coverage: Optional[str] = None
    data_period: Optional[str] = None


class ProductOpportunityCard(BaseModel):
    name: str
    category: str
    opportunity_score: float
    confidence: Literal["High", "Medium", "Low"] = "Medium"
    estimated_demand: str
    competition: str
    wholesale_price_range: str
    selling_price_range: str
    margin_potential: str
    investment_required: str
    sourcing_difficulty: str
    risk_level: str
    market_evidence: str
    score_breakdown: Dict[str, float] = {}
    target_customers: Optional[str] = None
    advantages: List[str] = []
    disadvantages: List[str] = []
    trend_signal: Optional[str] = None
    image_url: Optional[str] = None


class CompetitorCardItem(BaseModel):
    competitor_name: str
    product: str
    listed_price: str = "Check listing"
    price_value: Optional[float] = None
    features: List[str] = []
    listing_url: str
    customer_feedback: Optional[str] = None
    advantages: List[str] = []
    weaknesses: List[str] = []
    source_name: str = "Amazon India"


class SupplierCardItem(BaseModel):
    supplier_name: str
    product: str
    location: str = "India"
    listed_price: str = "Ask supplier"
    price_numeric: Optional[float] = None
    moq: str = "Not listed"
    website: Optional[str] = None
    contact_info: Optional[str] = None
    source_url: Optional[str] = None
    source_name: str = "ExportersIndia"
    verification_status: str = "Listed"
    availability: Optional[str] = None
    shipping_info: Optional[str] = None
    reputation_indicators: Optional[str] = None


class ActionLinkItem(BaseModel):
    label: str
    url: str
    description: Optional[str] = None
    external: bool = False


class StructuredAssistantData(BaseModel):
    tables: List[TablePayload] = []
    charts: List[ChartPayload] = []
    citations: List[CitationItem] = []
    product_cards: List[ProductOpportunityCard] = []
    competitor_cards: List[CompetitorCardItem] = []
    supplier_cards: List[SupplierCardItem] = []
    action_links: List[ActionLinkItem] = []
    redirect_to: Optional[str] = None
    sources: List[str] = []
    follow_ups: List[str] = []
    kpis: List[Dict[str, Any]] = []
    attachments: List[Dict[str, Any]] = []
    generated_images: List[Dict[str, Any]] = []
    mode: str = "gemini"  # 'gemini' | 'fallback' | 'local_bi'
    model_used: Optional[str] = None
    latency_ms: Optional[int] = None
    warning: Optional[str] = None


class MessageOut(BaseModel):
    id: int
    conversation_id: int
    role: str
    message: str
    structured_data: Optional[StructuredAssistantData] = None
    intent: Optional[str] = None
    tokens_used: Optional[int] = None
    created_at: UtcDatetime


class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    message_count: int = 0
    last_message_preview: Optional[str] = None


class ConversationDetailOut(BaseModel):
    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime
    messages: List[MessageOut] = []


class ConversationCreate(BaseModel):
    title: Optional[str] = Field(default="New Chat", min_length=1, max_length=200)


class ConversationUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class ChatResponse(BaseModel):
    conversation_id: int
    conversation_title: str
    user_message: MessageOut
    assistant_message: MessageOut


class SavedProductCreate(BaseModel):
    conversation_id: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=120)
    opportunity_score: float = 0.0
    confidence: str = "Medium"
    wholesale_price_range: Optional[str] = None
    selling_price_range: Optional[str] = None
    margin_potential: Optional[str] = None
    investment_required: Optional[str] = None
    estimated_demand: Optional[str] = None
    risk_level: Optional[str] = None
    notes: Optional[str] = None


class SavedProductOut(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    name: str
    category: str
    opportunity_score: float
    confidence: str
    wholesale_price_range: Optional[str] = None
    selling_price_range: Optional[str] = None
    margin_potential: Optional[str] = None
    investment_required: Optional[str] = None
    estimated_demand: Optional[str] = None
    risk_level: Optional[str] = None
    notes: Optional[str] = None
    created_at: UtcDatetime


class ResearchSourceOut(BaseModel):
    id: int
    title: str
    source_name: str
    url: str
    findings: Optional[str] = None
    published_at: Optional[str] = None
    retrieved_at: str


class ResearchReportCreate(BaseModel):
    conversation_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=220)
    summary: Optional[str] = None
    report_markdown: str = Field(..., min_length=1)
    structured_data: Optional[StructuredAssistantData] = None


class ResearchReportOut(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    title: str
    summary: str
    report_markdown: str
    structured_data: Optional[StructuredAssistantData] = None
    sources: List[ResearchSourceOut] = []
    created_at: UtcDatetime


class SavedSupplierCreate(BaseModel):
    conversation_id: Optional[int] = None
    supplier_name: str = Field(..., min_length=1, max_length=200)
    product: str = Field(..., min_length=1, max_length=220)
    location: Optional[str] = None
    listed_price: Optional[str] = None
    moq: Optional[str] = None
    website: Optional[str] = None
    contact_info: Optional[str] = None
    source_url: Optional[str] = None
    source_name: str = "ExportersIndia"
    verification_status: Optional[str] = None
    notes: Optional[str] = None


class SavedSupplierOut(BaseModel):
    id: int
    conversation_id: Optional[int] = None
    supplier_name: str
    product: str
    location: Optional[str] = None
    listed_price: Optional[str] = None
    moq: Optional[str] = None
    website: Optional[str] = None
    contact_info: Optional[str] = None
    source_url: Optional[str] = None
    source_name: str
    verification_status: Optional[str] = None
    notes: Optional[str] = None
    created_at: UtcDatetime
