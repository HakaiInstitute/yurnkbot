import re
from datetime import timedelta

import peewee

# Use the websocket-client adapter rather than slack_sdk's built-in client, which can
# wedge in a reconnect loop of BrokenPipeErrors after a network drop.
from slack_bolt.adapter.socket_mode.websocket_client import SocketModeHandler

from .app import app
from .models.database import database
from .models.License import License
from .models.Resource import Resource
from .models.Subscription import Subscription
from .settings import get_settings
from .utils import format_license_list_message, format_resources_list_message
from .watchdog import start_watchdog

_settings = get_settings()


@app.command("/resources")
def handle_list_resources_command(ack, respond):
    ack()
    resources = Resource.list()
    if not len(resources):
        respond(
            "You have no resources. "
            "Use `resources add [resource_name] [ip: optional]` to add one."
        )
        return

    blocks, attachments = format_resources_list_message(resources)
    respond(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? list$", re.IGNORECASE))
@app.message(re.compile("^list resources$", re.IGNORECASE))
def handle_list_resources_message(say):
    resources = Resource.list()
    if not len(resources):
        say(
            "You have no resources. "
            "Use `resources add [resource_name] [ip: optional]` to add one."
        )
        return

    blocks, attachments = format_resources_list_message(resources)
    say(blocks=blocks, attachments=attachments)


@app.message(re.compile("^resources? list private$", re.IGNORECASE))
@app.message(re.compile("^private resources? list", re.IGNORECASE))
@app.message(re.compile("^list private resources$", re.IGNORECASE))
def handle_list_private_resources_message(say):
    resources = Resource.list_private()
    if not len(resources):
        say(
            "You have no private resources. "
            "Use `private resources add [resource_name] [ip: optional]` to add one."
        )
        return

    blocks, attachments = format_resources_list_message(
        resources, header="Here are your team's private resources:"
    )
    say(blocks=blocks, attachments=attachments)


@app.message(
    re.compile(r"^resources? add ([\w-]+)\s?(\d+\.\d+\.\d+\.\d+)?$", re.IGNORECASE)
)
@app.message(
    re.compile(r"^add resource ([\w-]+)\s?(\d+\.\d+\.\d+\.\d+)?$", re.IGNORECASE)
)
def handle_add_resource_message(say, context):
    [resource_name, resource_ip] = context["matches"]
    resource_name = resource_name.lower()
    try:
        Resource.create(name=resource_name, ip=resource_ip)
        say(f"Successfully added resource `{resource_name}`")
    except peewee.PeeweeException:
        say(
            f"Error adding resource `{resource_name}`. "
            f"Check that it does not already exist."
        )


@app.message(
    re.compile(
        r"^update resources?(?: ip)? ([\w-]+) (\d+\.\d+\.\d+\.\d+)$", re.IGNORECASE
    )
)
@app.message(
    re.compile(
        r"^update(?: resource)? ([\w-]+) ip(?: to)? (\d+\.\d+\.\d+\.\d+)$",
        re.IGNORECASE,
    )
)
@app.message(
    re.compile(r"^resources? update ip ([\w-]+) (\d+\.\d+\.\d+\.\d+)$", re.IGNORECASE)
)
@app.message(
    re.compile(
        r"^resources? update address ([\w-]+) (\d+\.\d+\.\d+\.\d+)$", re.IGNORECASE
    )
)
def handle_update_resource_ip(say, context):
    resource_name = context["matches"][0].lower()
    resource_ip = context["matches"][1].lower()
    try:
        resource = Resource.get(name=resource_name)
        resource.ip = resource_ip
        resource.save()
        say(f"Successfully updated resource `{resource_name}` IP to `{resource_ip}`")
    except peewee.DoesNotExist:
        say(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return
    except peewee.PeeweeException:
        say(f"Error updating resource `{resource_name}`")


@app.message(
    re.compile(
        r"^private resources? add ([\w-]+)\s?(\d+\.\d+\.\d+\.\d+)?$", re.IGNORECASE
    )
)
@app.message(
    re.compile(
        r"^add private resource ([\w-]+)\s?(\d+\.\d+\.\d+\.\d+)?$", re.IGNORECASE
    )
)
def handle_add_private_resource_message(say, context):
    resource_name = context["matches"][0].lower()
    resource_ip = context["matches"][1].lower()
    user_id = context.get("user_id")
    try:
        Resource.create(
            name=resource_name, current_user=user_id, ip=resource_ip, shared=0
        )
        say(f"Successfully added private resource `{resource_name}`")
    except peewee.PeeweeException:
        say(
            f"Error adding resource `{resource_name}`. "
            f"Check that it does not already exist."
        )


@app.message(re.compile(r"^resources? delete ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^delete resource ([\w-]+)$", re.IGNORECASE))
def handle_delete_resource_message(say, context):
    resource_name = context["matches"][0].lower()
    try:
        resource = Resource.get(name=resource_name)
        resource.delete_instance(recursive=True)
        say(f"Successfully deleted resource `{resource_name}`")
    except peewee.DoesNotExist:
        say(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return
    except peewee.PeeweeException:
        say(f"Error deleting resource `{resource_name}`")


@app.command("/lock")
@app.command("/yoink")
@app.command("/yurnk")
def handle_lock_resource_command(ack, respond, command):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match(
        r"(?P<name>\w+)((\s+(?P<time_value>\d+.?\d*)(?P<time_unit>[YMdhm]))(\s+(?P<description>.*))?)?",
        text,
        re.IGNORECASE,
    )
    if not res:
        respond(
            f'usage: `{command["command"]} [resource] [expiry = 24h] [message = ""]`'
        )
        return

    options = res.groupdict()

    # Calculate expiry time seconds
    time_value = float(options.get("time_value") or 12)
    time_unit = options.get("time_unit") or "h"

    if time_unit == "Y":
        d = timedelta(days=time_value * 365)
    elif time_unit == "M":
        d = timedelta(days=time_value * 30)
    elif time_unit == "d":
        d = timedelta(days=time_value)
    elif time_unit == "m":
        d = timedelta(minutes=time_value)
    else:
        d = timedelta(hours=time_value)

    resource_name = options.get("name").lower()
    description = options.get("description")

    try:
        resource = Resource.get(name=resource_name)
    except peewee.DoesNotExist:
        respond(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return

    lock_res = resource.lock(user_id, int(d.total_seconds()), description)
    if lock_res == "locked":
        pass  # Notifications pushed by Resource
    elif lock_res == "unavailable":
        # Ask user if they want to be notified when resource is free.
        respond(
            text=f"Could not obtain the lock for `{resource.name}`. "
            f"It is currently in use by <@{resource.current_user}>",
            blocks=[
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"Could not obtain the lock for `{resource.name}`. "
                        f"It is currently in use by <@{resource.current_user}>",
                    },
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {
                                "type": "plain_text",
                                "text": "Notify me when available :bell:",
                                "emoji": True,
                            },
                            "value": resource.name,
                            "action_id": "notify-me",
                        }
                    ],
                },
            ],
        )
    else:
        # Error
        respond(f"Error while obtaining lock for resource `{resource_name}`.")


@app.action("notify-me")
def handle_notify_me_action(ack, respond, payload, context):
    ack()
    user_id = context.get("user_id")
    resource_name = payload.get("value")
    try:
        resource = Resource.get(name=resource_name)
    except peewee.DoesNotExist:
        respond(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return

    res = Subscription.replace(resource=resource, user=user_id).execute()

    if res:
        context.client.chat_postMessage(
            user=resource.current_user,
            channel=resource.current_user,
            text=f"Heads up! <@{user_id}> wants to use `{resource_name}` too.\n"
            f"Don't forget to release it when you're done.",
        )

        respond(f"You will be notified when `{resource_name}` is available.")
    else:
        respond("Error creating notification, try again.")


@app.command("/release")
def handle_release_resource_command(ack, respond, command):
    ack()
    text = command.get("text", "")
    user_id = command.get("user_id")

    res = re.match(r"(?P<name>\w+)", text, re.IGNORECASE)
    if not res:
        respond(f"usage: `{command['command']} [resource]")
        return

    options = res.groupdict()

    resource_name = options.get("name").lower()
    try:
        resource = Resource.get(name=resource_name)
    except peewee.DoesNotExist:
        respond(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return

    release_res = resource.release(user_id)

    if release_res == "released":
        pass  # Notifications pushed by Resource
    elif release_res == "not locked":
        respond(f"Resource `{resource_name} is not currently locked.")
    elif release_res == "not owned":
        respond(f"Can't release `{resource_name} since you don't hold the lock for it.")
    else:
        respond(f"Error releasing resource `{resource_name}`. Try again?")


@app.message(re.compile(r"^licenses? add ([\w-]+)(?:\s([1-9]\d*))?$", re.IGNORECASE))
@app.message(re.compile(r"^add license ([\w-]+)(?:\s([1-9]\d*))?$", re.IGNORECASE))
def handle_add_license_message(say, context):
    license_name = context["matches"][0].lower()
    num_licenses = int(context["matches"][1] or 1)
    try:
        License.create(name=license_name, num_licenses=num_licenses)
        say(f"Successfully added {num_licenses} license(s) for `{license_name}`")
        return
    except peewee.IntegrityError:
        say(
            f"Error adding license, it probably already exists.\n"
            f"Try updating the number of licenses instead: "
            f"`license update {license_name} {num_licenses}`"
        )
        return
    except peewee.PeeweeException:
        say(f"Error adding license `{license_name}`")


@app.message(re.compile(r"^licenses? update ([\w-]+) ([1-9]\d*)$", re.IGNORECASE))
@app.message(re.compile(r"^update license ([\w-]+) ([1-9]\d*)$", re.IGNORECASE))
def handle_update_license_message(say, context):
    license_name = context["matches"][0].lower()
    num_licenses = int(context["matches"][1])
    try:
        License.replace(name=license_name, num_licenses=num_licenses).execute()
        say(f"Successfully updated `{license_name}` to have {num_licenses} license(s)")
    except peewee.PeeweeException:
        say(f"Error adding license `{license_name}`")


@app.message(re.compile(r"^licenses? delete ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^delete license ([\w-]+)$", re.IGNORECASE))
def handle_delete_license_message(say, context):
    license_name = context["matches"][0].lower()
    try:
        License.get(name=license_name).delete_instance(recursive=True)
        say(f"Successfully deleted license `{license_name}`")
    except peewee.DoesNotExist:
        say(f"License {license_name} does not exist, so it was not deleted.")
    except peewee.PeeweeException:
        say(f"Error deleting license `{license_name}`")


@app.message(re.compile(r"^licenses? ([\w-]+) attach ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^attach license ([\w-]+) to ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^add ([\w-]+) to ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^attach ([\w-]+) to ([\w-]+)$", re.IGNORECASE))
def handle_attach_license_message(say, context):
    license_name = context["matches"][0].lower()
    resource_name = context["matches"][1].lower()

    try:
        license = License.get(name=license_name)
    except peewee.DoesNotExist:
        say(
            f"License `{license_name}` does not exist. "
            f"You can add it with `license add {license_name} 1`"
        )
        return

    try:
        resource = Resource.get(name=resource_name)
    except peewee.DoesNotExist:
        say(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return

    attach_res = license.attach(resource)
    if attach_res == "attached":
        say(f"Successfully attached `{license_name}` to resource `{resource_name}`")
    elif attach_res == "none available":
        say(f"No more licenses for `{license_name}` are available")
    else:
        say("Error attaching license")


@app.message(re.compile(r"^licenses? ([\w-]+) detach ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^detach license ([\w-]+) from ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^remove ([\w-]+) from ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^detach ([\w-]+) from ([\w-]+)$", re.IGNORECASE))
def handle_detach_license_message(say, context):
    license_name = context["matches"][0].lower()
    resource_name = context["matches"][1].lower()

    try:
        license = License.get(name=license_name)
    except peewee.DoesNotExist:
        say(
            f"License `{license_name}` does not exist. "
            f"You can add it with `license add {license_name} 1`"
        )
        return

    try:
        resource = Resource.get(name=resource_name)
    except peewee.DoesNotExist:
        say(
            f"Resource `{resource_name}` does not exist. "
            f"You can add it with `resource add {resource_name}`"
        )
        return

    detach_res = license.detach(resource)
    if detach_res == "detached":
        say(f"Successfully attached `{license_name}` from resource `{resource_name}`")
    elif detach_res == "not attached":
        say(f"Licenses was not attached to `{resource_name}`")
    else:
        say("Error detaching license")


@app.message(re.compile(r"^move ([\w-]+) from ([\w-]+) to ([\w-]+)$", re.IGNORECASE))
def handle_move_license_message(say, context):
    license_name = context["matches"][0].lower()
    from_resource_name = context["matches"][1].lower()
    to_resource_name = context["matches"][2].lower()

    try:
        license = License.get(name=license_name)
    except peewee.DoesNotExist:
        say(
            f"License `{license_name}` does not exist. "
            f"You can add it with `license add {license_name} 1`"
        )
        return

    try:
        from_resource = Resource.get(name=from_resource_name)
    except peewee.DoesNotExist:
        say(
            f"Resource `{from_resource_name}` does not exist. "
            f"You can add it with `resource add {from_resource_name}`"
        )
        return

    try:
        to_resource = Resource.get(name=to_resource_name)
    except peewee.DoesNotExist:
        say(
            f"Resource `{to_resource_name}` does not exist. "
            f"You can add it with `resource add {to_resource_name}`"
        )
        return

    move_res = license.move(from_resource, to_resource)
    if move_res == "moved":
        say(
            f"Successfully moved `{license_name}` from `{from_resource_name}` "
            f"to `{to_resource_name}`"
        )
    elif move_res == "not attached":
        say(f"Licenses was not attached to `{from_resource_name}`")
    else:
        say("Error moving license")


@app.message(re.compile(r"^where is ([\w-]+)$", re.IGNORECASE))
@app.message(re.compile(r"^find ([\w-]+)$", re.IGNORECASE))
def handle_find_license_message(say, context):
    license_name = context["matches"][0].lower()
    try:
        license = License.get(name=license_name)
    except peewee.DoesNotExist:
        say(
            f"License `{license_name}` does not exist. "
            f"You can add it with `license add {license_name} 1`"
        )
        return

    resources = license.resources
    if not len(resources):
        say(f"`{license_name}` is not located on any resources.")
        return

    blocks = [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"`{license_name}` is located on:"},
        }
    ]
    attachments = [
        {"mrkdwn_in": ["text"], "text": f"`{res}`", "fallback": f"`{res}`"}
        for res in resources
    ]

    say(blocks=blocks, attachments=attachments)


@app.message(re.compile("^licenses? list$", re.IGNORECASE))
@app.message(re.compile("^list licenses$", re.IGNORECASE))
def handle_list_licenses_message(say):
    licenses = License.select()

    if not len(licenses):
        say(
            "You have no shared licenses. "
            "Use `license add [resource_name] [num_licenses=1]` to add one."
        )
        return

    blocks, attachments = format_license_list_message(licenses)
    say(blocks=blocks, attachments=attachments)


@app.message("help")
def handle_help_message(say):
    blocks_text = (
        "To lock a resource: /yoink resource_name [lock duration] [message]\n"
        '> `/yoink example-resource 2h "Testing foo feature"`\n'
        "To release a resource: /release resource_name\n"
        "> `/release example-resource`\n"
        "List shared resources:\n"
        "> `/resources`\n"
        "To get notifications on a public channel when "
        "resources are locked and released:\n"
        "> `/invite @yurnkbot` to the channel\n"
        "Here are some things you can tell me to do with resources via DM: \n"
        "> List shared resources: `resources list`\n"
        "> Add a shared resource: `resources add [name] [ip]`\n"
        # "> List private resources: `private resources list`\n"
        # "> Add a private resource: `private resource add [name] [ip]`\n"
        "> Update resource IP address: `update resource [name] ip to [ip]`\n"
        "> Delete a shared or private resource: `resources delete [name]`\n"
        # "...with licenses:\n"
        # "> Add some software licenses: `license add [name] [num_licenses=1]`\n"
        # "> Delete software licenses: `license delete [name]`\n"
        # "> Update the number of licenses: `license update [name] [num_licenses]`\n"
        # "> Attach licenses to a resource: `attach [license] to [resource]`\n"
        # "> Detach license from a resource: `detach [license] from [resource]`\n"
        # "> Move a software license: `move [license] from [resource] to [resource]`\n"
        # "> Get a list of licenses: `licenses list`\n"
        # "> Find the resources a license is located on: `find [license]` \n"
        "Similarly phrased messages should invoke the same action."
    )
    say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": blocks_text}}])


@app.message(re.compile(".+"))
def catch_bad_messages(say, context):
    blocks_text = (
        f"Unrecognized command `{context.matches[0]}`.\n"
        "Type `help` for a list of options."
    )

    say(blocks=[{"type": "section", "text": {"type": "mrkdwn", "text": blocks_text}}])


if __name__ == "__main__":
    # Set INIT=TRUE to set up the db on first run
    if _settings.init:
        with database:
            database.create_tables(
                [Resource, Subscription, License, License.resources.get_through_model()]
            )

    # Start auto expiry thread
    Resource.auto_expire()

    # Start the socket listener
    handler = SocketModeHandler(app, _settings.slack_app_token)

    # Exit if the connection stays down so the container restart policy kicks in
    start_watchdog(
        handler.client.is_connected,
        timeout=_settings.watchdog_timeout,
        interval=_settings.watchdog_interval,
    )
    handler.start()
