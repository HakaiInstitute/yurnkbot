def format_resources_list_message(
    resources, header="Here are your team's shared resources:"
):
    blocks = [{"type": "section", "text": {"type": "plain_text", "text": f"{header}"}}]

    attachments = []
    for resource in resources:
        text = resource.display_name

        if resource.current_user:
            lock_info = f":lock: <@{resource.current_user}>"
            if resource.expires_in_human_readable:
                lock_info += f" expiring in {resource.expires_in_human_readable}"
            text += f" ({lock_info})"
            attachments.append(
                {
                    "mrkdwn_in": ["text"],
                    "color": "danger",
                    "text": text,
                    "fallback": text,
                }
            )
        else:
            attachments.append(
                {
                    "mrkdwn_in": ["text"],
                    "text": text,
                    "fallback": text,
                }
            )

    return blocks, attachments


def format_license_list_message(licenses):
    blocks = [
        {
            "type": "section",
            "text": {
                "type": "plain_text",
                "text": "Here are your team's shared licenses:",
            },
        }
    ]

    attachments = []
    for license in licenses:
        text = (
            f"`{license.name}` ({len(license.resources)}/{license.num_licenses} used)"
        )
        attachments.append({"mrkdwn_in": ["text"], "text": text, "fallback": text})

    return blocks, attachments
