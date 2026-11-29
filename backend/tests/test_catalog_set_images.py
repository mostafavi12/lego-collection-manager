"""Set gallery: up to 5 shared images per catalog set."""

from sqlalchemy import select

from app.db.models import CatalogSet, CatalogSetImage
from app.services.catalog_set_images_service import (
    MAX_CATALOG_SET_IMAGES,
    add_user_catalog_set_image,
    delete_catalog_set_gallery_image,
    get_rebrickable_primary,
    list_catalog_set_images,
    upsert_rebrickable_primary_image,
)
from app.services.image_download import DownloadedImage, download_catalog_set_image
from tests.factories import TINY_PNG, add_catalog_set, add_owned_set


class FakeImageDownloader:
    def __init__(self, content: bytes = b"jpeg-bytes") -> None:
        self.content = content
        self.urls: list[str] = []

    def download(self, url: str) -> DownloadedImage:
        self.urls.append(url)
        return DownloadedImage(content=self.content, content_type="image/jpeg")


def test_gallery_upload_list_replace_delete(api_client, db_session) -> None:
    catalog = add_catalog_set(db_session)
    add_owned_set(db_session, catalog)
    db_session.commit()

    post = api_client.post(
        f"/api/catalog-sets/{catalog.id}/images",
        files={"file": ("a.png", TINY_PNG, "image/png")},
    )
    assert post.status_code == 201
    image_id = post.json()["id"]
    assert post.json()["source"] == "user"
    assert post.json()["position"] == 0

    listed = api_client.get(f"/api/catalog-sets/{catalog.id}/images").json()
    assert listed["max_images"] == MAX_CATALOG_SET_IMAGES
    assert len(listed["items"]) == 1

    get = api_client.get(f"/api/catalog-sets/{catalog.id}/images/{image_id}")
    assert get.status_code == 200
    assert get.content == TINY_PNG

    # Legacy primary URL still works.
    primary = api_client.get(f"/api/catalog-sets/{catalog.id}/image")
    assert primary.status_code == 200
    assert primary.content == TINY_PNG

    put = api_client.put(
        f"/api/catalog-sets/{catalog.id}/images/{image_id}",
        files={"file": ("b.png", TINY_PNG, "image/png")},
    )
    assert put.status_code == 200

    delete = api_client.delete(f"/api/catalog-sets/{catalog.id}/images/{image_id}")
    assert delete.status_code == 200
    assert api_client.get(f"/api/catalog-sets/{catalog.id}/images").json()["items"] == []


def test_gallery_enforces_max_five(api_client, db_session) -> None:
    catalog = add_catalog_set(db_session)
    db_session.commit()
    for _ in range(MAX_CATALOG_SET_IMAGES):
        resp = api_client.post(
            f"/api/catalog-sets/{catalog.id}/images",
            files={"file": ("a.png", TINY_PNG, "image/png")},
        )
        assert resp.status_code == 201
    overflow = api_client.post(
        f"/api/catalog-sets/{catalog.id}/images",
        files={"file": ("a.png", TINY_PNG, "image/png")},
    )
    assert overflow.status_code == 400


def test_rebrickable_upsert_replaces_in_place(db_session) -> None:
    catalog = add_catalog_set(db_session)
    db_session.commit()
    first = upsert_rebrickable_primary_image(
        db_session,
        catalog.id,
        content=b"first",
        content_type="image/jpeg",
    )
    db_session.commit()
    add_user_catalog_set_image(
        db_session, catalog.id, content=TINY_PNG, content_type="image/png"
    )
    db_session.commit()

    second = upsert_rebrickable_primary_image(
        db_session,
        catalog.id,
        content=b"second",
        content_type="image/jpeg",
    )
    db_session.commit()

    assert second.id == first.id
    assert second.image_blob == b"second"
    rows = list_catalog_set_images(db_session, catalog.id)
    assert len(rows) == 2
    assert rows[0].source == "rebrickable"
    assert rows[0].image_blob == b"second"
    assert rows[1].source == "user"


def test_rebrickable_insert_shifts_and_drops_fifth(db_session) -> None:
    catalog = add_catalog_set(db_session)
    db_session.commit()
    for index in range(MAX_CATALOG_SET_IMAGES):
        add_user_catalog_set_image(
            db_session,
            catalog.id,
            content=f"user-{index}".encode(),
            content_type="image/jpeg",
        )
    db_session.commit()
    assert len(list_catalog_set_images(db_session, catalog.id)) == 5

    upsert_rebrickable_primary_image(
        db_session,
        catalog.id,
        content=b"rb-primary",
        content_type="image/jpeg",
    )
    db_session.commit()

    rows = list_catalog_set_images(db_session, catalog.id)
    assert len(rows) == 5
    assert rows[0].source == "rebrickable"
    assert rows[0].image_blob == b"rb-primary"
    assert [row.image_blob for row in rows[1:]] == [
        b"user-0",
        b"user-1",
        b"user-2",
        b"user-3",
    ]


def test_rebrickable_insert_after_primary_deleted(db_session) -> None:
    catalog = add_catalog_set(db_session)
    catalog.image_url = "https://cdn.example/set.jpg"
    db_session.commit()
    primary = upsert_rebrickable_primary_image(
        db_session, catalog.id, content=b"rb", content_type="image/jpeg"
    )
    db_session.commit()
    delete_catalog_set_gallery_image(db_session, catalog.id, primary.id)
    db_session.commit()
    assert get_rebrickable_primary(db_session, catalog.id) is None

    add_user_catalog_set_image(
        db_session, catalog.id, content=TINY_PNG, content_type="image/png"
    )
    db_session.commit()

    downloader = FakeImageDownloader(content=b"fresh-rb")
    assert download_catalog_set_image(
        db_session, catalog, downloader, replace_existing=True
    )
    db_session.commit()

    rows = list_catalog_set_images(db_session, catalog.id)
    assert rows[0].source == "rebrickable"
    assert rows[0].image_blob == b"fresh-rb"
    assert rows[1].source == "user"


def test_owned_set_detail_includes_gallery(api_client, db_session) -> None:
    catalog = add_catalog_set(db_session)
    owned = add_owned_set(db_session, catalog)
    db_session.commit()
    api_client.post(
        f"/api/catalog-sets/{catalog.id}/images",
        files={"file": ("a.png", TINY_PNG, "image/png")},
    )

    detail = api_client.get(f"/api/owned-sets/{owned.id}").json()
    images = detail["catalog"]["images"]
    assert len(images) == 1
    assert images[0]["image_url"].endswith(f"/images/{images[0]['id']}")
    assert detail["catalog"]["image_url"] == f"/api/catalog-sets/{catalog.id}/image"

    mirrored = db_session.get(CatalogSet, catalog.id)
    assert mirrored is not None
    assert mirrored.image_blob == TINY_PNG
