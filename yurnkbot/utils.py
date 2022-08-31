def format_resources_list_message(
    resources, header="Here are your team's shared resources:"
):
    blocks = [{"type": "section", "text": {"type": "plain_text", "text": f"{header}"}}]

    attachments = []
    for resource in resources:
        if resource.current_user:
            attachments.append(
                {
                    "mrkdwn_in": ["text"],
                    "color": "danger",
                    "text": f"`{resource.name}` (locked by: <@{resource.current_user}>)",
                    "fallback": f"`{resource.name}` (locked by: <@{resource.current_user}>)",
                }
            )
        else:
            attachments.append(
                {
                    "mrkdwn_in": ["text"],
                    "text": f"`{resource.name}`",
                    "fallback": f"`{resource.name}`",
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
