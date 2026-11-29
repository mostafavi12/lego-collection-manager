"""Serve and upload image BLOBs for parts and catalog sets."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config.image_settings import get_max_image_bytes
from app.db.deps import get_db
from app.schemas.images import (
    CatalogSetImageItem,
    CatalogSetImagesResponse,
    ImageDeleteResponse,
    ImageUploadResponse,
)
from app.services.catalog_set_images_service import (
    MAX_CATALOG_SET_IMAGES,
    add_user_catalog_set_image,
    delete_catalog_set_gallery_image,
    get_catalog_set_image_row,
    image_item_url,
    list_catalog_set_images,
    replace_catalog_set_image,
    stored_from_row,
)
from app.services.image_blob import (
    ImageBlobError,
    clear_element_image,
    clear_catalog_set_image,
    clear_catalog_minifig_image,
    clear_part_image,
    get_catalog_minifig_image,
    get_catalog_set_image,
    get_element_image,
    get_part_image,
    set_catalog_minifig_image,
    set_catalog_set_image,
    set_part_image,
)
from app.services.image_urls import (
    catalog_minifig_image_url,
    catalog_set_image_url,
    element_image_url,
    part_image_url,
)

router = APIRouter(tags=["images"])


def _image_response(stored) -> Response:
    return Response(content=stored.content, media_type=stored.content_type)


def _raise_image_error(exc: ImageBlobError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/parts/{part_id}/image")
def get_part_image_route(part_id: int, db: Session = Depends(get_db, scope="function")) -> Response:
    stored = get_part_image(db, part_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return _image_response(stored)


@router.put("/parts/{part_id}/image", response_model=ImageUploadResponse)
async def put_part_image_route(
    part_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db, scope="function"),
) -> ImageUploadResponse:
    raw = await file.read()
    if len(raw) > get_max_image_bytes():
        raise HTTPException(status_code=413, detail="Image file too large")
    try:
        set_part_image(db, part_id, content=raw, content_type=file.content_type or "")
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageUploadResponse(image_url=part_image_url(part_id))


@router.delete("/parts/{part_id}/image", response_model=ImageDeleteResponse)
def delete_part_image_route(
    part_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> ImageDeleteResponse:
    try:
        clear_part_image(db, part_id)
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageDeleteResponse(image_url=None)


@router.get("/catalog-sets/{catalog_set_id}/image")
def get_catalog_set_image_route(
    catalog_set_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> Response:
    stored = get_catalog_set_image(db, catalog_set_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return _image_response(stored)


@router.put("/catalog-sets/{catalog_set_id}/image", response_model=ImageUploadResponse)
async def put_catalog_set_image_route(
    catalog_set_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db, scope="function"),
) -> ImageUploadResponse:
    raw = await file.read()
    if len(raw) > get_max_image_bytes():
        raise HTTPException(status_code=413, detail="Image file too large")
    try:
        set_catalog_set_image(
            db,
            catalog_set_id,
            content=raw,
            content_type=file.content_type or "",
        )
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageUploadResponse(image_url=catalog_set_image_url(catalog_set_id))


@router.delete("/catalog-sets/{catalog_set_id}/image", response_model=ImageDeleteResponse)
def delete_catalog_set_image_route(
    catalog_set_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> ImageDeleteResponse:
    try:
        clear_catalog_set_image(db, catalog_set_id)
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageDeleteResponse(image_url=None)


@router.get(
    "/catalog-sets/{catalog_set_id}/images",
    response_model=CatalogSetImagesResponse,
)
def list_catalog_set_images_route(
    catalog_set_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> CatalogSetImagesResponse:
    from app.db.models import CatalogSet

    if db.get(CatalogSet, catalog_set_id) is None:
        raise HTTPException(status_code=404, detail="Catalog set not found")
    items = [
        CatalogSetImageItem(
            id=row.id,
            position=row.position,
            source=row.source,  # type: ignore[arg-type]
            image_url=image_item_url(catalog_set_id, row.id),
        )
        for row in list_catalog_set_images(db, catalog_set_id)
    ]
    return CatalogSetImagesResponse(items=items, max_images=MAX_CATALOG_SET_IMAGES)


@router.post(
    "/catalog-sets/{catalog_set_id}/images",
    response_model=CatalogSetImageItem,
    status_code=201,
)
async def post_catalog_set_image_route(
    catalog_set_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db, scope="function"),
) -> CatalogSetImageItem:
    raw = await file.read()
    if len(raw) > get_max_image_bytes():
        raise HTTPException(status_code=413, detail="Image file too large")
    try:
        row = add_user_catalog_set_image(
            db,
            catalog_set_id,
            content=raw,
            content_type=file.content_type or "",
        )
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return CatalogSetImageItem(
        id=row.id,
        position=row.position,
        source=row.source,  # type: ignore[arg-type]
        image_url=image_item_url(catalog_set_id, row.id),
    )


@router.get("/catalog-sets/{catalog_set_id}/images/{image_id}")
def get_catalog_set_gallery_image_route(
    catalog_set_id: int,
    image_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> Response:
    row = get_catalog_set_image_row(db, catalog_set_id, image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return _image_response(stored_from_row(row))


@router.put(
    "/catalog-sets/{catalog_set_id}/images/{image_id}",
    response_model=CatalogSetImageItem,
)
async def put_catalog_set_gallery_image_route(
    catalog_set_id: int,
    image_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db, scope="function"),
) -> CatalogSetImageItem:
    raw = await file.read()
    if len(raw) > get_max_image_bytes():
        raise HTTPException(status_code=413, detail="Image file too large")
    try:
        row = replace_catalog_set_image(
            db,
            catalog_set_id,
            image_id,
            content=raw,
            content_type=file.content_type or "",
        )
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return CatalogSetImageItem(
        id=row.id,
        position=row.position,
        source=row.source,  # type: ignore[arg-type]
        image_url=image_item_url(catalog_set_id, row.id),
    )


@router.delete(
    "/catalog-sets/{catalog_set_id}/images/{image_id}",
    response_model=ImageDeleteResponse,
)
def delete_catalog_set_gallery_image_route(
    catalog_set_id: int,
    image_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> ImageDeleteResponse:
    try:
        delete_catalog_set_gallery_image(db, catalog_set_id, image_id)
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageDeleteResponse(image_url=None)


@router.get("/catalog-minifigs/{catalog_minifig_id}/image")
def get_catalog_minifig_image_route(
    catalog_minifig_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> Response:
    stored = get_catalog_minifig_image(db, catalog_minifig_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return _image_response(stored)


@router.put("/catalog-minifigs/{catalog_minifig_id}/image", response_model=ImageUploadResponse)
async def put_catalog_minifig_image_route(
    catalog_minifig_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db, scope="function"),
) -> ImageUploadResponse:
    raw = await file.read()
    if len(raw) > get_max_image_bytes():
        raise HTTPException(status_code=413, detail="Image file too large")
    try:
        set_catalog_minifig_image(
            db,
            catalog_minifig_id,
            content=raw,
            content_type=file.content_type or "",
        )
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageUploadResponse(image_url=catalog_minifig_image_url(catalog_minifig_id))


@router.delete(
    "/catalog-minifigs/{catalog_minifig_id}/image",
    response_model=ImageDeleteResponse,
)
def delete_catalog_minifig_image_route(
    catalog_minifig_id: int,
    db: Session = Depends(get_db, scope="function"),
) -> ImageDeleteResponse:
    try:
        clear_catalog_minifig_image(db, catalog_minifig_id)
    except ImageBlobError as exc:
        _raise_image_error(exc)
    return ImageDeleteResponse(image_url=None)


@router.get("/elements/{element_id}/image")
def get_element_image_route(element_id: str, db: Session = Depends(get_db, scope="function")) -> Response:
    stored = get_element_image(db, element_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return _image_response(stored)
