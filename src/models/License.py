from peewee import *

from models.BaseModel import BaseModel
from models.Resource import Resource


class License(BaseModel):
    name = CharField(primary_key=True)
    num_licenses = IntegerField(default=1, null=False)
    resources = ManyToManyField(Resource,
                                backref="licenses",
                                on_delete="RESTRICT",
                                on_update="CASCADE")

    @property
    def license_available(self) -> bool:
        return len(self.resources) < self.num_licenses

    def attach(self, resource: 'Resource') -> str:
        if self.license_available:
            self.resources.add(resource)
            if self.save():
                return "attached"
        else:
            return "none available"
        return "error"

    def detach(self, resource: 'Resource') -> str:
        if resource in self.resources:
            self.resources.remove(resource)
            if self.save():
                return "detached"
        else:
            return "not attached"
        return "error"

    def move(self, from_resource: 'Resource', to_resource: 'Resource') -> str:
        if from_resource in self.resources:
            self.resources.remove(from_resource)
            self.resources.add(to_resource)
            if self.save():
                return "moved"
        else:
            return "not attached"
        return "error"
