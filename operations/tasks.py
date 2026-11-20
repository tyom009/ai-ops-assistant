import os

from celery import shared_task
from aiogram import Bot
from dotenv import load_dotenv

from operations.models import TeamMember, DailyReport
from django.utils import timezone


load_dotenv()

@shared_task
def send_daily_report_reminders():
    token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:
        return "Telegram bot token not found"

    today = timezone.localdate()

    members = list(
        TeamMember.objects.exclude(
            telegram_user_id__isnull=True
        ).exclude(
            daily_reports__report_date=today
        )
    )

    async def send_reminders():
        bot = Bot(token=token)   

        try:
            for member in members:
                await bot.send_message(
                    chat_id=member.telegram_user_id,
                    text="Reminder: Please submit your daily report using /myreport."
                )
        finally:
            await bot.session.close()

    import asyncio
    asyncio.run(send_reminders())

    return f"Reminders sent to {len(members)} team members."