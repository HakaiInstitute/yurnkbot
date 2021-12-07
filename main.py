import re
from datetime import timedelta

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from lib import ResourceList
from settings import get_settings

settings = get_settings()
app = App(token=settings.slack_bot_token)

resources = ResourceList()


@app.message(re.compile("^resources list$"))
def list_resources(say):
    resources_state = resources.get_state()
    if not len(resources_state):
        say("You have no resources. Use `resources add [resource_name]` to add one.")
        return

    blocks = [{"type": "section",
               "text": {"type": "plain_text", "text": "Here are your team's shared resources:"}}]

    for resource, user, expires in resources_state:
        if user:
            text = f":large_red_square: `{resource}` (locked by: <@{user}>)"
        else:
            text = f":large_green_square: `{resource}`"

        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": text}
        })

    say(blocks=blocks)


@app.message(re.compile("^resources add (\w+)$"))
def add_resource(say, context):
    resource_name = context['matches'][0].lower()
    if resources.add(resource_name):
        say(f"Successfully added resource `{resource_name}`")
    else:
        say(f"Error adding resource `{resource_name}`")


@app.message(re.compile("^resources delete (\w+)$"))
def delete_resource(say, context):
    resource_name = context['matches'][0].lower()
    if resources.delete(resource_name):
        say(f"Successfully deleted resource `{resource_name}`")
    else:
        say(f"Error deleting resource `{resource_name}`")


@app.command("/lock")
@app.command("/yoink")
@app.command("/yurnk")
def lock_resource(ack, say, respond, command, text):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match(
        "(?P<name>\w+)((\s+(?P<time_value>\d+.?\d*)(?P<time_unit>[ymdh]))(\s+(?P<description>.*))?)?",
        text,
        re.IGNORECASE)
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
    resource = resources[resource_name]
    description = options.get("description")

    if not resource:
        respond(f"Resource `{resource_name}` does not exist.")

    success = resource.lock(user_id, d.total_seconds())
    if success:
        text = f"<@{user_id}> yurnked `{resource_name}`" \
               f" (<!date^{resource.expires_time}^expires automatically {{date_pretty}} at {{time}}" \
               f"|Expires at: {resource.expires_datetime}>)"
        if description:
            text += f"\n>{description}"
        say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}])
    else:
        respond(f"Could not obtain lock for resource `{resource_name}`")


@app.command("/release")
def release_resource(ack, say, respond, command):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match("(?P<name>\w+)", text, re.IGNORECASE)
    if not res:
        respond(f"usage: `{command['command']} [resource]")
        return

    options = res.groupdict()

    resource_name = options.get("name").lower()
    resource = resources[resource_name]

    if not resource:
        respond(f"Resource `{resource_name}` does not exist.")

    success = resource.release(user_id)
    if success:
        text = f"`{resource_name}` has been released and is now available"
        say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": text}}])
    else:
        respond(f"Could not release resource `{resource_name}`. Are you sure you are the lock owner?")


if __name__ == '__main__':
    handler = SocketModeHandler(app, settings.slack_app_token)
    handler.start()
