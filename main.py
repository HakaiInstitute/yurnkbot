import re
from datetime import timedelta

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.models.Resource import Resource
from src.models.Subscription import Subscription
from src.models.database import database
from src.settings import get_settings
from src.utils import format_resources_list_message

_settings = get_settings()
app = App(token=_settings.slack_bot_token)


@app.command("/resources")
def handle_list_resources_command(ack, respond):
    ack()
    resources = Resource.list()
    if not len(resources):
        respond("You have no resources. Use `resources add [resource_name]` to add one.")
        return

    blocks, attachments = format_resources_list_message(resources)
    respond(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? list$"))
def handle_list_resources_message(say):
    resources = Resource.list()
    if not len(resources):
        say("You have no resources. Use `resources add [resource_name]` to add one.")
        return

    blocks, attachments = format_resources_list_message(resources)
    say(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? add (\w+)$"))
def handle_add_resource_message(say, context):
    resource_name = context['matches'][0].lower()
    if Resource.create(name=resource_name):
        say(f"Successfully added resource `{resource_name}`")
    else:
        say(f"Error adding resource `{resource_name}`")


@app.message(re.compile("^resources? delete (\w+)$"))
def handle_delete_resource_message(say, context):
    resource_name = context['matches'][0].lower()
    if Resource.get(name=resource_name).delete_instance():
        say(f"Successfully deleted resource `{resource_name}`")
    else:
        say(f"Error deleting resource `{resource_name}`")


@app.command("/lock")
@app.command("/yoink")
@app.command("/yurnk")
def handle_lock_resource_command(ack, say, respond, command):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match(
        "(?P<name>\w+)((\s+(?P<time_value>\d+.?\d*)(?P<time_unit>[ymdh]))(\s+(?P<description>.*))?)?",
        text, re.IGNORECASE)
    if not res:
        respond(f"usage: `{command['command']} [resource] [expiry = 24h] [message = \"\"]`")
        return

    options = res.groupdict()

    # Calculate expiry time seconds
    time_value = float(options.get("time_value") or 24)
    time_unit = (options.get("time_unit") or "h").lower()

    if time_unit == 'y':
        d = timedelta(days=time_value * 365)
    elif time_unit == 'm':
        d = timedelta(days=time_value * 30)
    elif time_unit == 'd':
        d = timedelta(days=time_value)
    else:
        d = timedelta(hours=time_value)

    resource_name = options.get("name").lower()
    resource = Resource.get(name=resource_name)
    description = options.get("description")

    lock_res = resource.lock(user_id, int(d.total_seconds()), description)
    if lock_res == "unavailable":
        # Ask user if they want to be notified when resource is free.
        respond(
            text=f"Could not obtain the lock for `{resource.name}`. It is currently in use by "
                 f"<@{resource.current_user}>",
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
    elif lock_res == "locked":
        text = f"<@{user_id}> yurnked `{resource.name}`" \
               f" (<!date^{int(resource.expires_time.timestamp())}" \
               f"^expires automatically {{date_pretty}} at {{time}}" \
               f"|Expires at: {resource.expires_time}>)"
        if description:
            text += f"\n>{description}"

        say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}],
            text=text)
    else:
        # Error
        respond(f"Error while obtaining lock for resource `{resource_name}`.")


@app.action("notify-me")
def handle_notify_me_action(ack, respond, payload, context):
    ack()
    user_id = context.get("user_id")
    resource_name = payload.get("value")
    resource = Resource.get(name=resource_name)

    res = (Subscription
           .replace(resource=resource, user=user_id)
           .execute())

    if res:
        context.client.chat_postMessage(
            user=resource.current_user,
            channel=resource.current_user,
            text=f"Heads up! <@{user_id}> wants to use `{resource_name}` too.\n"
                 f"Don't forget to release it when you're done."
        )

        respond(f"You will be notified when `{resource_name}` is available.")
    else:
        respond("Error creating notification, try again.")


@app.command("/release")
def handle_release_resource_command(ack, respond, command):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match("(?P<name>\w+)", text, re.IGNORECASE)
    if not res:
        respond(f"usage: `{command['command']} [resource]")
        return

    options = res.groupdict()

    resource_name = options.get("name").lower()
    resource = Resource.get(name=resource_name)

    release_res = resource.release(user_id)

    if release_res == "released":
        pass
    elif release_res == "not locked":
        respond(f"Resource `{resource_name} is not currently locked.")
    elif release_res == "not owned":
        respond(f"Can't release `{resource_name} since you don't hold the lock for it.")
    else:
        respond(f"Error releasing resource `{resource_name}`. Try again?")


@app.message("help")
def handle_help_message(say):
    blocks_text = "To lock a resource: /yoink resource_name [lock duration] [message]\n" \
                  "> `/yoink example-resource 2h \"Testing foo feature\"`\n" \
                  "To release a resource: /release resource_name\n" \
                  "> `/release example-resource`\n" \
                  "List shared resources:\n" \
                  "> `/resources`\n" \
                  "To get notifications on a public channel when " \
                  "resources are locked and released:\n" \
                  "> `/invite @yurnkbot` to the channel\n" \
                  "Here are some things you can tell me to do via DM:\n" \
                  "> Display this message: `help`\n" \
                  "> List shared resources: `resources list`\n" \
                  "> Add a shared resource: `resources add [name]`\n" \
                  "> Delete a shared resource: `resources delete [name]`"
    say(blocks=[{"type": "section",
                 "text": {"type": "mrkdwn", "text": blocks_text}}])


@app.message(re.compile(".+"))
def catch_bad_messages(say, context):
    blocks_text = f"Unrecognized command `{context.matches[0]}`.\n" \
                  "Here are some things you can tell me to do:"

    attachment_text = "Learn how to use Yoink: `help`\n" \
                      "List shared resources: `resources list`\n" \
                      "Add a shared resource: `resources add [name]`\n" \
                      "Delete a shared resource: `resources delete [name]`"

    say(blocks=[{"type": "section",
                 "text": {"type": "mrkdwn", "text": blocks_text}}],
        attachments=[{
            "mrkdwn_in": ["text"],
            "text": attachment_text,
            "fallback": attachment_text
        }]
        )


@app.use
def db_connect(next):
    with database:
        next()


if __name__ == '__main__':
    # Set INIT=TRUE to set up the db on first run
    if _settings.init:
        with database:
            database.create_tables([Resource, Subscription])

    # Start auto expiry thread
    Resource.auto_expire()

    # Start the socket listener
    handler = SocketModeHandler(app, _settings.slack_app_token)
    handler.start()
