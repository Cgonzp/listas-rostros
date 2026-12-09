"""Autenticación, sesiones, intentos de acceso y decisiones de matrícula."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_auth_y_academico"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Agrega columnas de cuenta, matrícula y tablas de autenticación."""
    op.add_column(
        "users",
        sa.Column("display_name", sa.String(200), server_default="", nullable=False),
    )
    op.alter_column("users", "display_name", server_default=None)
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "failed_login_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
    )
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    op.add_column(
        "enrollments",
        sa.Column("status", sa.String(20), server_default="pendiente", nullable=False),
    )
    op.add_column("enrollments", sa.Column("decided_by", postgresql.UUID(as_uuid=True)))
    op.add_column("enrollments", sa.Column("decided_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "ck_enrollments_status", "enrollments", "status IN ('pendiente', 'aprobada', 'rechazada')"
    )
    op.create_foreign_key(
        "fk_enrollments_decided_by_users",
        "enrollments",
        "users",
        ["decided_by"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "user_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("csrf_token", sa.String(128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_table(
        "auth_attempts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("identifier", sa.String(320), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('login', 'register', 'password')", name="ck_auth_attempts_kind"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_auth_attempts_identifier_created_at", "auth_attempts", ["identifier", "created_at"]
    )


def downgrade() -> None:
    """Revierte los cambios del Hito 2."""
    op.drop_index("ix_auth_attempts_identifier_created_at", table_name="auth_attempts")
    op.drop_table("auth_attempts")
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_constraint("fk_enrollments_decided_by_users", "enrollments", type_="foreignkey")
    op.drop_constraint("ck_enrollments_status", "enrollments", type_="check")
    op.drop_column("enrollments", "decided_at")
    op.drop_column("enrollments", "decided_by")
    op.drop_column("enrollments", "status")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
    op.drop_column("users", "updated_at")
    op.drop_column("users", "is_active")
    op.drop_column("users", "display_name")
