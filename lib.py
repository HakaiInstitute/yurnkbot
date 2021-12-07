from datetime import datetime, timedelta
from threading import Timer
from typing import Optional


class Resource(object):
    def __init__(self, name):
        super().__init__()
        self.name: str = name
        self.current_user: Optional[str] = None
        self.expires_datetime: Optional[datetime] = None
        self.timer: Optional[Timer] = None

    @property
    def expires_time(self):
        return round(self.expires_datetime.timestamp())

    def lock(self, requesting_user: str, seconds: int) -> bool:
        if requesting_user == self.current_user or self.current_user is None:
            self.current_user = requesting_user
            self.expires_datetime = datetime.now() + timedelta(seconds=seconds)
            self.timer = Timer(seconds, self.release, args=[self.current_user])
            self.timer.start()
            return True
        return False

    def release(self, requesting_user: str) -> bool:
        if self.current_user == requesting_user:
            self.current_user = None
            self.timer.cancel()
            self.timer = None
            self.expires_datetime = None
            return True
        return False


class ResourceList(object):
    def __init__(self):
        super().__init__()
        self.resources: dict = {}

    def get_state(self):
        return [(r.name, r.current_user, r.expires_datetime) for r in self.resources.values()]

    def add(self, resource_name) -> bool:
        if resource_name not in self.resources.keys():
            newresource = Resource(resource_name)
            self.resources[resource_name] = newresource
            return True
        return False

    def delete(self, resource_name) -> bool:
        if resource_name in self.resources.keys():
            del self.resources[resource_name]
            return True
        return False

    def __getitem__(self, name: str) -> Optional[Resource]:
        return self.resources.get(name, None)
