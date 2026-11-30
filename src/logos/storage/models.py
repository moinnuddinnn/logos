"""Persistent mathematical workspace models."""

from sqlalchemy import JSON, ForeignKey, String, Text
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
