"""Applies the rules to stored works and finds possible duplicates."""
from itertools import combinations

from rapidfuzz import fuzz
from sqlalchemy import select

from app import models as m
from app.domain.qualification import RULE_VERSION, qualify
from app.openalex import normalize_name

THRESHOLD = 92  # provisional; calibrate against labelled pairs


def classify_work(session, work: m.Work) -> bool:
    institutions = session.execute(
        select(m.Institution.name, m.Institution.country_code)
        .join(m.WorkAffiliation).join(m.WorkAuthor)
        .where(m.WorkAuthor.work_id == work.id)).all()
    result = qualify(work.title, work.abstract, [tuple(row) for row in institutions])
    last = session.scalars(select(m.QualificationDecision)
                           .where(m.QualificationDecision.work_id == work.id)
                           .order_by(m.QualificationDecision.created_at.desc())).first()
    if last and last.review_status in ("approved", "rejected"):
        return False  # a human decision is never overwritten by a rule
    if result is None:
        tier, tests, evidence = "low", [], []
        if last is None:
            return False
    else:
        tier, tests, evidence = result.tier, result.tests, result.evidence
    if last and (last.qualification_tier, last.tests_passed, last.evidence,
                 last.rule_version) == (tier, tests, evidence, RULE_VERSION):
        return False
    session.add(m.QualificationDecision(
        work_id=work.id, qualification_tier=tier, tests_passed=tests, evidence=evidence,
        decision_method="rule", rule_version=RULE_VERSION,
        review_status="pending" if tier == "low" else "not_required"))
    return True


def find_duplicates(session) -> int:
    """Compares only works that share a year and an author name (blocking)."""
    rows = session.execute(
        select(m.Work.publication_year, m.Author.normalized_name, m.Work.id, m.Work.title)
        .join(m.WorkAuthor, m.WorkAuthor.work_id == m.Work.id).join(m.Author)
        .where(m.Work.publication_year.is_not(None)))
    blocks: dict = {}
    for year, author, work_id, title in rows:
        blocks.setdefault((year, author), {})[work_id] = normalize_name(title)
    known = set(session.execute(select(m.DuplicateCandidate.work_a_id,
                                       m.DuplicateCandidate.work_b_id)).all())
    created = 0
    for block in blocks.values():
        for a, b in combinations(sorted(block), 2):
            score = fuzz.token_sort_ratio(block[a], block[b])
            if score >= THRESHOLD and (a, b) not in known:
                session.add(m.DuplicateCandidate(work_a_id=a, work_b_id=b, score=score))
                known.add((a, b))
                created += 1
    return created
