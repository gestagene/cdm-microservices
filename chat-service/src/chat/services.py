import uuid
from datetime import datetime, timezone

from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from src.chat.exceptions import BadRequestError, NotFoundError

def conversation_id(listing_id: uuid.UUID, buyer_id: uuid.UUID) -> str:
    return f"{listing_id}_{buyer_id}"

async def get_or_create_conversation(db, listing, buyer_id: uuid.UUID, buyer_name: str) -> str:
    if buyer_id == listing.seller_id:
        raise BadRequestError("You can't message yourself")

    conv_id = conversation_id(listing.id, buyer_id)
    now = datetime.now(timezone.utc)
    
    try:
        await db.collection("conversations").document(conv_id).create({
            "participants": [str(buyer_id), str(listing.seller_id)],
             "participant_names": {
                str(buyer_id): buyer_name,
                str(listing.seller_name): listing.seller_name,
            },
            "listing_id": str(listing.id),
            "listing_title": listing.title,
            "listing_cover_url": listing.cover_url,
            "last_message": None,
            "last_message_at": now,
            "created_at": now,
        })
    except AlreadyExists:
        pass                      # second tap: same conversation, no duplicate

    return conv_id

async def _require_participant(conv_ref, user_id: uuid.UUID) -> dict:
    snap = await conv_ref.get()
    if not snap.exists or str(user_id) not in snap.get("participants"):
        # Same error for "missing" and "not yours", so IDs can't be probed
        raise NotFoundError("Conversation not found")
    return snap.to_dict()

async def list_conversations(db, user_id: uuid.UUID, limit: int = 50):
    query = (
        db.collection("conversations")
        .where(filter=FieldFilter("participants", "array_contains", str(user_id)))
        .order_by("last_message_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
    )
    return [doc async for doc in query.stream()]

async def list_messages(db, conv_id: str, user_id: uuid.UUID, limit: int, cursor: datetime | None):
    conv_ref = db.collection("conversations").document(conv_id)
    await _require_participant(conv_ref, user_id)

    query = conv_ref.collection("messages").order_by("created_at", direction=firestore.Query.DESCENDING)
    if cursor:
        query = query.start_after({"created_at": cursor})

    docs = [d async for d in query.limit(limit + 1).stream()]   # one extra tells us if there's more
    return docs[:limit], len(docs) > limit

async def send_message(db, conv_id: str, sender_id: uuid.UUID, text: str) -> tuple:
    conv_ref = db.collection("conversations").document(conv_id)
    conv = await _require_participant(conv_ref, sender_id)

    now = datetime.now(timezone.utc)      # one writer (this server), so no client clock issues
    msg_ref = conv_ref.collection("messages").document()
    data = {"sender_id": str(sender_id), "text": text, "created_at": now}

    batch = db.batch()
    batch.set(msg_ref, data)
    batch.update(conv_ref, {"last_message": text[:100], "last_message_at": now})
    await batch.commit()                  # message and inbox preview succeed or fail together

    return {"id": msg_ref.id, **data}, conv["participants"]