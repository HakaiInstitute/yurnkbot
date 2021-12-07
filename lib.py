from datetime import datetime, timedelta
from threading import Timer
from typing import Optional

from slack_bolt import App

from settings import get_settings

settings = get_settings()
app = App(token=settings.slack_bot_token)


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
