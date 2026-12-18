"""Run reviewed migrations against an explicitly selected local target."""

from alembic import context
from alembic.util import CommandError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from app.database import database_url
from app.models import Base


def run_migrations() -> None:
    if context.is_offline_mode():
        context.configure(dialect_name="postgresql", version_table_schema="public")
        with context.begin_transaction():
            context.run_migrations()
        return

    url = database_url(migration=True)
    engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"options": "-csearch_path=public", "connect_timeout": 5},
    )
    try:
        with engine.begin() as connection:
            identity = connection.exec_driver_sql(
                "SELECT current_database(), current_user, current_schema(), "
                "host(inet_server_addr()), inet_server_port(), "
                "current_setting('server_version_num')::int / 10000"
            ).one()
            if tuple(identity) != (url.database, url.username, "public", url.host, url.port, 18):
                raise CommandError("Unexpected server, database, schema or migration role")
            context.configure(connection=connection, target_metadata=Base.metadata)
            context.run_migrations()
    except SQLAlchemyError:
        raise CommandError("Local migration connection or operation failed") from None
    finally:
        engine.dispose()


run_migrations()
