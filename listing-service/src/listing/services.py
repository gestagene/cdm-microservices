import base64, uuid
from datetime import datetime

from sqlalchemy import select, tuple_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from src.listing.models import Listing, ListingMedia, Category
from src.listing.storage import ImageStore
from src.listing.schemas import ListingsOut, ListingUpdate
from src.listing.mappers import to_summary
from src.listing.exceptions import BadRequestError, ListingNotFoundError, ConflictError

async def create_listing(
        session: AsyncSession,
        store: ImageStore,
        seller_id: uuid.UUID,
        seller_name: str,
        data: dict,
        images: list[bytes]
) -> Listing:
    category = await session.scalar(
        select(Category).where(Category.slug == data["category"], Category.is_active.is_(True))
    )

    if category is None:
        raise BadRequestError("Unknown Category")

    listing_id = uuid.uuid4()
    keys: list[str] = []

    try:
        for img in images:
            key = f"listings/{listing_id}/{uuid.uuid4()}.jpg"
            await store.put(key, img, "image/jpeg")
            keys.append(key)

        listing = Listing(id=listing_id, seller_id=seller_id, seller_name=seller_name, **data)
        listing.media = [
            ListingMedia(storage_key=k, position=i) for i, k in enumerate(keys)
        ]
        session.add(listing)
        await session.commit()

    except Exception:
        await session.rollback()
        for key in keys: # Don't leave orphans in quarantine                
            try:
                await store.delete(key)
            except Exception:
                pass    # Cleanup must not mask the original error
        raise

    result = await session.execute(
        select(Listing)
        .where(Listing.id == listing_id)
        .options(selectinload(Listing.media))
    )
    return result.scalar_one()

def encode_cursor(posted_at: datetime, id_: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{posted_at.isoformat()}|{id_}".encode()).decode()

def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try: # Timestamp and id
        ts, id_ = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(ts), uuid.UUID(id_)
    except Exception as exc:
        raise BadRequestError("Invalid cursor") from exc

async def list_active(session: AsyncSession, store: ImageStore, limit: int, cursor: str | None) -> ListingsOut:
    # Query builder 
    stmt = (
        select(Listing)
        .where(Listing.status == "active")
        .order_by(Listing.posted_at.desc(), Listing.id.desc())
        .limit(limit + 1)
        .options(selectinload(Listing.media))
    )   

    if cursor:
        ts, id_ = decode_cursor(cursor)
        stmt = stmt.where(tuple_(Listing.posted_at, Listing.id) < (ts, id_))

    result = await session.scalars(stmt)
    rows = list(result.all())
    has_more = len(rows) > limit
    rows = rows[:limit]

    next_cursor = None
    if has_more:
        last = rows[-1]
        if last.posted_at is None: 
            raise RuntimeError("active listing without posted_at")
        next_cursor = encode_cursor(last.posted_at, last.id)

    return ListingsOut(
        items=[to_summary(r, store) for r in rows],
        next_cursor=next_cursor,
    )

async def get_active_listing(session: AsyncSession, listing_id: uuid.UUID, ) -> Listing:
    listing = await session.scalar(
        select(Listing)
        .where(Listing.id == listing_id, Listing.status == "active")
        .options(selectinload(Listing.media))
    )
    if listing is None:
        raise ListingNotFoundError()
    return listing

async def mark_sold(session: AsyncSession, listing_id: uuid.UUID, seller_id: uuid.UUID) -> Listing:
    stmt = (
        select(Listing)
        .where(Listing.id == listing_id, Listing.seller_id == seller_id)
        .options(selectinload(Listing.media))
        .execution_options(populate_existing=True)
    )
    listing = await session.scalar(stmt)

    if listing is None:
        raise ListingNotFoundError()
    if listing.status == "sold":
        return listing
    if listing.status != "active":
        raise ConflictError("Only active listings can be marked as sold")

    listing.status = "sold"

    await session.commit()

    result = await session.execute(stmt)
    return result.scalar_one()

async def edit_listing(session: AsyncSession, listing_id: uuid.UUID, seller_id: uuid.UUID, data: ListingUpdate) -> Listing:
    stmt = (
        select(Listing)
        .where(Listing.id == listing_id, Listing.seller_id == seller_id)
        .options(selectinload(Listing.media))
        .with_for_update()
    )

    listing = await session.scalar(stmt)

    if listing is None:
        raise ListingNotFoundError()

    if listing.status == "sold":
        raise BadRequestError("You can't edit listings marked as sold")

    if listing.status != "active":
        raise BadRequestError("Only active listings can be edited")

    category = await session.scalar(
        select(Category)
        .where(Category.slug == data.category,
               Category.is_active.is_(True))
               )

    if category is None:
        raise BadRequestError("Unknown Category")

    listing.title = data.title
    listing.description = data.description
    listing.price = data.price
    listing.category = data.category
    listing.condition = data.condition

    await session.commit()

    result = await session.execute(stmt)
    return result.scalar_one()

async def remove_listing(session: AsyncSession, listing_id: uuid.UUID, seller_id: uuid.UUID) -> None:
    listing = await session.scalar(
        select(Listing)
        .where(Listing.id == listing_id, Listing.seller_id == seller_id)
        .with_for_update()
    )
    if listing is None or listing.status == "removed":
        raise ListingNotFoundError()
    if listing.status == "sold":
        raise ConflictError("Sold listings can't be deleted")

    listing.status = "removed"
   
    await session.commit()