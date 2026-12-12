"""Add revoked_tokens table and align api_logs.duration_ms to float.

Revision ID: 0002_worknest_security
Revises: 0001_v2_schema
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_worknest_security"
down_revision = "0001_v2_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "revoked_tokens" not in existing_tables:
        op.create_table(
            "revoked_tokens",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("token", sa.String(length=512), nullable=False, unique=True),
            sa.Column(
                "revoked_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index("ix_revoked_tokens_id", "revoked_tokens", ["id"])
        op.create_index("ix_revoked_tokens_token", "revoked_tokens", ["token"], unique=True)

    if bind.dialect.name == "postgresql" and "api_logs" in existing_tables:
        op.alter_column(
            "api_logs",
            "duration_ms",
            existing_type=sa.Integer(),
            type_=sa.Float(),
            postgresql_using="duration_ms::double precision",
        )


def downgrade() -> None:
    op.drop_table("revoked_tokens")
