import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import engine
from app.models import Source, Work, WorkSource


@pytest.fixture
def session():
    # Everything is rolled back, so tests leave no data behind.
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection) as s:
            yield s
        transaction.rollback()


def work(doi=None):
    return Work(title="Test", resource_type="article", doi=doi)


def rejected(session, *rows):
    with pytest.raises(IntegrityError):
        session.add_all(rows)
        session.flush()


def test_duplicate_doi_is_rejected(session):
    rejected(session, work("10.1/test-a"), work("10.1/test-a"))


def test_unnormalized_doi_is_rejected(session):
    rejected(session, work("10.1/TEST-B"))


def test_works_without_doi_are_allowed(session):
    session.add_all([work(), work()])
    session.flush()


def test_duplicate_source_record_is_rejected(session):
    source, item = Source(name="test-source"), work()
    session.add_all([source, item])
    session.flush()
    rows = [WorkSource(work_id=item.id, source_id=source.id,
                       external_record_id="X1", raw_metadata={}) for _ in range(2)]
    rejected(session, *rows)
