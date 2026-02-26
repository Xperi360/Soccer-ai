from contextlib import contextmanager
import psycopg2

from app.config import settings


@contextmanager
def get_db():
    connection = psycopg2.connect(settings.database_url)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
