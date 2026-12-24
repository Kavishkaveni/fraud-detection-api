"""create scored_transactions

Revision ID: 0001
Revises:
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "scored_transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.String(64), nullable=False),
        sa.Column("account_id", sa.String(64), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("merchant_category", sa.String(32), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("country", sa.String(2), nullable=False),
        sa.Column("home_country", sa.String(2), nullable=False),
        sa.Column("device_id", sa.String(128), nullable=True),
        sa.Column("transaction_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("features", JsonType, nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("reasons", JsonType, nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("review_label", sa.String(16), nullable=True),
        sa.Column("reviewed_by", sa.String(64), nullable=True),
        sa.Column("review_note", sa.String(500), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scored_transactions"),
        sa.UniqueConstraint("transaction_id", name="uq_scored_transactions_transaction_id"),
    )
    op.create_index(
        "ix_scored_transactions_transaction_time", "scored_transactions", ["transaction_time"]
    )
    op.create_index("ix_scored_transactions_score", "scored_transactions", ["score"])
    op.create_index("ix_scored_transactions_decision", "scored_transactions", ["decision"])
    op.create_index("ix_scored_transactions_review_label", "scored_transactions", ["review_label"])
    op.create_index(
        "ix_scored_transactions_account_time",
        "scored_transactions",
        ["account_id", "transaction_time"],
    )
    op.create_index(
        "ix_scored_transactions_account_device",
        "scored_transactions",
        ["account_id", "device_id"],
    )


def downgrade() -> None:
    op.drop_table("scored_transactions")
