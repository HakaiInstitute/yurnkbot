# Yurnkbot

Yurnkbot is a self-hosted Slack bot that tracks your team's shared resources, so
everyone can see which ones are available and which are in use. Think of it as a mutex
for Slack.

It is an independent, open-source alternative to the Yoink Slack app and supports a
similar set of commands. It connects to Slack over
[Socket Mode](https://api.slack.com/apis/socket-mode), so it needs no public HTTP
endpoint.

## Usage

### Slash commands

| Command | Description |
| --- | --- |
| `/yoink <resource> [duration] [message]` | Lock a resource. `/yurnk` and `/lock` are aliases. |
| `/release <resource>` | Release a resource you hold. |
| `/resources` | List shared resources and their status. |

The lock duration is a number followed by a unit: `m` (minutes), `h` (hours),
`d` (days), `M` (months) or `Y` (years). If you omit it, the lock lasts 12 hours.
Locks are released automatically when they expire.

```text
/yoink staging-db 2h Testing the migration
/release staging-db
```

If a resource is already locked, Yurnkbot offers a **Notify me when available** button.
Clicking it messages you when the resource is released and lets the current holder know
someone is waiting.

### Channel notifications

Invite the bot to a channel (`/invite @yurnkbot`) to have lock and release events posted
there. The bot posts to every channel it is a member of.

### Direct messages

Manage resources by sending the bot a direct message:

| Message | Description |
| --- | --- |
| `resources list` | List shared resources. |
| `resources add <name> [ip]` | Add a shared resource, optionally with an IPv4 address. |
| `update resource <name> ip to <ip>` | Change a resource's IP address. |
| `resources delete <name>` | Delete a resource. |
| `help` | Show the help message. |

Resource names may contain letters, numbers, underscores and hyphens, and are stored in
lowercase. Most messages also accept alternate phrasings, such as `add resource <name>`.

## Setup

### 1. Create the Slack app

Create a new Slack app [from a manifest](https://api.slack.com/reference/manifests)
using [`bot_manifest.yml`](bot_manifest.yml). This configures the slash commands, bot
scopes, event subscriptions and Socket Mode. Then:

1. Install the app to your workspace and copy the **Bot User OAuth Token** (`xoxb-...`).
2. Under **Basic Information → App-Level Tokens**, create a token with the
   `connections:write` scope and copy it (`xapp-...`).

#### Required scopes

The manifest requests these bot token scopes. If you configure the app by hand, add
them under **OAuth & Permissions → Bot Token Scopes**:

| Scope | Used for |
| --- | --- |
| `commands` | The `/yoink`, `/yurnk`, `/lock`, `/release` and `/resources` slash commands. |
| `chat:write` | Posting lock and release notices to channels, and sending direct messages to users. |
| `channels:read` | Finding the public channels the bot belongs to, so it can post notifications there. |
| `groups:read` | Finding the private channels the bot belongs to, so it can post notifications there. |
| `im:history` | Receiving the direct messages users send the bot (the `message.im` event). |
| `im:read` | Reading basic information about the bot's direct message conversations. |

The app-level token needs a single scope:

| Scope | Used for |
| --- | --- |
| `connections:write` | Opening the Socket Mode connection to Slack. |

The manifest also turns on Socket Mode and interactivity (for the **Notify me when
available** button) and subscribes to the `message.im` bot event. If you change scopes
later, reinstall the app to your workspace so the new scopes take effect.

### 2. Configure

Copy `stack.env.sample` to `stack.env` and fill in the values. `stack.env` is loaded by
Docker Compose and is ignored by git.

| Variable | Default | Description |
| --- | --- | --- |
| `SLACK_BOT_TOKEN` | — | Bot User OAuth Token (`xoxb-...`). Required. |
| `SLACK_APP_TOKEN` | — | App-level token for Socket Mode (`xapp-...`). Required. |
| `DB_URI` | `/app/data/resources.db` | Path to the SQLite database file. |
| `INIT` | `false` | Create the database tables on startup. Set on first run. |
| `EXPIRY_POLL_INTERVAL` | `10` | Seconds between checks for expired locks. |
| `WATCHDOG_TIMEOUT` | `120` | Exit if the Socket Mode connection stays down this many seconds, so the container restarts. |
| `WATCHDOG_INTERVAL` | `5` | Seconds between connection health checks. |

### 3. Run

```sh
docker compose up -d
```

This uses the image published to `ghcr.io/hakaiinstitute/yurnkbot` and stores the
database in the `yurnkbot_data` volume. Add `--build` to build the image from source
instead.

On first run, set `INIT=1` so the bot creates its database tables. Tables are only
created if they don't already exist, so leaving `INIT=1` set afterwards is harmless.

## Development

Yurnkbot requires Python 3.15 and uses [uv](https://docs.astral.sh/uv/).

```sh
uv sync
SLACK_BOT_TOKEN=xoxb-... SLACK_APP_TOKEN=xapp-... DB_URI=./resources.db INIT=1 \
  uv run python -m yurnkbot
```

Settings can also be read from a `.env` file in the working directory. Linting and
formatting run through [pre-commit](https://pre-commit.com/) hooks (ruff and standard
checks).

## License

[MIT](LICENSE)
