from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Event


def get_single_event(db: Session) -> Event | None:
    """Return the single Festival Wachín event record, if present."""
    return db.execute(select(Event).limit(1)).scalar_one_or_none()
