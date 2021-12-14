from peewee import *

from src.models.BaseModel import BaseModel
from src.models.Resource import Resource


class Notification(BaseModel):
    resource = ForeignKeyField(Resource, backref="notifications", null=False)
    user = CharField(null=False)

    class Meta:
        primary_key = CompositeKey('resource', 'user')
