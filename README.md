# Kindle

Backend for **Kindle**, a dating app. This repository holds the user registration and login service, built with **Django** and **PostgreSQL**.

> **Status:** early setup. The custom `User` model and the admin panel are in place. The login APIs (phone OTP, email + password, Google / Apple) are planned. See the [Roadmap](#roadmap).

---

## Tech stack

| Part | Tool |
|---|---|
| Language | Python 3.12+ |
| Framework | Django 5 |
| Database | PostgreSQL 16 (runs in Docker) |
| Cache / rate limits | Redis 7 (runs in Docker) |
| Config | `.env` file read with `python-dotenv` and `dj-database-url` |

---

## Project structure

```
kindle/
├── manage.py            # Django's command tool (runserver, migrate, ...)
├── requirements.txt     # Python packages
├── .env.example         # template for your local .env (no real secrets)
├── config/              # project settings
│   ├── settings.py      # database, installed apps, AUTH_USER_MODEL
│   ├── urls.py          # main URL map (/admin/)
│   ├── wsgi.py
│   └── asgi.py
└── accounts/            # users and authentication
    ├── models.py        # custom User model + UserManager
    ├── admin.py         # shows users in /admin
    └── migrations/
```

---

## Getting started

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/kindle.git
cd kindle

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start PostgreSQL and Redis with Docker

```bash
docker run -d --name kindle-db -p 5433:5432 -e POSTGRES_USER=kindle -e POSTGRES_PASSWORD=kindle -e POSTGRES_DB=kindle postgres:16
docker run -d --name kindle-redis -p 6379:6379 redis:7
```

The database uses host port **5433** so it doesn't clash with a PostgreSQL already installed on your machine, which usually takes 5432.

Check that both are running:

```bash
docker ps
```

### 3. Create your `.env` file

```bash
cp .env.example .env
```

Then fill in the values. `.env` is listed in `.gitignore`, so it is never committed.

```env
DJANGO_DEBUG=1
DJANGO_SECRET_KEY=change-me
DATABASE_URL=postgres://kindle:kindle@localhost:5433/kindle
REDIS_URL=redis://localhost:6379/0

# Optional: lets you create the admin account without prompts
DJANGO_SUPERUSER_EMAIL=
DJANGO_SUPERUSER_PASSWORD=
```

### 4. Create the database tables

```bash
python manage.py makemigrations accounts
python manage.py migrate
```

### 5. Create an admin account

Each developer creates their own admin account locally. **Never commit admin credentials to this repo.**

```bash
python manage.py createsuperuser
```

Or, if you filled in `DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD` in `.env`:

```bash
python manage.py createsuperuser --noinput
```

To change an admin password later:

```bash
python manage.py changepassword <email>
```

### 6. Run the server

```bash
python manage.py runserver 8001
```

Open **http://localhost:8001/admin/** and sign in with your admin email and password.

We use port 8001 because 8000 is often taken by other local projects. Any free port works.

---


## Security notes

- Never commit `.env`, passwords, API keys or admin credentials.
- Before pushing, run `git status` and check that `.env` is **not** listed.
- If a secret is ever committed, change it immediately. Deleting the file afterwards does not remove it from git history.
