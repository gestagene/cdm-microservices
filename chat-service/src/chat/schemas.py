import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class StartConversation(BaseModel):
    listing_id: uuid.UUID

class ConversationOut(BaseModel):
    id: str
    listing_id: uuid.UUID
    listing_title: str
    other_user_id: uuid.UUID
    other_user_name: str
    listing_cover_url: str
    last_message: str | None
    last_message_at: datetime

class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text", mode="before")
    @classmethod
    def clean(cls, v):
        if not isinstance(v, str):
            return v
        v = v.replace("\r\n", "\n").strip()
        if "\x00" in v:
            raise ValueError("Message contains invalid characters")
        return v

class MessageOut(BaseModel):
    id: str
    sender_id: uuid.UUID
    text: str
    created_at: datetime

class MessagesOut(BaseModel):
    items: list[MessageOut]          # newest first; the client reverses for display
    next_cursor: datetime | None     # pass back as ?cursor= for older messages