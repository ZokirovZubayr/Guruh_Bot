import logging
import re
import os
import time
from collections import defaultdict
from aiogram import Bot, Dispatcher, executor, types

API_TOKEN = "8349902553:AAH4WMsogjZSclvuBcbUlW_xKITtspLfm6k"
ADMIN_ID = 6076073414  # sizning Telegram ID

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

# Fayldan so‘zlarni o‘qish
with open("badwords.txt", "r", encoding="utf-8") as f:
    BAD_WORDS = [line.strip().lower() for line in f.readlines()]

USERS_FILE = "users.txt"
GROUPS_FILE = "groups.txt"
for file in [USERS_FILE, GROUPS_FILE]:
    if not os.path.exists(file):
        open(file, "w").close()

def add_user(user_id):
    with open(USERS_FILE, "r") as f:
        users = [line.strip() for line in f.readlines()]
    if str(user_id) not in users:
        with open(USERS_FILE, "a") as f:
            f.write(f"{user_id}\n")

def add_group(chat_id):
    with open(GROUPS_FILE, "r") as f:
        groups = [line.strip() for line in f.readlines()]
    if str(chat_id) not in groups:
        with open(GROUPS_FILE, "a") as f:
            f.write(f"{chat_id}\n")

def get_all_users():
    with open(USERS_FILE, "r") as f:
        return [line.strip() for line in f.readlines() if line.strip()]

def get_all_groups():
    with open(GROUPS_FILE, "r") as f:
        return [line.strip() for line in f.readlines() if line.strip()]

LINK_PATTERN = r"(https?://\S+|t\.me/\S+|www\.\S+)"
user_activity = defaultdict(list)
media_activity = defaultdict(list)
mute_time = 5 * 60
text_limit = 5
media_limit = 3

# ✅ reklama yuborish holati (faqat admin uchun)
reklama_holati = False


@dp.message_handler(commands="start")
async def start_polling(message: types.Message):
    if message.chat.type == "private":
        add_user(message.from_user.id)
    elif message.chat.type in ["group", "supergroup"]:
        add_group(message.chat.id)

    if message.chat.type == "private":
        me = await bot.get_me()
        bot_username = me.username
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton(
            text="➕ Guruhga qo‘shish",
            url=f"https://t.me/{bot_username}?startgroup=true"
        ))
        text = (
            "✨ <b>Guruh Botga xush kelibsiz!</b> ✨\n\n"
            "🚫 So‘kinishlarni o‘chiradi\n"
            "🚫 Reklama va linklarni bloklaydi\n"
            "🚫 Rasm, video, gif, ovoz, stiker — barchasini o‘chiradi\n"
            "🤖 Reklama yuborgan foydalanuvchi 5 daqiqa mute bo‘ladi\n\n"
            "📢 Admin reklama yuborishi mumkin\n\n"
            "👇 Guruhga qo‘shish uchun tugmani bosing:"
        )
        await message.answer(text, reply_markup=kb, parse_mode="HTML")


# 🧑‍💼 Admin panel
@dp.message_handler(commands=["admin"])
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ Siz admin emassiz!")
        return
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("📊 Statistika", "📢 Reklama yuborish")
    await message.answer("👑 Admin panelga xush kelibsiz!", reply_markup=kb)


@dp.message_handler(lambda msg: msg.text == "📊 Statistika")
async def show_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    users = get_all_users()
    groups = get_all_groups()
    text = (
        f"📊 <b>Statistika</b>\n\n"
        f"👤 Foydalanuvchilar: <b>{len(users)}</b>\n"
        f"👥 Guruhlar: <b>{len(groups)}</b>"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message_handler(lambda msg: msg.text == "📢 Reklama yuborish")
async def ask_ad_message(message: types.Message):
    global reklama_holati
    if message.from_user.id != ADMIN_ID:
        return
    reklama_holati = True
    await message.answer("📩 Endi reklama yuboring (keyingi xabaringiz reklama sifatida jo‘natiladi).")


@dp.message_handler(content_types=types.ContentTypes.ANY)
async def handle_messages(message: types.Message):
    global reklama_holati

    # --- ADMIN reklama ---
    if message.from_user.id == ADMIN_ID and reklama_holati:
        reklama_holati = False  # faqat bitta reklama yuboriladi
        users = get_all_users()
        groups = get_all_groups()
        sent, failed = 0, 0
        all_chats = users + groups
        for chat_id in all_chats:
            try:
                if message.text:
                    await bot.send_message(chat_id, message.text)
                elif message.photo:
                    await bot.send_photo(chat_id, message.photo[-1].file_id, caption=message.caption or "")
                elif message.video:
                    await bot.send_video(chat_id, message.video.file_id, caption=message.caption or "")
                elif message.voice:
                    await bot.send_voice(chat_id, message.voice.file_id, caption=message.caption or "")
                elif message.sticker:
                    await bot.send_sticker(chat_id, message.sticker.file_id)
                sent += 1
            except Exception:
                failed += 1
        await message.reply(f"✅ Reklama yuborildi.\n📤 Yuborilgan: {sent}\n🚫 Yetmagan: {failed}")
        return

    # --- Guruhda filtrlar ---
    if message.chat.type in ["group", "supergroup"]:
        user_id = message.from_user.id
        text = message.text.lower() if message.text else ""

        # 1️⃣ So‘kinish
        if any(bad in text for bad in BAD_WORDS):
            await message.delete()
            return

        # 2️⃣ Reklama link
        match = re.search(LINK_PATTERN, text)
        if match:
            link = match.group(0)
            if any(bad in link for bad in ["youtube", "youtu.be", "instagram", "tiktok", "capcut"]):
                await message.delete()
                return

        # 3️⃣ Media turlarni o‘chirish va media spam
        if message.content_type in [
            types.ContentType.PHOTO,
            types.ContentType.VIDEO,
            types.ContentType.VOICE,
            types.ContentType.ANIMATION,
            types.ContentType.STICKER,
        ]:
            await message.delete()
            current_time = time.time()
            media_activity[user_id] = [t for t in media_activity[user_id] if current_time - t < 60]
            media_activity[user_id].append(current_time)
            if len(media_activity[user_id]) > media_limit:
                try:
                    await bot.restrict_chat_member(
                        chat_id=message.chat.id,
                        user_id=user_id,
                        permissions=types.ChatPermissions(can_send_messages=False),
                        until_date=int(time.time()) + mute_time
                    )
                    await message.reply(
                        f"🤐 @{message.from_user.username or message.from_user.first_name} 5 daqiqa yozolmaydi (ko‘p media reklama uchun)."
                    )
                except Exception as e:
                    print("Mute error:", e)
            return

        # 4️⃣ Matn spam
        current_time = time.time()
        user_activity[user_id] = [t for t in user_activity[user_id] if current_time - t < 60]
        user_activity[user_id].append(current_time)

        if len(user_activity[user_id]) > text_limit:
            try:
                await bot.restrict_chat_member(
                    chat_id=message.chat.id,
                    user_id=user_id,
                    permissions=types.ChatPermissions(can_send_messages=False),
                    until_date=int(time.time()) + mute_time
                )
                await message.reply(
                    f"🤐 @{message.from_user.username or message.from_user.first_name} 5 daqiqa yozolmaydi (matn spam uchun)."
                )
            except Exception as e:
                print("Mute error:", e)
            return


if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
