import pytest
from sqlalchemy.orm import Session

from app import models as m
from app.classify import classify_work
from app.database import engine
from app.domain.qualification import qualify

CASES = [
    ("Soil study", None, [("Test University", "NG")], "high"),
    ("Malaria in Nigeria", None, [], "high"),
    ("Traffic in Akure", None, [], "medium"),
    ("Traffic study", "Data came from Akure.", [], "low"),
    ("Water supply in Niger", None, [], None),
    ("River delta ecology", None, [("Test University", "GH")], None),
]


@pytest.mark.parametrize("title,abstract,institutions,tier", CASES)
def test_rules(title, abstract, institutions, tier):
    result = qualify(title, abstract, institutions)
    assert (result.tier if result else None) == tier


def test_classification_is_repeatable():
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            work = m.Work(title="Health in Nigeria", resource_type="article")
            session.add(work)
            session.flush()
            assert classify_work(session, work) is True
            session.flush()
            assert classify_work(session, work) is False
        transaction.rollback()
