import threading
from datetime import datetime, timedelta
from typing import List, Literal

from peewee import CharField, TimestampField
from slack_bolt import App

from models.BaseModel import BaseModel
from settings import get_settings

_settings = get_settings()
app = App(token=_settings.slack_bot_token)

LockRes = Literal["locked", "unavailable", "error"]
ReleaseRes = Literal["released", "not locked", "not owned", "error"]


class Resource(BaseModel):
    name = CharField(primary_key=True)
    current_user = CharField(null=True)
    description = CharField(null=True)
    expires_time = TimestampField(null=True, default=None)

    def lock(self, requesting_user: str, seconds: int, description: str = "") -> LockRes:
        if self.current_user is None or self.current_user == requesting_user:
            self.current_user = requesting_user
            self.description = description
            self.expires_time = datetime.now() + timedelta(seconds=seconds)
            if self.save():
                return "locked"
        else:
            return "unavailable"

        return "error"

    def release(self, requesting_user: str) -> ReleaseRes:
        if self.current_user == requesting_user:
            self.current_user = None
            self.description = None
            self.expires_time = None
            if self.save():
                self.notify_subscribed()
                self.notify_channels()
                return "released"
        elif self.current_user is None:
            return "not locked"
        elif self.current_user != requesting_user:
            return "not owned"

        return "error"

    @classmethod
    def list(cls) -> List['Resource']:
        return (cls
                .select(cls.name, cls.current_user, cls.expires_time)
                .order_by(cls.name))

    @classmethod
    def list_expired(cls) -> List['Resource']:
        return (cls
                .select(cls.name, cls.current_user, cls.expires_time)
                .where(cls.expires_time <= datetime.now())
                .order_by(cls.expires_time))

    @classmethod
    def auto_expire(cls):
        threading.Timer(_settings.expiry_poll_interval, cls.auto_expire).start()
        for resource in cls.list_expired():
            resource.release(resource.current_user)

    def notify_subscribed(self):
        for sub in self.subscriptions:
            app.client.chat_postMessage(
                user=sub.user,
                channel=sub.user,
                text=f"Resource `{self.name}` is now available",
            )
            # Clear subscription on the resource
            sub.delete_instance()

    def notify_channels(self):
        # Post a message to the bot channel telling everyone it has been released
        text = f"`{self.name}` has been released and is now available"

        res = app.client.users_conversations(types="public_channel,private_channel",
                                             exclude_archived=True)
        if res["ok"]:
            for channel in res["channels"]:
                app.client.chat_postMessage(
                    channel=channel["id"],
                    blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}],
                    text=text
                )
