from datetime import datetime, timedelta
from threading import Timer
from typing import Optional

from pydantic import BaseModel
from redis.client import Redis
from slack_bolt import App

from settings import get_settings

settings = get_settings()
app = App(token=settings.slack_bot_token)
redis = Redis(host=settings.redis_host, port=settings.redis_port, db=settings.redis_db)


class ResourceBackup(BaseModel):
    name: str
    expires_time: Optional[int]
    current_user: Optional[str]


class Resource(object):
    def __init__(self, name):
        super().__init__()
        self.name: str = name
        self.current_user: Optional[str] = None
        self.expires_datetime: Optional[datetime] = None
        self.timer: Optional[Timer] = None

    @property
    def expires_time(self) -> Optional[int]:
        if self.expires_datetime:
            return round(self.expires_datetime.timestamp())
        return None

    def lock(self, requesting_user: str, seconds: int, description: Optional[str] = "") -> bool:
        if requesting_user == self.current_user or self.current_user is None:
            self.current_user = requesting_user
            self.expires_datetime = datetime.now() + timedelta(seconds=seconds)
            self.timer = Timer(seconds, self.release, args=[self.current_user])
            self.timer.start()

            text = f"<@{requesting_user}> yurnked `{self.name}`" \
                   f" (<!date^{self.expires_time}^expires automatically {{date_pretty}} at {{time}}" \
                   f"|Expires at: {self.expires_datetime}>)"
            if description:
                text += f"\n>{description}"
            app.client.chat_postMessage(channel=settings.messages_channel, blocks=[
                {"type": "section", "text": {"type": "mrkdwn", "text": text}}])
            return True
        return False

    def release(self, requesting_user: str) -> bool:
        if self.current_user == requesting_user:
            self.current_user = None
            self.timer.cancel()
            self.timer = None
            self.expires_datetime = None

            text = f"`{self.name}` has been released and is now available"
            blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": text}}]
            app.client.chat_postMessage(channel=settings.messages_channel, blocks=blocks)
            return True
        return False

    def dumps(self) -> str:
        return ResourceBackup(name=self.name, expires_time=self.expires_time,
                              current_user=self.current_user).json()

    @classmethod
    def from_backup(cls, bkp: ResourceBackup):
        new = cls(bkp.name)

        if bkp.expires_time and (seconds := bkp.expires_time - datetime.now().timestamp()) > 0:
            new.current_user = bkp.current_user
            new.expires_datetime = datetime.fromtimestamp(bkp.expires_time)
            new.timer = Timer(seconds, new.release, args=[bkp.current_user])

        return new


class ResourceList(object):
    def __init__(self):
        super().__init__()
        self.resources: dict = {}

    def get_state(self):
        resources = [(r.name, r.current_user, r.expires_datetime) for r in self.resources.values()]
        resources.sort(key=lambda r: r[0])
        return resources

    def add(self, resource) -> bool:
        if resource.name not in self.resources.keys():
            self.resources[resource.name] = resource
            return True
        return False

    def delete(self, resource_name) -> bool:
        if resource_name in self.resources.keys():
            del self.resources[resource_name]
            return True
        return False

    def __getitem__(self, name: str) -> Optional[Resource]:
        return self.resources.get(name, None)

    def __iter__(self):
        return iter(self.resources.values())


def backup_resources(resources: ResourceList):
    redis.delete("resources")
    for resource in resources:
        redis.rpush("resources", resource.name)
        redis.set(f"resource:{resource.name}", resource.dumps())


def load_resources() -> ResourceList:
    resource_list = ResourceList()

    while redis.llen("resources") != 0:
        name = redis.lpop("resources").decode()
        str_resource = redis.get(f"resource:{name}")
        bkp = ResourceBackup.parse_raw(str_resource, content_type="json")
        resource = Resource.from_backup(bkp)
        resource_list.add(resource)

    return resource_list
