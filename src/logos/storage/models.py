"""Persistent mathematical workspace models."""

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = 'projects'

    id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )

    name: Mapped[str] = mapped_column(String(120))

    created_at: Mapped[str] = mapped_column(String(40))


class Snapshot(Base):
    __tablename__ = 'theorem_snapshots'

    id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )

    project_id: Mapped[str] = mapped_column(
        ForeignKey('projects.id', ondelete='CASCADE'),
        index=True
    )

    title: Mapped[str] = mapped_column(String(160))

    notes: Mapped[str] = mapped_column(Text)

    problem: Mapped[dict] = mapped_column(JSON)

    created_at: Mapped[str] = mapped_column(String(40))



class Attempt(Base):
    __tablename__ = 'proof_attempts'

    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey('theorem_snapshots.id', ondelete='CASCADE'),
        primary_key=True
    )

    job_id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )

    status: Mapped[str] = mapped_column(String(20))
    historical_verified: Mapped[bool] = mapped_column(Boolean)
    lean: Mapped[str] = mapped_column(String(20))
    duration_ms: Mapped[int] = mapped_column(Integer)

    artifact_sha256: Mapped[str | None] = mapped_column(
        String(64)
    )

    engine_version: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40))
    result: Mapped[dict] = mapped_column(JSON)
