import asyncio, time, uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, BackgroundTasks

from src.chat.realtime import manager

from src.core.auth import CurrentUser, get_current_user, authenticate_token, require_verified
from src.core.firestore import get_firestore
from src.chat.exceptions import ApplicationException
from src.chat import services
from src.chat.listing_client import fetch_listing
from src.chat.mappers import to_conversation, to_message
from src.chat.schemas import ConversationOut, MessageCreate, MessageOut, MessagesOut, StartConversation

router = APIRouter()

@router.websocket("/ws")
async def chat_ws(ws: WebSocket):
    await ws.accept()

    # 1. The first message must be {"type": "auth", "token": "..."} within 10 seconds
    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=10)
        if first.get("type") != "auth":
            raise ValueError("expected auth")
        user, exp = authenticate_token(first["token"])
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError, KeyError, ApplicationException):
        await ws.close(code=4401)          # custom code: unauthorized
        return

    manager.add(user.id, ws)
    await ws.send_json({"type": "ready"})

    # 2. Stay open until the client leaves or the token expires
    try:
        while True:
            remaining = exp - time.time()
            if remaining <= 0:
                await ws.close(code=4401)
                break
            try:
                text = await asyncio.wait_for(ws.receive_text(), timeout=remaining)
            except asyncio.TimeoutError:
                await ws.close(code=4401)  # token expired, client reconnects with a fresh one
                break
            if text == "ping":
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        manager.remove(user.id, ws)

@router.post("/conversations", response_model=ConversationOut)
async def start_conversation(
    body: StartConversation,
    user: CurrentUser = Depends(require_verified),
    db=Depends(get_firestore),
):
    listing = await fetch_listing(body.listing_id)
    conv_id = await services.get_or_create_conversation(db, listing, user.id, user.username)
    snap = await db.collection("conversations").document(conv_id).get()
    return to_conversation(snap, user.id)


@router.get("/conversations", response_model=list[ConversationOut])
async def inbox(
    user: CurrentUser = Depends(get_current_user),
    db=Depends(get_firestore),
):
    docs = await services.list_conversations(db, user.id)
    return [to_conversation(d, user.id) for d in docs]


@router.get("/conversations/{conversation_id}/messages", response_model=MessagesOut)
async def history(
    conversation_id: str,
    limit: int = Query(30, ge=1, le=100),
    cursor: datetime | None = None,
    user: CurrentUser = Depends(get_current_user),
    db=Depends(get_firestore),
):
    docs, has_more = await services.list_messages(db, conversation_id, user.id, limit, cursor)
    items = [to_message(d) for d in docs]
    return MessagesOut(items=items, next_cursor=items[-1].created_at if has_more else None)


@router.post("/conversations/{conversation_id}/messages", response_model=MessageOut, status_code=201)
async def post_message(
    conversation_id: str,
    background: BackgroundTasks,
    body: MessageCreate,
    user: CurrentUser = Depends(require_verified),
    db=Depends(get_firestore),
):
    msg, participants = await services.send_message(db, conversation_id, user.id, body.text)
    out = MessageOut(**msg)

    payload = {
        "type": "message",
        "conversation_id": conversation_id,
        "message": out.model_dump(mode="json"),
    }

    for p in participants:                                  # includes the sender's other devices
        background.add_task(manager.send_to, uuid.UUID(p), payload)
    return out