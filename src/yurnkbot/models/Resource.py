import builtins
import threading
from datetime import datetime, timedelta
from typing import Literal

import pendulum
from peewee import BooleanField, CharField, TimestampField

from ..app import app
from ..settings import get_settings
from .BaseModel import BaseModel

_settings = get_settings()

LockRes = Literal["locked", "unavailable", "error"]
ReleaseRes = Literal["released", "not locked", "not owned", "error"]


class Resource(BaseModel):
    name = CharField(primary_key=True)
    current_user = CharField(null=True)
    description = CharField(null=True)
    expires_time = TimestampField(null=True, default=None)
    shared = BooleanField(null=False, default=1)
    ip = CharField(null=True, default=None)

    def lock(
        self, requesting_user: str, seconds: int, description: str = ""
    ) -> LockRes:
        if self.current_user is None or self.current_user == requesting_user:
            self.current_user = requesting_user
            self.description = description
            self.expires_time = datetime.now() + timedelta(seconds=seconds)
            if self.save():
                self._locked_notify_channels()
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
                self._released_notify_subscribed()
                self._released_notify_channels()
                return "released"
        elif self.current_user is None:
            return "not locked"
        elif self.current_user != requesting_user:
            return "not owned"

        return "error"

    @classmethod
    def list(cls) -> builtins.list[Resource]:
        return cls.select().where(cls.shared == 1).order_by(cls.name)

    @classmethod
    def list_expired(cls) -> builtins.list[Resource]:
        return (
            cls.select()
            .where((cls.expires_time <= datetime.now()) & (cls.shared == 1))
            .order_by(cls.expires_time)
        )

    @classmethod
    def list_private(cls) -> builtins.list[Resource]:
        return cls.select().where(cls.shared == 0).order_by(cls.name)

    @classmethod
    def auto_expire(cls):
        threading.Timer(_settings.expiry_poll_interval, cls.auto_expire).start()
        for resource in cls.list_expired():
            resource.release(resource.current_user)

    @property
    def _app_channels(self) -> builtins.list[dict]:
        res = app.client.users_conversations(
            types="public_channel,private_channel", exclude_archived=True
        )
        return res["channels"] if res["ok"] else []

    @property
    def display_name(self) -> str:
        return f"`{self.name}` _{self.ip}_" if self.ip else f"`{self.name}`"

    @property
    def expires_in_human_readable(self) -> str | None:
        if self.expires_time:
            delta = self.expires_time - datetime.now()
            return pendulum.duration(minutes=(delta.seconds // 60)).in_words()
        return None

    def _released_notify_subscribed(self):
        """Notify subscribed users that this resource was released."""
        for sub in self.subscriptions:
            app.client.chat_postMessage(
                user=sub.user,
                channel=sub.user,
                text=f"Resource `{self.name}` is now available",
            )
            # Clear subscription on the resource
            sub.delete_instance()

    def _released_notify_channels(self):
        """Post a channel message sayind that this resource was released."""
        text = f"`{self.name}` has been released and is now available"

        for channel in self._app_channels:
            app.client.chat_postMessage(
                channel=channel["id"],
                blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}],
                text=text,
            )

    def _locked_notify_channels(self):
        """Post a channel message saying that this resource was locked."""
        text = (
            f"<@{self.current_user}> yurnked `{self.name}`"
            f" (<!date^{int(self.expires_time.timestamp())}"
            f"^expires automatically {{date_pretty}} at {{time}}"
            f"|Expires at: {self.expires_time}>)"
        )
        if self.description:
            text += f"\n>{self.description}"

        for channel in self._app_channels:
            app.client.chat_postMessage(
                channel=channel["id"],
                blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}],
                text=text,
            )
