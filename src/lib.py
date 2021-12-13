import threading
from datetime import datetime, timedelta
from typing import List, Optional

from slack_bolt import App

from src.models.Resource import Resource
from src.models.database import database
from src.settings import get_settings

_settings = get_settings()
app = App(token=_settings.slack_bot_token)


def lock_resource(resource_name: str, requesting_user: str, seconds: int,
                  description: Optional[str] = "") -> bool:
    expires = datetime.now() + timedelta(seconds=seconds)

    if (Resource
            .update(current_user=requesting_user, description=description, expires_time=expires)
            .where((Resource.name == resource_name) & (Resource.current_user.is_null()))
            .orwhere((Resource.name == resource_name) & (Resource.current_user == requesting_user))
            .execute()):
        text = f"<@{requesting_user}> yurnked `{resource_name}`" \
               f" (<!date^{int(expires.timestamp())}^expires automatically {{date_pretty}} at {{time}}" \
               f"|Expires at: {expires}>)"
        if description:
            text += f"\n>{description}"

        app.client.chat_postMessage(
            channel=_settings.messages_channel,
            blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}],
            text=text
        )
        return True
    return False


def release_resource(resource_name: str, requesting_user: str) -> bool:
    if (Resource
            .update(current_user=None, description=None, expires_time=None)
            .where((Resource.name == resource_name) & (Resource.current_user == requesting_user))
            .execute()):
        text = f"`{resource_name}` has been released and is now available"
        blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": text}}]
        app.client.chat_postMessage(
            channel=_settings.messages_channel,
            blocks=blocks,
            text=text
        )
        return True
    return False


def list_resources() -> List[Resource]:
    return (Resource
            .select(Resource.name, Resource.current_user, Resource.expires_time)
            .order_by(Resource.name))


def list_expired_resources() -> List[Resource]:
    return (Resource
            .select(Resource.name, Resource.current_user, Resource.expires_time)
            .where(Resource.expires_time <= datetime.now())
            .order_by(Resource.expires_time))


def add_resource(resource_name: str) -> bool:
    return (Resource
            .insert(name=resource_name, expires_time=None)
            .execute())


def delete_resource(resource_name: str) -> bool:
    return (Resource
            .delete()
            .where((Resource.name == resource_name))
            .execute())


def auto_expire_resources():
    threading.Timer(_settings.expiry_poll_interval, auto_expire_resources).start()
    with database:
        for resource in list_expired_resources():
            release_resource(resource.name, resource.current_user)


def resources_to_blocks(resources):
    blocks = [{"type": "section",
               "text": {"type": "plain_text", "text": "Here are your team's shared resources:"}}]

    attachments = []
    for resource in resources:
        if resource.current_user:
            attachments.append({
                "mrkdwn_in": ["text"],
                "color": "danger",
                "text": f"`{resource.name}` (locked by: <@{resource.current_user}>)",
                "fallback": f"`{resource.name}` (locked by: <@{resource.current_user}>)"
            })
        else:
            attachments.append({
                "mrkdwn_in": ["text"],
                "text": f"`{resource.name}`",
                "fallback": f"`{resource.name}`"
            })

    return blocks, attachments
