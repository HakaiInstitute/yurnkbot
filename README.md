# Yurnk

Yurnk keeps track of your team's shared resources so everyone knows which ones are available
and which ones are in use. Think of it as a hosted mutex on Slack.

When you need exclusive access to a shared resource, lock it with `/yoink $resource_name`.

When you're done, release it with `/release $resource_name`.

## About

Yurnkbot rips off of Yoinkbot, which until recently, was a free Slack bot that provided this
same functionality. Yoink moved to a subscription based model and charges $50/month for
useage now, which I thought was too expensive. This app provides nearly the same
functionality and user experience and only requires you self host the websocket listener app.

Because this app entirely copies Yoink bot's API, branding, and messaging, it should be kept
private to avoid potential legal issues. That being said, the implementation is my own and
all code contained in this repo (other than some of the bot's message content) is my own work.

## Configuration

To ready the app to run the first time, copy `stack.env.sample` to `stack.env` and update the
environment variables to match those given by Slack and based on desired configuration.
`stack.env` is loaded by Docker Compose (`compose.yml`) and is ignored by git.

## Deployment

The app is deployed on portal.hakai.org via Docker Compose, using the image published to
`ghcr.io/hakaiinstitute/yurnkbot`.

The first time you run, add `INIT=1` to `stack.env` so the app creates the required sqlite
database tables, then start the app with `docker compose up -d`. Tables are only created if
they don't already exist, so leaving `INIT=1` set afterwards is harmless.
