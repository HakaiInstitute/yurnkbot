import threading
from datetime import datetime, timedelta
from typing import List, Optional

from slack_bolt import App

from src.models.Notification import Notification
from src.models.Resource import Resource
from src.models.database import database
from src.settings import get_settings

_settings = get_settings()
app = App(token=_settings.slack_bot_token)


def lock_resource(resource_name: str, requesting_user: str, seconds: int,
                  description: Optional[str] = "", context: dict = None) -> bool:
    expires = datetime.now() + timedelta(seconds=seconds)

    resource = Resource.get(Resource.name == resource_name)

    if resource.current_user is not None and resource.current_user != requesting_user:
        channel_id = context.get("channel_id")

        # Ask user if they want to be notified when resource is free.
        app.client.chat_postEphemeral(
            user=requesting_user,
            channel=channel_id,
            text=f"Could not obtain the lock for `{resource.name}`. It is currently in use by <@{resource.current_user}>",
            blocks=[
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"Could not obtain the lock for `{resource.name}`. "
                                f"It is currently in use by <@{resource.current_user}>"
                    }
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {
                                "type": "plain_text",
                                "text": "Notify me when available :bell:",
                                "emoji": True
                            },
                            "value": resource.name,
                            "action_id": "notify-me"
                        }
                    ]
                }
            ])
        return True

    elif (Resource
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


def release_resource(resource_name: str, requesting_user: str, context: dict = None) -> bool:
    if (Resource
            .update(current_user=None, description=None, expires_time=None)
            .where((Resource.name == resource_name) & (Resource.current_user == requesting_user))
            .execute()):

        # Notify the subscribed users
        users_to_notify = (Notification
                           .select(Notification.user)
                           .where(Notification.resource == resource_name))

        for notification in users_to_notify:
            client = context.get("client")
            client.chat_postMessage(
                user=notification.user,
                channel=notification.user,
                text=f"Resource `{resource_name}` is now available",

            )

        # Clear notification subscriptions on the resource
        (Notification
         .delete()
         .where((Notification.resource == resource_name))
         .execute())

        # Post a message to the bot channel telling everyone it has been released
        text = f"`{resource_name}` has been released and is now available"
        blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": text}}]
        app.client.chat_postMessage(
            channel=_settings.messages_channel,
            blocks=blocks,
            text=text
        )

        return True
    return False


def add_user_to_notify_when_available_list(resource_name: str, requesting_user: str,
                                           context: dict) -> bool:
    res = (Notification
           .replace(resource=resource_name, user=requesting_user)
           .execute())
    resource = Resource.get(name=resource_name)

    context.client.chat_postMessage(
        user=resource.current_user,
        channel=resource.current_user,
        text=f"Heads up! <@{requesting_user}> wants to use `{resource_name}` too.\n"
             f"Don't forget to release it when you're done."
    )

    return res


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
    return Resource.create(name=resource_name, expires_time=None)


def delete_resource(resource_name: str) -> bool:
    return Resource.get(Resource.name == resource_name).delete_instance()


def auto_expire_resources():
    threading.Timer(_settings.expiry_poll_interval, auto_expire_resources).start()
    with database:
        for resource in list_expired_resources():
            release_resource(resource.name, resource.current_user)


def format_resources_list_message(resources):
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
