# Office Register Bot

Telegram office-register bot with a Flask admin inbox. People send a request from Telegram, and staff reply from a category-scoped web inbox. A super-admin panel manages departments and operator accounts.

This repository is a cleaned, public-ready version of the project. Runtime secrets live in environment variables, and local setup uses fictional demo data only.

## Features

- Telegram bot commands: `/start`, `/help`, and `/menu`
- Telegram Web App form for submitting a message to a department
- Flask admin inbox with answered / unanswered filters, search, and live polling
- Replies stored in the database and delivered back to the Telegram user
- Super-admin dashboard for categories, admins, and basic statistics
- Session login, password hashing, CSRF protection, and login rate limiting
- REST API for categories, messages, users, and admins

## Architecture

```
Telegram user
    │  /start, Web App form
    ▼
Telegram Bot API  ──polling or webhook──►  bot_handler.py
                                              │
                                              ▼
                                     Flask app (app/)
                                      │           │
                                      │           ├── SQLAlchemy models
                                      │           └── SQLite (instance/)
                                      ▼
                               Admin inbox + super-admin UI
```

- `bot_handler.py` registers Telegram users and opens the message Web App.
- `app/` is a Flask application factory with SQLAlchemy models, session auth, and the admin inbox.
- `run.py` starts Flask and, when a real bot token is configured, either polling or a webhook.
- `seed_demo.py` creates tables and loads fictional demo records.

## Local setup

1. Create a virtual environment and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Copy the example environment file and edit the placeholders:

```bash
cp .env.example .env
```

Set at least `SECRET_KEY`. Add `TELEGRAM_BOT_TOKEN` from [@BotFather](https://t.me/BotFather) if you want the bot to talk to Telegram. The Flask inbox can run without a live bot token.

3. Create the database and load fictional demo data:

```bash
python seed_demo.py
```

Demo accounts (change these in `.env` before any shared deployment):

| Role | Username | Password |
| --- | --- | --- |
| Super admin | `superadmin` | `change-me-superadmin` |
| Office admin | `officeadmin` | `change-me-admin` |

4. Start the app:

```bash
python run.py
```

Open [http://localhost:5000/login](http://localhost:5000/login). The public Web App form is at [http://localhost:5000/send_message](http://localhost:5000/send_message).

`BOT_MODE=polling` is the default for local development. For production, set `BOT_MODE=webhook` and `WEBHOOK_URL` to your public HTTPS endpoint plus `TELEGRAM_WEBHOOK_PATH` (default `/telegram/webhook`).

To recreate empty tables without demo rows:

```bash
python reset_db.py
```

## Testing

```bash
pytest
```

The suite covers Flask routes, login and inbox authorization, SQLAlchemy models, the public message form API, super-admin access, webhook handling, and mocked Telegram bot handlers.

## Configuration

All secrets and runtime settings are read from the environment. See [`.env.example`](.env.example) for the full list:

- `SECRET_KEY` — Flask session signing key
- `DATABASE_URL` — SQLAlchemy database URL
- `TELEGRAM_BOT_TOKEN` — BotFather token
- `DEMO_*` — credentials used only by the demo seed script

Never commit `.env`, SQLite files, or real user exports.

## License

MIT © 2026 Azizbek Fayzullayev. See [LICENSE](LICENSE).
