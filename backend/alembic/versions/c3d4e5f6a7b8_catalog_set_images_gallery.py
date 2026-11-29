"""catalog set images gallery (max 5)

Revision ID: c3d4e5f6a7b8
Revises: b1c2d3e4f5a6
Create Date: 2026-11-28

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b1c2d3e4f5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "catalog_set_images",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("catalog_set_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("image_blob", sa.LargeBinary(), nullable=False),
        sa.Column("image_content_type", sa.Text(), nullable=False),
        sa.Column("image_byte_size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["catalog_set_id"],
            ["catalog_sets.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "catalog_set_id",
            "position",
            name="uq_catalog_set_images_catalog_position",
        ),
        sa.CheckConstraint(
            "position >= 0 AND position < 5",
            name="ck_catalog_set_images_position",
        ),
        sa.CheckConstraint(
            "source IN ('rebrickable', 'user')",
            name="ck_catalog_set_images_source",
        ),
    )
    op.create_index(
        "ix_catalog_set_images_catalog_set_id",
        "catalog_set_images",
        ["catalog_set_id"],
    )

    # Migrate existing single BLOB into gallery position 0.
    # Prefer source=rebrickable when a CDN image_url is present.
    op.execute(
        """
        INSERT INTO catalog_set_images (
            catalog_set_id,
            position,
            source,
            image_blob,
            image_content_type,
            image_byte_size,
            created_at,
            updated_at
        )
        SELECT
            id,
            0,
            CASE
                WHEN image_url IS NOT NULL AND TRIM(image_url) != '' THEN 'rebrickable'
                ELSE 'user'
            END,
            image_blob,
            image_content_type,
            COALESCE(image_byte_size, LENGTH(image_blob)),
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        FROM catalog_sets
        WHERE image_blob IS NOT NULL
          AND image_content_type IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_catalog_set_images_catalog_set_id", table_name="catalog_set_images")
    op.drop_table("catalog_set_images")
