from peewee import PostgresqlDatabase

from ..settings import get_settings

_settings = get_settings()

database = PostgresqlDatabase(
    database=_settings.db_name,
    user=_settings.db_user,
    password=_settings.db_password,
    host=_settings.db_host,
    port=_settings.db_port,
    options=_settings.db_options,
)
