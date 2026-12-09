"""Base declarativa y esquema relacional."""

from datetime import datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base común de los modelos."""


class User(Base):
    """Cuenta y rol de acceso."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('estudiante', 'profesor', 'administrador')", name="ck_users_role"
        ),
        UniqueConstraint("email", name="uq_users_email"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StudentProfile(Base):
    """Perfil académico asociado a una cuenta."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_student_profiles_user_id_users", ondelete="CASCADE"
        ),
        UniqueConstraint("student_number", name="uq_student_profiles_student_number"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    student_number: Mapped[str] = mapped_column(String(80), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)


class Course(Base):
    """Materia impartida por un profesor."""

    __tablename__ = "courses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["professor_id"],
            ["users.id"],
            name="fk_courses_professor_id_users",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("code", name="uq_courses_code"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    professor_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Enrollment(Base):
    """Matrícula de estudiante en materia."""

    __tablename__ = "enrollments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.user_id"],
            name="fk_enrollments_student_id_student_profiles",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_enrollments_course_id_courses",
            ondelete="CASCADE",
        ),
        UniqueConstraint("student_id", "course_id", name="uq_enrollments_student_course"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    student_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    course_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ClassSession(Base):
    """Sesión de clase asociada a una materia."""

    __tablename__ = "class_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_class_sessions_course_id_courses",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "ends_at IS NULL OR ends_at > starts_at", name="ck_class_sessions_end_after_start"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    course_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Attendance(Base):
    """Registro único de asistencia por sesión y estudiante."""

    __tablename__ = "attendance"
    __table_args__ = (
        ForeignKeyConstraint(
            ["class_session_id"],
            ["class_sessions.id"],
            name="fk_attendance_class_session_id_class_sessions",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.user_id"],
            name="fk_attendance_student_id_student_profiles",
            ondelete="CASCADE",
        ),
        CheckConstraint("source IN ('facial', 'manual')", name="ck_attendance_source"),
        CheckConstraint(
            "distance IS NULL OR (distance >= 0 AND distance <= 2)",
            name="ck_attendance_distance_range",
        ),
        UniqueConstraint("class_session_id", "student_id", name="uq_attendance_session_student"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    class_session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    student_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    distance: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FaceEmbedding(Base):
    """Vector facial asociado a un perfil de estudiante."""

    __tablename__ = "face_embeddings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.user_id"],
            name="fk_face_embeddings_student_id_student_profiles",
            ondelete="CASCADE",
        ),
    )

    student_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(512), nullable=False)
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Consent(Base):
    """Consentimiento versionado y su eventual revocación."""

    __tablename__ = "consents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_consents_user_id_users", ondelete="CASCADE"
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= consented_at",
            name="ck_consents_revoked_after_consent",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    text_version: Mapped[str] = mapped_column(String(100), nullable=False)
    consented_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """Bitácora de acciones auditables."""

    __tablename__ = "audit_log"
    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_audit_log_actor_user_id_users",
            ondelete="SET NULL",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=func.gen_random_uuid())
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(JSONB(), server_default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
