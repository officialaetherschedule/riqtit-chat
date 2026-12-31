"""Database engine + SERIALIZABLE write helper with retry (spec §1)."""
import time
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings

_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(
            get_settings().database_url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=10,
        )
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def get_session() -> Session:
    get_engine()
    return _SessionLocal()


def serialization_retry(fn, retries: int = 5, base_sleep: float = 0.05):
    """Run `fn(session)` inside a SERIALIZABLE transaction, retrying on
    serialization failures (40001) with exponential backoff."""
    last_error = None
    for attempt in range(retries):
        session = get_session()
        try:
            session.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))
            result = fn(session)
            session.commit()
            return result
        except Exception as e:  # noqa: BLE001
            session.rollback()
            code = getattr(getattr(e, "orig", None), "pgcode", None)
            if code == "40001" or "could not serialize" in str(e).lower():
                last_error = e
                time.sleep(base_sleep * (2**attempt))
                continue
            raise
        finally:
            session.close()
    raise last_error  # type: ignore[misc]


def new_id() -> str:
    return str(uuid.uuid4())
