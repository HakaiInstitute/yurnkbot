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

To ready the app to run the first time, create a file called `.env` and one called
`.env.production` that contain the same content as the `.env.sample` file in this repo.
Update these environment variables to match those given by Slack and based on desired
configuration. `.env.prod` is loaded when the app is run using docker-compose, while
`.env` is used for local development i.e when running with `python run main.py`

## Deployment

To deploy the app, run `docker-compose up -d --build` in the project directory.

The first time you run, you may have to pass the environment variable `INIT=1` so the app
knows to produce the required sqlite database tables,
e.g `docker-compose up -d --build -e INIT=1`.
