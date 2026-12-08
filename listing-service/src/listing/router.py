import asyncio
import uuid

from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Query,
    Response,
    UploadFile,
)

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.auth import (
    CurrentUser,
    get_current_user,
    require_verified,
)

from src.core.db import get_db

from src.listing.exceptions import ForbiddenError

from src.listing.dependencies import (
    get_image_store,
    read_images,
    listing_form,
)

from src.listing.images import normalize_image

from src.listing.models import Listing

from src.listing.mappers import (
    to_details,
    to_owner,
    to_summary,
)

from src.listing.schemas import (
    ListingsOut,
    ListingOut,
    ListingOwnerOut,
    ListingCreate,
    ListingEdit,
    ListingSummaryOut,
)

from src.listing.services import (
    create_listing,
    list_active,
    get_active_listing,
    edit_listing,
    mark_listing_as_sold,
    remove_listing,
)

from src.listing.storage import ImageStore

from src.moderation.services import moderate_listing


router = APIRouter()


# ---------- CREATE LISTING ----------

@router.post(
    "",
    response_model=ListingOwnerOut,
    status_code=202,
)
async def create_listing_route(
    background: BackgroundTasks,
    data: Annotated[
        ListingCreate,
        Depends(listing_form),
    ],
    images: Annotated[
        list[UploadFile],
        File(),
    ],
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    user: Annotated[
        CurrentUser,
        Depends(require_verified),
    ],
    store: Annotated[
        ImageStore,
        Depends(get_image_store),
    ],
):

    if not user.id_verified:
        raise ForbiddenError(
            "Verify your student ID before posting"
        )

    raw = await read_images(images)

    processed = [
        await asyncio.to_thread(
            normalize_image,
            image,
        )
        for image in raw
    ]

    listing = await create_listing(
        session,
        store,
        user.id,
        user.username,
        data.model_dump(),
        processed,
    )

    background.add_task(
        moderate_listing,
        listing.id,
    )

    return to_owner(listing, store)


# ---------- PUBLIC MARKETPLACE FEED ----------

@router.get(
    "",
    response_model=ListingsOut,
)
async def feed(
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
    limit: int = Query(
        20,
        ge=1,
        le=50,
    ),
    cursor: str | None = None,
):

    return await list_active(
        session,
        store,
        limit,
        cursor,
    )


# ---------- MY LISTINGS ----------

@router.get(
    "/my-listings",
    response_model=list[ListingOwnerOut],
)
async def my_listings(
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
    user: CurrentUser = Depends(get_current_user),
):

    rows = await session.scalars(
        select(Listing)
        .where(
            Listing.seller_id == user.id
        )
        .order_by(
            Listing.created_at.desc()
        )
        .options(
            selectinload(Listing.media)
        )
    )

    return [
        to_owner(listing, store)
        for listing in rows
    ]


# ---------- PUBLIC LISTING DETAILS ----------

@router.get(
    "/{listing_id}",
    response_model=ListingOut,
)
async def listing_detail(
    listing_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
):

    listing = await get_active_listing(
        session,
        listing_id,
    )

    return to_details(
        listing,
        store,
    )


# ---------- LISTING SUMMARY ----------

@router.get(
    "/{listing_id}/summary",
    response_model=ListingSummaryOut,
)
async def listing_summary(
    listing_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
):

    listing = await get_active_listing(
        session,
        listing_id,
    )

    return to_summary(
        listing,
        store,
    )


# ---------- EDIT LISTING ----------

@router.patch(
    "/{listing_id}/edit",
    response_model=ListingOwnerOut,
)
async def edit_listing_route(
    listing_id: uuid.UUID,
    data: ListingEdit,
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
    user: CurrentUser = Depends(require_verified),
):

    try:
        listing = await edit_listing(
            session,
            listing_id,
            user.id,
            data.model_dump(),
        )

        response = to_owner(
            listing,
            store,
        )

        await session.commit()

        return response

    except Exception:
        await session.rollback()
        raise


# ---------- MARK AS SOLD ----------

@router.patch(
    "/{listing_id}",
    response_model=ListingOwnerOut,
)
async def sold_listing(
    listing_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    store: ImageStore = Depends(get_image_store),
    user: CurrentUser = Depends(get_current_user),
):

    try:
        listing = await mark_listing_as_sold(
            session,
            listing_id,
            user.id,
        )

        response = to_owner(
            listing,
            store,
        )

        await session.commit()

        return response

    except Exception:
        await session.rollback()
        raise


# ---------- DELETE LISTING ----------

@router.delete(
    "/{listing_id}",
    status_code=204,
    response_class=Response,
)
async def delete_listing_route(
    listing_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):

    try:
        await remove_listing(
            session,
            listing_id,
            user.id,
        )

        await session.commit()

        return Response(
            status_code=204,
        )

    except Exception:
        await session.rollback()
        raise