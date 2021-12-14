from peewee import SqliteDatabase

from src.settings import get_settings

_settings = get_settings()

database = SqliteDatabase(_settings.db_name, pragmas={'foreign_keys': 1})
