from peewee import ForeignKeyField, CharField, CompositeKey

from .BaseModel import BaseModel
from .Resource import Resource


class Subscription(BaseModel):
    resource = ForeignKeyField(
        Resource, backref="subscriptions", null=False, on_delete="cascade"
    )
    user = CharField(null=False)

    class Meta:
        primary_key = CompositeKey("resource", "user")
