from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.assistant.conversation_service import (
    clear_conversation_messages,
    create_conversation,
    delete_conversation,
    get_conversation_detail,
    get_user_conversation,
    list_conversations,
    rename_conversation,
    to_message_out,
)
from app.assistant.research_repository import (
    delete_research_report,
    delete_saved_product,
    delete_saved_supplier,
    list_research_reports,
    list_saved_products,
    list_saved_suppliers,
    save_product_for_user,
    save_research_report,
    save_supplier_for_user,
)
from app.assistant.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationDetailOut,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
    ResearchReportCreate,
    ResearchReportOut,
    SavedProductCreate,
    SavedProductOut,
    SavedSupplierCreate,
    SavedSupplierOut,
)
from app.assistant.service import process_chat_message, stream_chat_response
from app.assistant.tools import TOOL_DECLARATIONS
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import require_permission
from app.models.business import User

router = APIRouter(prefix="/api/assistant", tags=["DemandFlow Copilot"])


@router.get("/status")
def assistant_status(
    current_user: User = Depends(require_permission("use_copilot")),
):
    settings = get_settings()
    return {
        "gemini_configured": bool((settings.GEMINI_API_KEY or "").strip()),
        "gemini_model": settings.GEMINI_MODEL,
        "tools_count": len(TOOL_DECLARATIONS),
        "tools": [t["name"] for t in TOOL_DECLARATIONS],
        "user_role": current_user.role,
    }


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(
    payload: ChatRequest,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return process_chat_message(
        db=db,
        user=current_user,
        message_text=payload.message,
        conversation_id=payload.conversation_id,
        images=[img.model_dump() for img in payload.images],
    )


@router.post("/chat/stream")
async def chat_stream_endpoint(
    payload: ChatRequest,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return StreamingResponse(
        stream_chat_response(
            db=db,
            user=current_user,
            message_text=payload.message,
            conversation_id=payload.conversation_id,
            images=[img.model_dump() for img in payload.images],
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation_endpoint(
    payload: ConversationCreate,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    conv = create_conversation(db, current_user, title=payload.title or "New Chat")
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
        last_message_preview=None,
    )


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations_endpoint(
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return list_conversations(db, current_user, search=search, limit=limit, offset=offset)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation_endpoint(
    conversation_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return get_conversation_detail(db, current_user, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
def rename_conversation_endpoint(
    conversation_id: int,
    payload: ConversationUpdate,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return rename_conversation(db, current_user, conversation_id, payload.title)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation_endpoint(
    conversation_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    delete_conversation(db, current_user, conversation_id)


@router.delete("/conversations/{conversation_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_messages_endpoint(
    conversation_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    clear_conversation_messages(db, current_user, conversation_id)


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageOut])
def get_messages_endpoint(
    conversation_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    conv = get_user_conversation(db, current_user, conversation_id)
    return [to_message_out(m) for m in conv.messages]


@router.get("/saved-products", response_model=List[SavedProductOut])
def list_saved_products_endpoint(
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return list_saved_products(db, current_user)


@router.post("/saved-products", response_model=SavedProductOut, status_code=status.HTTP_201_CREATED)
def save_product_endpoint(
    payload: SavedProductCreate,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return save_product_for_user(db, current_user, payload)


@router.delete("/saved-products/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_product_endpoint(
    item_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    delete_saved_product(db, current_user, item_id)


@router.get("/reports", response_model=List[ResearchReportOut])
def list_reports_endpoint(
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return list_research_reports(db, current_user)


@router.post("/reports", response_model=ResearchReportOut, status_code=status.HTTP_201_CREATED)
def save_report_endpoint(
    payload: ResearchReportCreate,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return save_research_report(db, current_user, payload)


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_endpoint(
    report_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    delete_research_report(db, current_user, report_id)


@router.get("/saved-suppliers", response_model=List[SavedSupplierOut])
def list_saved_suppliers_endpoint(
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return list_saved_suppliers(db, current_user)


@router.post("/saved-suppliers", response_model=SavedSupplierOut, status_code=status.HTTP_201_CREATED)
def save_supplier_endpoint(
    payload: SavedSupplierCreate,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    return save_supplier_for_user(db, current_user, payload)


@router.delete("/saved-suppliers/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_supplier_endpoint(
    item_id: int,
    current_user: User = Depends(require_permission("use_copilot")),
    db: Session = Depends(get_db),
):
    delete_saved_supplier(db, current_user, item_id)
