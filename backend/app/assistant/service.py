from __future__ import annotations

import asyncio
from collections import defaultdict, deque
import json
import time
from typing import Any, AsyncGenerator, Callable, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.assistant.orchestrator import UniversalOrchestrator, build_follow_ups
from app.assistant.schemas import ChatResponse
from app.core.config import get_settings
from app.models.business import User

# Sliding window per-user rate limiter
_RATE_BUCKETS: Dict[int, deque] = defaultdict(deque)
_ORCHESTRATOR = UniversalOrchestrator()


def check_rate_limit(user_id: int) -> None:
    settings = get_settings()
    limit = settings.CHAT_RATE_LIMIT_PER_MINUTE
    now = time.time()
    bucket = _RATE_BUCKETS[user_id]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({limit} chat requests per minute). Please wait briefly.",
        )
    bucket.append(now)


def process_chat_message(
    db: Session,
    user: User,
    message_text: str,
    conversation_id: Optional[int] = None,
    on_progress: Optional[Callable[[str], None]] = None,
    images: Optional[list] = None,
) -> ChatResponse:
    """Rate-limited entrypoint delegating to UniversalOrchestrator."""
    check_rate_limit(user.id)
    return _ORCHESTRATOR.run(
        db=db,
        user=user,
        message_text=message_text,
        conversation_id=conversation_id,
        on_progress=on_progress,
        images=images,
    )


async def stream_chat_response(
    db: Session,
    user: User,
    message_text: str,
    conversation_id: Optional[int] = None,
    images: Optional[list] = None,
) -> AsyncGenerator[str, None]:
    """Server-Sent Events (SSE) generator emitting real backend progress stages and progressive response deltas."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()

    def _emit_stage(stage: str) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, {"type": "status", "stage": stage})

    def _worker() -> None:
        try:
            res = process_chat_message(
                db=db,
                user=user,
                message_text=message_text,
                conversation_id=conversation_id,
                on_progress=_emit_stage,
                images=images,
            )
            loop.call_soon_threadsafe(queue.put_nowait, {"type": "result", "data": res})
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, {"type": "error", "error": exc})

    worker_task = asyncio.create_task(asyncio.to_thread(_worker))

    result: Optional[ChatResponse] = None
    last_stage: Optional[str] = None
    while True:
        item = await queue.get()
        if item["type"] == "status":
            if item["stage"] != last_stage:
                last_stage = item["stage"]
                yield f"event: status\ndata: {json.dumps({'stage': item['stage']})}\n\n"
        elif item["type"] == "error":
            await worker_task
            raise item["error"]
        elif item["type"] == "result":
            result = item["data"]
            break

    await worker_task
    assert result is not None

    yield f"event: meta\ndata: {json.dumps({'conversation_id': result.conversation_id, 'conversation_title': result.conversation_title, 'user_message': result.user_message.model_dump(mode='json')})}\n\n"

    full_text = result.assistant_message.message
    words = full_text.split(" ")
    chunk_size = 6
    for idx in range(0, len(words), chunk_size):
        piece = " ".join(words[idx : idx + chunk_size])
        if idx + chunk_size < len(words):
            piece += " "
        yield f"event: delta\ndata: {json.dumps({'text': piece})}\n\n"
        await asyncio.sleep(0.01)

    yield f"event: done\ndata: {json.dumps({'assistant_message': result.assistant_message.model_dump(mode='json')})}\n\n"
