"""Harvest use case: one transaction per record, progress saved per page."""
from datetime import date

from sqlalchemy import delete, func, or_, select

from app import models as m
from app.openalex import SourceWork, abstract_text, normalize_doi, normalize_name


def find_or_create(session, model, matches: dict, **values):
    conditions = [getattr(model, k) == v for k, v in matches.items() if v]
    row = session.scalars(select(model).where(or_(*conditions))).first() if conditions else None
    if row is None:
        row = model(**values)
        session.add(row)
        session.flush()
    return row


def work_fields(item: SourceWork) -> dict:
    location, best = item.primary_location or {}, item.best_oa_location or {}
    return dict(
        title=item.title, abstract=abstract_text(item.abstract_inverted_index),
        resource_type=item.type, publication_year=item.publication_year,
        language=item.language, doi=normalize_doi(item.doi),
        landing_url=location.get("landing_page_url"), fulltext_url=best.get("pdf_url"),
        license=best.get("license"),
        access_status=(item.open_access or {}).get("oa_status"),
    )


def save_authors(session, work, item: SourceWork):
    session.execute(delete(m.WorkAuthor).where(m.WorkAuthor.work_id == work.id))
    seen = set()
    for entry in item.authorships:
        person = entry.author
        author = find_or_create(
            session, m.Author, {"openalex_id": person.id, "orcid": person.orcid},
            display_name=person.display_name, orcid=person.orcid,
            normalized_name=normalize_name(person.display_name), openalex_id=person.id)
        if author.id in seen:
            continue
        seen.add(author.id)
        link = m.WorkAuthor(work_id=work.id, author_id=author.id,
                            author_position=len(seen), is_corresponding=entry.is_corresponding)
        session.add(link)
        session.flush()
        institution_ids = set()
        for inst in entry.institutions:
            institution_ids.add(find_or_create(
                session, m.Institution, {"openalex_id": inst.id, "ror_id": inst.ror},
                name=inst.display_name, normalized_name=normalize_name(inst.display_name),
                country_code=inst.country_code, ror_id=inst.ror, openalex_id=inst.id).id)
        session.add_all(m.WorkAffiliation(work_author_id=link.id, institution_id=i)
                        for i in institution_ids)


def save_record(session, source_id, raw: dict) -> str:
    item = SourceWork.model_validate(raw)
    record = session.scalars(select(m.WorkSource).where(
        m.WorkSource.source_id == source_id,
        m.WorkSource.external_record_id == item.id)).first()
    if record:
        if record.raw_metadata == raw:
            return "skipped"
        work = session.get(m.Work, record.work_id)
        record.raw_metadata, record.harvested_at = raw, func.now()
        record.source_updated_at = item.updated_date
        sources = session.scalar(select(func.count()).select_from(m.WorkSource)
                                 .where(m.WorkSource.work_id == work.id))
        if sources == 1:  # merged works are not overwritten
            for name, value in work_fields(item).items():
                setattr(work, name, value)
            save_authors(session, work, item)
        return "updated"
    doi = normalize_doi(item.doi)
    work = session.scalars(select(m.Work).where(m.Work.doi == doi)).first() if doi else None
    outcome = "updated" if work else "created"
    if work is None:
        work = m.Work(**work_fields(item))
        session.add(work)
        session.flush()
        save_authors(session, work, item)
    session.add(m.WorkSource(work_id=work.id, source_id=source_id, external_record_id=item.id,
                             raw_metadata=raw, source_updated_at=item.updated_date))
    return outcome


def harvest(sessions, client, max_pages: int = 1, since: date | None = None,
            resume: bool = False, scope: str = "affiliated") -> m.HarvestRun:
    with sessions() as session:
        source = find_or_create(session, m.Source, {"name": "openalex"}, name="openalex")
        run_type, cursor = (f"since:{since}" if since else "full"), "*"
        if scope == "about":
            run_type = f"ab:{since}" if since else "about"
        if resume:
            last = session.scalars(select(m.HarvestRun).where(
                m.HarvestRun.source_id == source.id, m.HarvestRun.run_type == run_type)
                .order_by(m.HarvestRun.started_at.desc())).first()
            if last and last.last_cursor:
                cursor = last.last_cursor
        run = m.HarvestRun(source_id=source.id, run_type=run_type, status="running",
                           last_cursor=cursor)
        session.add(run)
        session.commit()
        run_id, source_id = run.id, source.id
    counts = dict.fromkeys(["fetched", "processed", "created", "updated", "skipped", "failed"], 0)

    def update_run(**values):
        with sessions() as session:
            run = session.get(m.HarvestRun, run_id)
            for name, value in counts.items():
                setattr(run, f"records_{name}", value)
            for name, value in values.items():
                setattr(run, name, value)
            session.commit()

    try:
        for number, (records, next_cursor) in enumerate(client.pages(cursor, since, scope), 1):
            for raw in records:
                counts["fetched"] += 1
                try:
                    raw = client.complete(raw)
                    with sessions() as session:
                        counts[save_record(session, source_id, raw)] += 1
                        session.commit()
                    counts["processed"] += 1
                except Exception as exc:
                    counts["failed"] += 1
                    with sessions() as session:
                        session.add(m.QuarantinedRecord(
                            harvest_run_id=run_id, raw_metadata=raw, reason=str(exc)[:1000]))
                        session.commit()
            update_run(last_cursor=next_cursor)
            if number >= max_pages:
                break
        update_run(status="completed", completed_at=func.now())
    except Exception as exc:
        update_run(status="failed", completed_at=func.now(), error_summary=str(exc)[:1000])
    with sessions() as session:
        return session.get(m.HarvestRun, run_id)
