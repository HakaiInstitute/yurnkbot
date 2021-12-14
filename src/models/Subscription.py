from peewee import *

from src.models.BaseModel import BaseModel
from src.models.Resource import Resource


class Subscription(BaseModel):
    resource = ForeignKeyField(Resource, backref="subscriptions", null=False)
    user = CharField(null=False)

    class Meta:
        primary_key = CompositeKey('resource', 'user')
