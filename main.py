import re
from datetime import timedelta

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.lib import add_resource, add_user_to_notify_when_available_list, auto_expire_resources, \
    delete_resource, format_resources_list_message, list_resources, lock_resource, release_resource
from src.models.Notification import Notification
from src.models.Resource import Resource
from src.models.database import database
from src.settings import get_settings

_settings = get_settings()
app = App(token=_settings.slack_bot_token)


@app.command("/resources")
def handle_list_resources_command(ack, respond):
    ack()
    resources = list_resources()
    if not len(resources):
        respond("You have no resources. Use `resources add [resource_name]` to add one.")
        return

    blocks, attachments = format_resources_list_message(resources)
    respond(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? list$"))
def handle_list_resources_message(say):
    resources = list_resources()
    if not len(resources):
        say("You have no resources. Use `resources add [resource_name]` to add one.")
        return

    blocks, attachments = format_resources_list_message(resources)
    say(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? add (\w+)$"))
def handle_add_resource_message(say, context):
    resource_name = context['matches'][0].lower()
    if add_resource(resource_name):
        say(f"Successfully added resource `{resource_name}`")
    else:
        say(f"Error adding resource `{resource_name}`")


@app.message(re.compile("^resources? delete (\w+)$"))
def handle_delete_resource_message(say, context):
    resource_name = context['matches'][0].lower()
    if delete_resource(resource_name):
        say(f"Successfully deleted resource `{resource_name}`")
    else:
        say(f"Error deleting resource `{resource_name}`")


@app.command("/lock")
@app.command("/yoink")
@app.command("/yurnk")
def handle_lock_resource_command(ack, respond, command, context):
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
    description = options.get("description")

    if not lock_resource(resource_name, user_id, int(d.total_seconds()), description, context):
        respond(f"Could not obtain lock for resource `{resource_name}`")


@app.action("notify-me")
def handle_notify_me_action(ack, respond, payload, context):
    ack()
    user_id = context.get("user_id")
    resource_name = payload.get("value")

    if add_user_to_notify_when_available_list(resource_name, user_id, context):
        respond(f"You will be notified when `{resource_name}` is available.")
    else:
        respond("Error creating notification, try again.")


@app.command("/release")
def handle_release_resource_command(ack, respond, command, context):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match("(?P<name>\w+)", text, re.IGNORECASE)
    if not res:
        respond(f"usage: `{command['command']} [resource]")
        return

    options = res.groupdict()

    resource_name = options.get("name").lower()

    if not release_resource(resource_name, user_id, context):
        respond(
            f"Could not release resource `{resource_name}`. Are you sure you are the lock owner?")


@app.message("help")
def handle_help_message(say):
    blocks_text = "To lock a resource: `/yoink resource_name [lock duration] [message]`\n" \
                  "> `/yoink example-resource 2h \"Testing foo feature\"`\n" \
                  "To release a resource: `/release resource_name`\n" \
                  "> `/release example-resource`\n" \
                  "List shared resources: \n" \
                  "> `/resources`\n" \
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
    # Set INIT=TRUE to setup the db on first run
    if _settings.init:
        with database:
            database.create_tables([Resource, Notification])

    # Start auto expiry thread
    auto_expire_resources()

    # Start the socket listener
    handler = SocketModeHandler(app, _settings.slack_app_token)
    handler.start()
