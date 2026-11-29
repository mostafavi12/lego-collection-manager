"""Shared set gallery: up to 5 images per catalog set (Rebrickable primary + user uploads)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CatalogSet, CatalogSetImage, utc_now
from app.services.image_blob import ImageBlobError, StoredImage, validate_image_upload
from app.services.image_urls import catalog_set_gallery_image_url, catalog_set_image_url

MAX_CATALOG_SET_IMAGES = 5
SOURCE_REBRICKABLE = "rebrickable"
SOURCE_USER = "user"


def list_catalog_set_images(
    session: Session, catalog_set_id: int
) -> list[CatalogSetImage]:
    return list(
        session.scalars(
            select(CatalogSetImage)
            .where(CatalogSetImage.catalog_set_id == catalog_set_id)
            .order_by(CatalogSetImage.position)
        ).all()
    )


def get_catalog_set_image_row(
    session: Session, catalog_set_id: int, image_id: int
) -> CatalogSetImage | None:
    return session.scalar(
        select(CatalogSetImage).where(
            CatalogSetImage.id == image_id,
            CatalogSetImage.catalog_set_id == catalog_set_id,
        )
    )


def get_rebrickable_primary(
    session: Session, catalog_set_id: int
) -> CatalogSetImage | None:
    return session.scalar(
        select(CatalogSetImage).where(
            CatalogSetImage.catalog_set_id == catalog_set_id,
            CatalogSetImage.source == SOURCE_REBRICKABLE,
        )
    )


def get_primary_image(
    session: Session, catalog_set_id: int
) -> CatalogSetImage | None:
    return session.scalar(
        select(CatalogSetImage)
        .where(CatalogSetImage.catalog_set_id == catalog_set_id)
        .order_by(CatalogSetImage.position)
        .limit(1)
    )


def gallery_has_images(session: Session, catalog_set_id: int) -> bool:
    return get_primary_image(session, catalog_set_id) is not None


def stored_from_row(row: CatalogSetImage) -> StoredImage:
    return StoredImage(content=row.image_blob, content_type=row.image_content_type)


def resolve_primary_image_url(
    session: Session, catalog_set_id: int
) -> str | None:
    primary = get_primary_image(session, catalog_set_id)
    if primary is None:
        return None
    return catalog_set_image_url(catalog_set_id)


def image_item_url(catalog_set_id: int, image_id: int) -> str:
    return catalog_set_gallery_image_url(catalog_set_id, image_id)


def _ensure_catalog(session: Session, catalog_set_id: int) -> CatalogSet:
    catalog = session.get(CatalogSet, catalog_set_id)
    if catalog is None:
        raise ImageBlobError("Catalog set not found", status_code=404)
    return catalog


def _renumber(session: Session, catalog_set_id: int) -> list[CatalogSetImage]:
    rows = list_catalog_set_images(session, catalog_set_id)
    for index, row in enumerate(rows):
        row.position = index
    session.flush()
    return rows


def _mirror_primary_to_catalog_set(
    session: Session, catalog_set: CatalogSet
) -> None:
    """Keep legacy catalog_sets.image_blob in sync with gallery primary."""
    primary = get_primary_image(session, catalog_set.id)
    if primary is None:
        catalog_set.image_blob = None
        catalog_set.image_content_type = None
        catalog_set.image_byte_size = None
    else:
        catalog_set.image_blob = primary.image_blob
        catalog_set.image_content_type = primary.image_content_type
        catalog_set.image_byte_size = primary.image_byte_size
    session.flush()


def _apply_bytes(row: CatalogSetImage, *, content: bytes, content_type: str) -> None:
    normalized = validate_image_upload(content, content_type)
    row.image_blob = content
    row.image_content_type = normalized
    row.image_byte_size = len(content)
    row.updated_at = utc_now()


def upsert_rebrickable_primary_image(
    session: Session,
    catalog_set_id: int,
    *,
    content: bytes,
    content_type: str,
) -> CatalogSetImage:
    """Replace existing Rebrickable primary in place, or insert at front and shift."""
    catalog = _ensure_catalog(session, catalog_set_id)
    normalized = validate_image_upload(content, content_type)
    existing = get_rebrickable_primary(session, catalog_set_id)
    if existing is not None:
        _apply_bytes(existing, content=content, content_type=normalized)
        # Ensure Rebrickable stays at position 0.
        if existing.position != 0:
            others = [
                row
                for row in list_catalog_set_images(session, catalog_set_id)
                if row.id != existing.id
            ]
            existing.position = 0
            for index, row in enumerate(others, start=1):
                row.position = index
            session.flush()
        _mirror_primary_to_catalog_set(session, catalog)
        return existing

    rows = list_catalog_set_images(session, catalog_set_id)
    # Shift existing images right; drop overflow beyond max-1 before insert.
    keep_payload = [
        (
            row.source,
            row.image_blob,
            row.image_content_type,
            row.image_byte_size,
            row.created_at,
        )
        for row in rows[: MAX_CATALOG_SET_IMAGES - 1]
    ]
    for row in rows:
        session.delete(row)
    session.flush()

    primary = CatalogSetImage(
        catalog_set_id=catalog_set_id,
        position=0,
        source=SOURCE_REBRICKABLE,
        image_blob=content,
        image_content_type=normalized,
        image_byte_size=len(content),
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    session.add(primary)
    now = utc_now()
    for index, (source, blob, content_type, byte_size, created_at) in enumerate(
        keep_payload, start=1
    ):
        session.add(
            CatalogSetImage(
                catalog_set_id=catalog_set_id,
                position=index,
                source=source,
                image_blob=blob,
                image_content_type=content_type,
                image_byte_size=byte_size,
                created_at=created_at,
                updated_at=now,
            )
        )
    session.flush()
    _mirror_primary_to_catalog_set(session, catalog)
    return primary


def add_user_catalog_set_image(
    session: Session,
    catalog_set_id: int,
    *,
    content: bytes,
    content_type: str,
) -> CatalogSetImage:
    catalog = _ensure_catalog(session, catalog_set_id)
    rows = list_catalog_set_images(session, catalog_set_id)
    if len(rows) >= MAX_CATALOG_SET_IMAGES:
        raise ImageBlobError(
            f"A set may have at most {MAX_CATALOG_SET_IMAGES} images",
            status_code=400,
        )
    normalized = validate_image_upload(content, content_type)
    row = CatalogSetImage(
        catalog_set_id=catalog_set_id,
        position=len(rows),
        source=SOURCE_USER,
        image_blob=content,
        image_content_type=normalized,
        image_byte_size=len(content),
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    session.add(row)
    session.flush()
    _mirror_primary_to_catalog_set(session, catalog)
    return row


def replace_catalog_set_image(
    session: Session,
    catalog_set_id: int,
    image_id: int,
    *,
    content: bytes,
    content_type: str,
) -> CatalogSetImage:
    catalog = _ensure_catalog(session, catalog_set_id)
    row = get_catalog_set_image_row(session, catalog_set_id, image_id)
    if row is None:
        raise ImageBlobError("Image not found", status_code=404)
    _apply_bytes(row, content=content, content_type=content_type)
    # Replacing a Rebrickable image makes it user-owned so sync can re-insert primary.
    if row.source == SOURCE_REBRICKABLE:
        row.source = SOURCE_USER
    session.flush()
    _mirror_primary_to_catalog_set(session, catalog)
    return row


def delete_catalog_set_gallery_image(
    session: Session,
    catalog_set_id: int,
    image_id: int,
) -> None:
    catalog = _ensure_catalog(session, catalog_set_id)
    row = get_catalog_set_image_row(session, catalog_set_id, image_id)
    if row is None:
        raise ImageBlobError("Image not found", status_code=404)
    session.delete(row)
    session.flush()
    _renumber(session, catalog_set_id)
    _mirror_primary_to_catalog_set(session, catalog)


def set_legacy_primary_as_user_image(
    session: Session,
    catalog_set_id: int,
    *,
    content: bytes,
    content_type: str,
) -> CatalogSetImage:
    """Legacy PUT /catalog-sets/{id}/image: replace primary or add first user image."""
    catalog = _ensure_catalog(session, catalog_set_id)
    primary = get_primary_image(session, catalog_set_id)
    if primary is None:
        return add_user_catalog_set_image(
            session, catalog_set_id, content=content, content_type=content_type
        )
    _apply_bytes(primary, content=content, content_type=content_type)
    if primary.source == SOURCE_REBRICKABLE:
        primary.source = SOURCE_USER
    session.flush()
    _mirror_primary_to_catalog_set(session, catalog)
    return primary


def clear_legacy_primary_image(session: Session, catalog_set_id: int) -> None:
    """Legacy DELETE /catalog-sets/{id}/image: remove primary gallery image."""
    primary = get_primary_image(session, catalog_set_id)
    if primary is None:
        _ensure_catalog(session, catalog_set_id)
        return
    delete_catalog_set_gallery_image(session, catalog_set_id, primary.id)
