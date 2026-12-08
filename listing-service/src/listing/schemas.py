import uuid, re
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
from decimal import Decimal

class ListingCreate(BaseModel):
    title: str = Field(min_length=5, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal = Field(ge=0, le=1_000_000, max_digits=10, decimal_places=2)
    category: str = Field(min_length=1, max_length=30, pattern=r"^[a-z0-9_-]+$")
    condition: Literal["new", "like_new", "good", "fair"]
    model_config = ConfigDict(extra="forbid")

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v):
        if not isinstance(v, str):
            return v
        v = " ".join(v.split())
        if not v.isprintable():
            raise ValueError("Title contains invalid characters")
        return v

    @field_validator("description", mode="before")
    @classmethod
    def clean_description(cls, v):
        if not isinstance(v,str):
            return v
        if "\x00" in v:
            raise ValueError("Description contains invalid characters")
        v = re.sub(r"\n{3,}", "\n\n", v.strip())
        return v or None
class ListingEdit(ListingCreate):
    """Validated replacement of editable listing metadata."""
    pass

class ListingMediaOut(BaseModel):
    position: int
    url: str 

class ListingSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    price: Decimal
    category: str
    condition: str
    posted_at: datetime | None
    cover_url: str | None
    
class ListingOut(BaseModel):
    id: uuid.UUID
    seller_id: uuid.UUID
    seller_name: str | None
    title: str
    price: Decimal
    description: str | None
    category: str
    condition: str
    posted_at: datetime | None
    images: list[ListingMediaOut]

class ListingOwnerOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    price: Decimal
    category: str
    condition: str
    status: str
    reject_reason: str | None
    posted_at: datetime | None
    created_at: datetime
    images: list[ListingMediaOut]

class ListingsOut(BaseModel):
    items: list[ListingSummaryOut]
    next_cursor: str | None