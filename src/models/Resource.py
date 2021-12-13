from peewee import CharField, TimestampField

from src.models.BaseModel import BaseModel


class Resource(BaseModel):
    name = CharField(primary_key=True)
    current_user = CharField(null=True)
    description = CharField(null=True)
    expires_time = TimestampField(null=True)
