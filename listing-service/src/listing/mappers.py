from src.listing.models import Listing
from src.listing.storage import ImageStore
from src.listing.schemas import (
    ListingMediaOut,
    ListingSummaryOut,
    ListingOut,
    ListingOwnerOut,
)


def _images(
    listing: Listing,
    store: ImageStore,
    *,
    owner_view: bool = False,
) -> list[ListingMediaOut]:

    allowed_statuses = (
        {"active", "sold"}
        if owner_view
        else {"active"}
    )

    if listing.status not in allowed_statuses:
        return []

    return [
        ListingMediaOut(
            position=m.position,
            url=store.url(m.storage_key),
        )
        for m in listing.media
        if m.moderation_status == "approved"
    ]


def to_summary(
    listing: Listing,
    store: ImageStore,
) -> ListingSummaryOut:

    images = _images(listing, store)

    return ListingSummaryOut(
        id=listing.id,
        title=listing.title,
        price=listing.price,
        category=listing.category,
        condition=listing.condition,
        posted_at=listing.posted_at,
        cover_url=images[0].url if images else None,
    )


def to_details(
    listing: Listing,
    store: ImageStore,
) -> ListingOut:

    return ListingOut(
        id=listing.id,
        seller_id=listing.seller_id,
        seller_name=listing.seller_name,
        title=listing.title,
        price=listing.price,
        description=listing.description,
        category=listing.category,
        condition=listing.condition,
        posted_at=listing.posted_at,
        images=_images(listing, store),
    )


def to_owner(
    listing: Listing,
    store: ImageStore,
) -> ListingOwnerOut:

    return ListingOwnerOut(
        id=listing.id,
        title=listing.title,
        price=listing.price,
        description=listing.description,
        category=listing.category,
        condition=listing.condition,
        status=listing.status,
        reject_reason=listing.reject_reason,
        posted_at=listing.posted_at,
        created_at=listing.created_at,
        images=_images(
            listing,
            store,
            owner_view=True,
        ),
    )