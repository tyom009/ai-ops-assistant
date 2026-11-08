import asyncio
import os
import django
import sys

from asgiref.sync import sync_to_async
from pathlib import Path
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from ai.services import analyze_report, analyze_urgency
from operations.services import get_pending_tasks
from operations.services import get_tasks_for_member
from operations.services import save_daily_report


load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class ReportStates(StatesGroup):
    waiting_for_work_done = State()
    waiting_for_next_steps = State()
    waiting_for_blockers = State()
    waiting_for_correction = State()

@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer("Hello! I'm your AI Operations Assistant.")

@dp.message(ReportStates.waiting_for_work_done)
async def process_work_done(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Please send a text message.")
        return

    await state.update_data(work_done=message.text)
    await state.set_state(ReportStates.waiting_for_next_steps)
    await message.answer("What are your next steps?")

@dp.message(ReportStates.waiting_for_next_steps)
async def process_next_steps(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Please send a text message.")
        return

    await state.update_data(next_steps=message.text)
    await state.set_state(ReportStates.waiting_for_blockers)
    await message.answer("Did you have any blockers or problems?")

@dp.message(ReportStates.waiting_for_blockers)
async def process_blockers(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Please send a text message.")
        return

    await state.update_data(blockers=message.text)
    data = await state.get_data()

    analysis = analyze_report(
    work_done=data["work_done"],
    next_steps=data["next_steps"],
    blockers=data["blockers"],
    )
    
    if not analysis["is_clear"]:
        await state.update_data(correction_field=analysis["field"])

        if analysis["field"] == "work_done":
            await message.answer("Please describe what work you completed.")

        elif analysis["field"] == "next_steps":
            await message.answer("Please describe your next steps.")

        elif analysis["field"] == "blockers":
            await message.answer("Please describe your blockers.")

        await state.set_state(ReportStates.waiting_for_correction)
        
        return

    is_urgent = analyze_urgency(data["blockers"])
    
    if is_urgent:
        await message.answer(
            "⚠️ Your report contains a potentially urgent problem. "
            "The manager will be notified."
        )

    telegram_user_id = message.from_user.id

    status = await sync_to_async(save_daily_report)(
        telegram_user_id=telegram_user_id,
        work_done=data["work_done"],
        next_steps=data["next_steps"],
        blockers=data["blockers"],
    )

    if status == "member_not_found":
        await message.answer(
            "You are not registered as a team member."
        )
        await state.clear()
        return

    if status == "already_exists":
        await message.answer(
            "You have already submitted your daily report today."
        )
        await state.clear()
        return

    await message.answer(
        "Your daily report has been saved successfully!\n\n"
        f"Work done: {data['work_done']}\n"
        f"Next steps: {data['next_steps']}\n"
        f"Blockers: {data['blockers']}"
    )

    await state.clear()

@dp.message(ReportStates.waiting_for_correction)
async def process_correction(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Please send a text message.")
        return
    
    data = await state.get_data()

    field = data["correction_field"]

    await state.update_data(**{field: message.text})

    data = await state.get_data()

    analysis = analyze_report(
        work_done=data["work_done"],
        next_steps=data["next_steps"],
        blockers=data["blockers"],
    )

    if not analysis["is_clear"]:
        await state.update_data(correction_field=analysis["field"])

        if analysis["field"] == "work_done":
            await message.answer("Please describe what work you completed.")

        elif analysis["field"] == "next_steps":
            await message.answer("Please describe your next steps.")

        elif analysis["field"] == "blockers":
            await message.answer("Please describe your blockers.")

        return

    telegram_user_id = message.from_user.id

    status = await sync_to_async(save_daily_report)(
        telegram_user_id=telegram_user_id,
        work_done=data["work_done"],
        next_steps=data["next_steps"],
        blockers=data["blockers"],
    )

    if status == "member_not_found":
        await message.answer("You are not registered as a team member.")
        await state.clear()
        return

    elif status == "already_exists":
        await message.answer(
            "You have already submitted your daily report today."
        )
        await state.clear()
        return

    elif status == "created":
        await message.answer(
            "Your daily report has been saved successfully!\n\n"
            f"Work done: {data['work_done']}\n"
            f"Next steps: {data['next_steps']}\n"
            f"Blockers: {data['blockers']}"
        )

    await state.clear()

@dp.message()
async def message_handler(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Please send a text message.")
        return

    text = message.text.strip().lower()

    if text == "hello" or text == "hi":
        await message.answer("Hello! How can I help you?")

    elif text == "help":
        await message.answer("Available commands: hello, help, tasks")

    elif text == "tasks":
        tasks = await sync_to_async(get_pending_tasks)()

        if not tasks:
            await message.answer("You have no pending tasks.")
        else:
            response = "📋 Pending tasks:\n\n"

            for task in tasks:
                response += (
                    f"Task: {task['title']}\n"
                    f"Assigned to: {task['assigned_to']}\n"
                    f"Priority: {task['priority']}\n\n"
                )

            await message.answer(response)
    elif text == "mytasks":
        telegram_user_id = message.from_user.id

        tasks = await sync_to_async(get_tasks_for_member)(
            telegram_user_id
        )

        if not tasks:
            await message.answer("You have no assigned tasks.")
        else:
            response = "📋 Your tasks:\n\n"

            for task in tasks:
                response += (
                    f"Task: {task['title']}\n"
                    f"Status: {task['status']}\n"
                    f"Priority: {task['priority']}\n\n"
                )

            await message.answer(response)
    elif text == "myreport":
        await state.set_state(ReportStates.waiting_for_work_done)
        await message.answer("What did you complete today?")
    else:
        await message.answer("I don't understand that message yet.")


async def main():
    bot = Bot(token=TOKEN)

    try:
        print("Bot is running...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
