
# AI Operations Assistant

An AI-powered Telegram assistant that helps small teams manage tasks, submit daily reports, and monitor team activity.

## Features

- **Task Management:** Team members can view their assigned tasks, including status and priority.
- **Daily Reports:** Team members submit daily reports through Telegram.
- **AI Report Validation:** Gemini checks reports for missing or unclear information and asks follow-up questions.
- **Urgent Issue Detection:** Detects urgent problems and notifies the manager.
- **Manager Q&A:** Managers can ask questions about team tasks and daily reports.
- **AI Task Analysis:** AI can suggest task priority changes.
- **Approval Workflow:** Managers approve or reject suggested priority changes.
- **Daily Reminders:** Celery sends reminders to team members who have not submitted their daily reports.

## Tech Stack

- Python
- Django
- PostgreSQL
- Aiogram
- Google Gemini API
- Celery
- Redis
- Docker and Docker Compose

## Project Structure

```text
ai-ops-assistant/
├── ai/
│   ├── services.py
│   └── tests.py
├── config/
│   ├── celery.py
│   ├── settings.py
│   └── urls.py
├── operations/
│   ├── migrations/
│   ├── models.py
│   ├── services.py
│   ├── tasks.py
│   └── tests.py
├── telegram_bot/
│   └── bot.py
├── docker-compose.yml
├── manage.py
└── requirements.txt
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/tyom009/ai-ops-assistant.git
cd ai-ops-assistant
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
POSTGRES_DB=your_database_name
POSTGRES_USER=your_database_user
POSTGRES_PASSWORD=your_database_password

TELEGRAM_BOT_TOKEN=your_telegram_bot_token
DJANGO_SECRET_KEY=your_django_secret_key
GEMINI_API_KEY=your_gemini_api_key
```

Replace the example values with your own credentials.

Never commit your `.env` file or share your API keys.

### 5. Start PostgreSQL and Redis

Create the PostgreSQL Docker volume:

```bash
docker volume create ai_ops_postgres_data
```

Start the services:

```bash
docker compose up -d
```

Check their status:

```bash
docker compose ps
```

### 6. Apply database migrations

```bash
python manage.py migrate
```

### 7. Create a Django admin account

```bash
python manage.py createsuperuser
```

You can use Django Admin to manage team members, tasks, daily reports, and approval requests.

## Running the Application

Run each service in a separate terminal.

### Telegram Bot

```bash
python -m telegram_bot.bot
```

### Celery Worker

```bash
celery -A config worker --loglevel=info --pool=solo
```

### Celery Beat

```bash
celery -A config beat --loglevel=info
```

Celery Beat schedules daily report reminders for 18:00 Yerevan time.

## Telegram Commands

| Command | Description |
|---|---|
| `/start` | Start interacting with the bot |
| `/my_tasks` | View your assigned tasks |
| `/myreport` | Submit your daily report |
| `/analyze_task TASK_ID` | Request AI task priority analysis |

## Daily Report Workflow

1. A team member starts a report using `/myreport`.
2. The bot asks about completed work, next steps, and blockers.
3. Gemini checks the report for clarity.
4. If information is unclear, the bot asks follow-up questions.
5. Once the report is clear, it is saved in PostgreSQL.
6. If an urgent problem is detected, the manager receives a notification.

## AI Approval Workflow

1. A manager requests AI analysis of a task.
2. AI suggests a priority change and explains the reason.
3. The manager receives Approve and Reject buttons.
4. The task is updated only after manager approval.

**Important principle:** AI suggests changes, but the manager makes the final decision.

## License

This project was developed as a learning and demonstration project.

