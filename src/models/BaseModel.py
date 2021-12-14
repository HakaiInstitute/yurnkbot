from peewee import Model

from models.database import database


class BaseModel(Model):
    class Meta:
        database = database
