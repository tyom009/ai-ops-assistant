import asyncio
import os
import django
import sys

from asgiref.sync import sync_to_async
from pathlib import Path
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv
from aiogram import F
from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
)


BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from ai.services import analyze_report, analyze_urgency
from ai.services import answer_manager_question
from ai.services import create_task_priority_approval
from operations.services import get_manager
from operations.services import get_pending_tasks
from operations.services import get_tasks_for_member
from operations.services import save_daily_report
from operations.services import get_high_priority_tasks
from operations.services import get_team_status 
from operations.services import approve_request
from operations.services import reject_request
from operations.services import create_approval_request
from operations.models import Task

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class ReportStates(StatesGroup):
    waiting_for_work_done = State()
    waiting_for_next_steps = State()
    waiting_for_blockers = State()
    waiting_for_correction = State()

def get_approval_keyboard(request_id):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Approve",
                    callback_data=f"approve_{request_id}",
                ),
                InlineKeyboardButton(
                    text="Reject",
                    callback_data=f"reject_{request_id}",
                ),
            ]
        ]
    )

@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer("Hello! I'm your AI Operations Assistant.")

@dp.message(Command("myreport"))
async def my_report_handler(message: Message, state: FSMContext):
    await state.set_state(ReportStates.waiting_for_work_done)
    await message.answer("What did you complete today?")

@dp.message(Command("my_tasks"))
async def my_tasks_handler(message: Message):
    telegram_user_id = message.from_user.id

    tasks = await sync_to_async(get_tasks_for_member)(
        telegram_user_id
    )

    if not tasks:
        await message.answer("You have no tasks assigned.")
        return

    response = "Your tasks:\n\n"

    for task in tasks:
        response += (
            f"• {task['title']}\n"
            f"Status: {task['status']}\n"
            f"Priority: {task['priority']}\n\n"
        )

    await message.answer(response)

@dp.message(Command("high_priority"))
async def high_priority_handler(message: Message):
    tasks = await sync_to_async(get_high_priority_tasks)()

    if not tasks:
        await message.answer("There are no high-priority tasks.")
        return

    response = "⚠️ High-priority tasks:\n\n"

    for task in tasks:
        response += (
            f"Task: {task['title']}\n"
            f"Assigned to: {task['assigned_to']}\n"
            f"Status: {task['status']}\n\n"
        )

    await message.answer(response)    

@dp.message(Command("team_status"))
async def team_status_handler(message: Message):
    stats = await sync_to_async(get_team_status)()

    response = (
        "📊 Team Status\n\n"
        f"Total members: {stats['total_members']}\n\n"
        f"Total tasks: {stats['total_tasks']}\n"
        f"Pending: {stats['pending']}\n"
        f"In progress: {stats['in_progress']}\n"
        f"Completed: {stats['completed']}\n\n"
        f"High priority: {stats['high_priority']}"
    )

    await message.answer(response)

@dp.message(F.text == "/test_approval")
async def test_approval_handler(message: Message, bot: Bot):
    task = await sync_to_async(Task.objects.first)()

    if task is None:
        await message.answer("No tasks found in the database.")
        return

    approval_request = await create_and_send_approval_request(
        bot=bot,
        task_id=task.id,
        proposed_priority="high",
        reason="Test approval request.",
    )

    if approval_request is None:
        await message.answer("Manager not found or Telegram ID is missing.")
        return

    await message.answer("Approval request sent to the manager!")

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
async def process_blockers(message: Message, state: FSMContext, bot: Bot):
    if not message.text:
        await message.answer("Please send a text message.")
        return

    await state.update_data(blockers=message.text)
    data = await state.get_data()

    try:
        analysis = await sync_to_async(analyze_report)(
            work_done=data["work_done"],
            next_steps=data["next_steps"],
            blockers=data["blockers"],
        )
    except ValueError:
        await message.answer(
            "Sorry, I couldn't analyze your report right now. Please try again."
        )
        return
    
    if not analysis["is_clear"]:
        await state.update_data(correction_field=analysis["field"])

        await message.answer(analysis["follow_up_question"])

        await state.set_state(ReportStates.waiting_for_correction)
        return

    is_urgent = analyze_urgency(data["blockers"])

    telegram_user_id = message.from_user.id

    status, report = await sync_to_async(save_daily_report)(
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
    
    if status == "created":
        if is_urgent:
            try:
                await notify_manager(
                    bot,
                    report.member.name,
                    data["work_done"],
                    data["next_steps"],
                    data["blockers"],
                )
            except Exception as error:
                print(f"Manager notification failed: {error}")

        await message.answer(
            "Your daily report has been saved successfully!\n\n"
            f"Work done: {data['work_done']}\n"
            f"Next steps: {data['next_steps']}\n"
            f"Blockers: {data['blockers']}"
        )

    await state.clear()

async def notify_manager(bot, member_name, work_done, next_steps, blockers):
    manager = await sync_to_async(get_manager)()

    if manager is None or not manager.telegram_user_id:
        return

    await bot.send_message(
        chat_id=manager.telegram_user_id,
        text=(
            "⚠️ URGENT PROBLEM REPORTED\n\n"
            f"Team member: {member_name}\n"
            f"Work done: {work_done}\n"
            f"Next steps: {next_steps}\n"
            f"Blockers: {blockers}"
        )
    )

async def send_approval_request(bot, manager_id, approval_request):
    task = approval_request.task

    await bot.send_message(
        chat_id=manager_id,
        text=(
            "🤖 AI SUGGESTION\n\n"
            f"Task: {task.title}\n"
            f"Current priority: {task.priority}\n"
            f"Suggested priority: {approval_request.proposed_priority}\n\n"
            f"Reason: {approval_request.reason}"
        ),
        reply_markup=get_approval_keyboard(approval_request.id),
    )

async def create_and_send_approval_request(
    bot,
    task_id,
    proposed_priority,
    reason,
):
    manager = await sync_to_async(get_manager)()

    if manager is None or not manager.telegram_user_id:
        return None

    approval_request = await sync_to_async(create_approval_request)(
        task_id=task_id,
        proposed_priority=proposed_priority,
        reason=reason,
    )

    await send_approval_request(
        bot,
        manager.telegram_user_id,
        approval_request,
    )

    return approval_request

@dp.message(F.text.startswith("/analyze_task"))
async def analyze_task_handler(message: Message, bot: Bot):
    parts = message.text.split()

    if len(parts) != 2:
        await message.answer(
            "Please use: /analyze_task TASK_ID"
        )
        return

    try:
        task_id = int(parts[1])
    except ValueError:
        await message.answer(
            "Task ID must be a number."
        )
        return

    task = await sync_to_async(
        Task.objects.filter(id=task_id).first
    )()

    if task is None:
        await message.answer("Task not found.")
        return

    approval_request = await sync_to_async(
        create_task_priority_approval
    )(task)

    if approval_request is None:
        await message.answer(
            "No priority change is needed for this task."
        )
        return

    manager = await sync_to_async(get_manager)()

    if manager is None or not manager.telegram_user_id:
        await message.answer("Manager not found.")
        return

    await send_approval_request(
        bot,
        manager.telegram_user_id,
        approval_request,
    )

    await message.answer("AI analysis completed. Approval request sent!")

@dp.callback_query(F.data.startswith("approve_"))
async def approve_callback(callback: CallbackQuery):
    manager = await sync_to_async(get_manager)()

    if not manager or manager.telegram_user_id != callback.from_user.id:
        await callback.answer("Only the manager can approve requests.", show_alert=True)
        return

    request_id = int(callback.data.split("_")[1])

    result = await sync_to_async(approve_request)(request_id)

    if result:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("Request approved!")
    else:
        await callback.answer("This request is no longer pending.", show_alert=True)

@dp.callback_query(F.data.startswith("reject_"))
async def reject_callback(callback: CallbackQuery):
    manager = await sync_to_async(get_manager)()

    if not manager or manager.telegram_user_id != callback.from_user.id:
        await callback.answer(
            "Only the manager can reject requests.",
            show_alert=True,
        )
        return

    request_id = int(callback.data.split("_")[1])

    result = await sync_to_async(reject_request)(request_id)

    if result:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("Request rejected!")
    else:
        await callback.answer(
            "This request is no longer pending.",
            show_alert=True,
        )

@dp.message(ReportStates.waiting_for_correction)
async def process_correction(message: Message, state: FSMContext, bot: Bot):
    if not message.text:
        await message.answer("Please send a text message.")
        return
    
    data = await state.get_data()

    field = data["correction_field"]

    await state.update_data(**{field: message.text})

    data = await state.get_data()

    try:
        analysis = await sync_to_async(analyze_report)(
            work_done=data["work_done"],
            next_steps=data["next_steps"],
            blockers=data["blockers"],
        )
    except ValueError:
        await message.answer(
            "Sorry, I couldn't analyze your report right now. Please try again."
        )
        return

    if not analysis["is_clear"]:
        await state.update_data(correction_field=analysis["field"])

        await message.answer(analysis["follow_up_question"])

        return

    is_urgent = analyze_urgency(data["blockers"])

    telegram_user_id = message.from_user.id

    status, report = await sync_to_async(save_daily_report)(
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

    if status == "created":
        if is_urgent:
            try:
                await notify_manager(
                    bot,
                    report.member.name,
                    data["work_done"],
                    data["next_steps"],
                    data["blockers"],
                )
            except Exception as error:
                print(f"Manager notification failed: {error}")

        await message.answer(
            "Your daily report has been saved successfully!\n\n"
            f"Work done: {data['work_done']}\n"
            f"Next steps: {data['next_steps']}\n"
            f"Blockers: {data['blockers']}"
        )

    await state.clear()

@dp.message(lambda message: not message.text.startswith("/"))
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
    
    elif text == "myreport":
        await state.set_state(ReportStates.waiting_for_work_done)
        await message.answer("What did you complete today?")
    else:
        manager = await sync_to_async(get_manager)()

        if not manager or manager.telegram_user_id != message.from_user.id:
            await message.answer("I don't understand that message yet.")
            return

        try:
            answer = await sync_to_async(answer_manager_question)(message.text.strip())
            await message.answer(answer)
        except ValueError:
            await message.answer(
                "Sorry, I couldn't process your question. Please try again."
            )

async def main():
    bot = Bot(token=TOKEN)

    try:
        print("Bot is running...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
