from typing import Literal

from pydantic import BaseModel, Field

CatalogSetImageSource = Literal["rebrickable", "user"]


class ImageUploadResponse(BaseModel):
    image_url: str


class ImageDeleteResponse(BaseModel):
    image_url: str | None


class CatalogSetImageItem(BaseModel):
    id: int
    position: int
    source: CatalogSetImageSource
    image_url: str


class CatalogSetImagesResponse(BaseModel):
    items: list[CatalogSetImageItem] = Field(default_factory=list)
    max_images: int = 5
