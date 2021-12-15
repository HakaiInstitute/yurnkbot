from peewee import *

from models.BaseModel import BaseModel
from models.Resource import Resource


class Subscription(BaseModel):
    resource = ForeignKeyField(
        Resource, backref="subscriptions", null=False, on_delete="cascade"
    )
    user = CharField(null=False)

    class Meta:
        primary_key = CompositeKey("resource", "user")
