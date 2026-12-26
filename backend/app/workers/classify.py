from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app.classify import classify_work, find_duplicates
from app.database import engine

if __name__ == "__main__":
    last_id, decisions = None, 0
    while True:  # batches keep memory use steady
        with Session(engine) as session:
            query = select(m.Work).order_by(m.Work.id).limit(500)
            if last_id:
                query = query.where(m.Work.id > last_id)
            works = session.scalars(query).all()
            if not works:
                break
            decisions += sum(classify_work(session, work) for work in works)
            last_id = works[-1].id
            session.commit()
    with Session(engine) as session:
        candidates = find_duplicates(session)
        session.commit()
    print(f"new decisions={decisions} new duplicate candidates={candidates}")
