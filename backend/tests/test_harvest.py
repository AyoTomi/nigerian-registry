import httpx
import pytest
from sqlalchemy.orm import sessionmaker

from app.database import engine
from app.harvest import harvest
from app.openalex import OpenAlexClient, normalize_doi

GOOD = {"id": "test-W1", "title": "Test work", "type": "article",
        "doi": "https://doi.org/10.999999/TEST",
        "authorships": [{"author": {"id": "test-A1", "display_name": "A. Test"},
                         "institutions": [{"id": "test-I1", "display_name": "Test University"}]}]}


@pytest.fixture
def sessions():
    with engine.connect() as connection:
        transaction = connection.begin()
        yield sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
        transaction.rollback()


def client(*responses):
    queue = iter(responses)
    return OpenAlexClient("k", httpx.MockTransport(lambda request: next(queue)), lambda s: None)


def page(*records):
    return httpx.Response(200, json={"meta": {"next_cursor": None}, "results": list(records)})


def test_repeat_harvest_and_bad_record(sessions):
    first = harvest(sessions, client(page({"id": "test-bad"}, GOOD)))
    assert (first.records_created, first.records_failed) == (1, 1)
    second = harvest(sessions, client(page(GOOD)))
    assert (second.records_created, second.records_skipped) == (0, 1)


def test_rate_limit_is_retried(sessions):
    run = harvest(sessions, client(httpx.Response(429), page()))
    assert run.status == "completed"


def test_client_error_fails_the_run(sessions):
    assert harvest(sessions, client(httpx.Response(400))).status == "failed"


def test_doi_is_normalized():
    assert normalize_doi(GOOD["doi"]) == "10.999999/test"


def test_truncated_authors_are_fetched_in_full(sessions):
    cut = {**GOOD, "authorships": [], "is_authors_truncated": True}
    run = harvest(sessions, client(page(cut), httpx.Response(200, json=GOOD)))
    assert (run.records_created, run.records_failed) == (1, 0)
