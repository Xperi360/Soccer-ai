from contextlib import contextmanager
from typing import Generator

from sqlmodel import SQLModel, Session, create_engine

from .config import settings

engine = create_engine(settings.database_url, echo=settings.debug and True)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    session = Session(engine)
    try:
        yield session
    finally:
        session.close()
