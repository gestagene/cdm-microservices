import uuid

from src.chat.schemas import ConversationOut, MessageOut

def to_conversation(doc, me: uuid.UUID) -> ConversationOut:
    d = doc.to_dict()
    other = next(p for p in d["participants"] if p != str(me))
    return ConversationOut(
        id=doc.id,
        listing_id=d["listing_id"],
        listing_title=d["listing_title"],
        listing_cover_url=d.get("listing_cover_url"),
        other_user_id=other,
        other_user_name=d["participant_names"].get(other, "Unknown"),
        last_message=d["last_message"],
        last_message_at=d["last_message_at"],
    )

def to_message(doc) -> MessageOut:
    d = doc.to_dict()
    return MessageOut(id=doc.id, sender_id=d["sender_id"], text=d["text"], created_at=d["created_at"])