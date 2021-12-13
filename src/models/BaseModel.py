from peewee import Model

from src.models.database import database


class BaseModel(Model):
    class Meta:
        database = database
