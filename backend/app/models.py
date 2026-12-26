import uuid
from datetime import datetime

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, Index, MetaData,
                        String, Text, UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    })
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}


class Record:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def link(target: str, on_delete: str = "RESTRICT"):
    return mapped_column(ForeignKey(target, ondelete=on_delete), index=True)


class Work(Record, Base):
    __tablename__ = "works"
    title: Mapped[str]
    abstract: Mapped[str | None]
    resource_type: Mapped[str] = mapped_column(String(50))
    publication_year: Mapped[int | None] = mapped_column(index=True)
    language: Mapped[str | None] = mapped_column(String(10))
    doi: Mapped[str | None]
    landing_url: Mapped[str | None]
    fulltext_url: Mapped[str | None]
    license: Mapped[str | None]
    access_status: Mapped[str | None] = mapped_column(String(30))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    __table_args__ = (
        CheckConstraint("doi = lower(doi) AND doi LIKE '10.%/%'", name="doi_normalized"),
        Index("uq_works_doi", "doi", unique=True, postgresql_where=text("doi IS NOT NULL")),
    )


class Source(Record, Base):
    __tablename__ = "sources"
    name: Mapped[str] = mapped_column(unique=True)


class WorkSource(Record, Base):
    __tablename__ = "work_sources"
    work_id: Mapped[uuid.UUID] = link("works.id")
    source_id: Mapped[uuid.UUID] = link("sources.id")
    external_record_id: Mapped[str]
    raw_metadata: Mapped[dict] = mapped_column(JSONB)
    source_updated_at: Mapped[datetime | None]
    harvested_at: Mapped[datetime] = mapped_column(server_default=func.now())
    __table_args__ = (UniqueConstraint("source_id", "external_record_id"),)


class Author(Record, Base):
    __tablename__ = "authors"
    display_name: Mapped[str]
    normalized_name: Mapped[str] = mapped_column(index=True)
    orcid: Mapped[str | None] = mapped_column(unique=True)
    openalex_id: Mapped[str | None] = mapped_column(unique=True)


class Institution(Record, Base):
    __tablename__ = "institutions"
    name: Mapped[str]
    normalized_name: Mapped[str] = mapped_column(index=True)
    country_code: Mapped[str | None] = mapped_column(String(2))
    ror_id: Mapped[str | None] = mapped_column(unique=True)
    website: Mapped[str | None]
    openalex_id: Mapped[str | None] = mapped_column(unique=True)


class WorkAuthor(Record, Base):
    __tablename__ = "work_authors"
    work_id: Mapped[uuid.UUID] = link("works.id", "CASCADE")
    author_id: Mapped[uuid.UUID] = link("authors.id")
    author_position: Mapped[int]
    is_corresponding: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (
        UniqueConstraint("work_id", "author_id"),
        UniqueConstraint("work_id", "author_position"),
        CheckConstraint("author_position > 0", name="position_positive"),
    )


class WorkAffiliation(Record, Base):
    __tablename__ = "work_affiliations"
    work_author_id: Mapped[uuid.UUID] = link("work_authors.id", "CASCADE")
    institution_id: Mapped[uuid.UUID] = link("institutions.id")
    __table_args__ = (UniqueConstraint("work_author_id", "institution_id"),)


class QualificationDecision(Record, Base):
    __tablename__ = "qualification_decisions"
    work_id: Mapped[uuid.UUID] = link("works.id")
    qualification_tier: Mapped[str] = mapped_column(String(10))
    tests_passed: Mapped[list[str]] = mapped_column(ARRAY(String(1)))
    evidence: Mapped[list] = mapped_column(JSONB)
    decision_method: Mapped[str] = mapped_column(String(20))
    rule_version: Mapped[str] = mapped_column(String(20))
    review_status: Mapped[str] = mapped_column(String(20))
    __table_args__ = (
        CheckConstraint("qualification_tier IN ('high','medium','low')", name="tier"),
        CheckConstraint("tests_passed <@ ARRAY['S','O','I','A','C']::varchar[]", name="tests"),
        CheckConstraint("review_status IN ('not_required','pending','approved','rejected')",
                        name="review_status"),
    )


class HarvestRun(Record, Base):
    __tablename__ = "harvest_runs"
    source_id: Mapped[uuid.UUID] = link("sources.id")
    run_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    completed_at: Mapped[datetime | None]
    records_fetched: Mapped[int] = mapped_column(server_default="0")
    records_processed: Mapped[int] = mapped_column(server_default="0")
    records_created: Mapped[int] = mapped_column(server_default="0")
    records_updated: Mapped[int] = mapped_column(server_default="0")
    records_skipped: Mapped[int] = mapped_column(server_default="0")
    records_failed: Mapped[int] = mapped_column(server_default="0")
    last_cursor: Mapped[str | None]
    error_summary: Mapped[str | None]


class QuarantinedRecord(Record, Base):
    __tablename__ = "quarantined_records"
    harvest_run_id: Mapped[uuid.UUID] = link("harvest_runs.id")
    reason: Mapped[str]
    raw_metadata: Mapped[dict] = mapped_column(JSONB)


class DuplicateCandidate(Record, Base):
    __tablename__ = "duplicate_candidates"
    work_a_id: Mapped[uuid.UUID] = link("works.id", "CASCADE")
    work_b_id: Mapped[uuid.UUID] = link("works.id", "CASCADE")
    score: Mapped[float]
    status: Mapped[str] = mapped_column(String(20), server_default="pending")
    __table_args__ = (UniqueConstraint("work_a_id", "work_b_id"),)
