import asyncio
import csv
import io
import os
import requests
import xml.etree.ElementTree as ET
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

TOKEN = "8469115186:AAHwZZnZpxHPdmC_81f9SQlOcfX4r8jsqhY"
SHEET_URL = "https://docs." + "google.com" + "/spreadsheets/d/" + "1BzUdQ7Z_mNxWvLB_zmA57XqgrcfxLbYxpiAQSDmfJ1s" + "/export?format=csv"

bot = Bot(token=TOKEN)
dp = Dispatcher()

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🔍 Проверить новинки")],
        [KeyboardButton(text="📋 Мои группы")]
    ],
    resize_keyboard=True
)

def get_groups_from_sheet():
    response = requests.get(SHEET_URL)
    response.encoding = 'utf-8'
    file_data = io.StringIO(response.text)
    reader = csv.reader(file_data)
    next(reader)
    
    groups = []
    for row in reader:
        if len(row) >= 2:
            group_name, channel_id = row[:2]
            group_name = group_name.strip()
            channel_id = channel_id.strip()
            if group_name and channel_id:
                groups.append((group_name, channel_id))
    return groups

def load_history(user_id):
    filename = f"history_{user_id}.txt"
    if not os.path.exists(filename):
        return set()
    with open(filename, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)

def save_to_history(user_id, video_url):
    filename = f"history_{user_id}.txt"
    with open(filename, "a", encoding="utf-8") as f:
        f.write(video_url + "\n")

def find_dance_practices(user_id):
    groups = get_groups_from_sheet()
    sent_videos = load_history(user_id)
    new_found = []
    keywords = [
        "dance practice", "choreography", "안무영상", 
        "performance", "studio choom", "unfiltered cam", "mix & max"
    ]

    for group_name, channel_id in groups:
        rss_url = "https://youtube.com" + "/feeds/videos.xml?channel_id=" + channel_id
        try:
            response = requests.get(rss_url, timeout=3)
            if response.status_code != 200:
                continue
                
            root = ET.fromstring(response.content)
            entries = root.findall('{*}entry')
            
            for entry in entries:
                title = entry.find('{*}title').text
                link = entry.find('{*}link').attrib['href']
                
                if "/shorts/" in link.lower() or "#shorts" in title.lower():
                    continue
                
                title_lower = title.lower()
                if any(word in title_lower for word in keywords):
                    if link not in sent_videos:
                        new_found.append((group_name, title, link))
                        save_to_history(user_id, link)
                        sent_videos.add(link)
        except Exception as e:
            print(f"Ошибка при проверке {group_name}: {e}")
            
    return new_found

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}! 💃\n\n"
        "Я работаю на сервере Render и готов искать дэнс-практики!",
        reply_markup=main_keyboard
    )

@dp.message(F.text == "📋 Мои группы")
async def show_groups(message: types.Message):
    groups = get_groups_from_sheet()
    if not groups:
        await message.answer("Таблица пуста или заполнена неверно.")
        return
    
    text = "\n".join(f"• {name}" for name, _ in groups)
    await message.answer(f"<b>Отслеживаемые группы:</b>\n\n{text}", parse_mode="HTML")

@dp.message(F.text == "🔍 Проверить новинки")
async def check_videos(message: types.Message):
    await message.answer("Заглядываю в таблицу и сканирую YouTube-каналы... 🔍⏳")
    
    try:
        results = await asyncio.to_thread(find_dance_practices, message.from_user.id)
        
        if not results:
            await message.answer("Новых дэнс-практик пока не найдено! 🤷‍♀️")
        else:
            for group_name, title, link in results:
                await message.answer(
                    f"🔥 <b>Новая дэнс-практика!</b>\n"
                    f"Группа: <b>{group_name}</b>\n"
                    f"Видео: {title}\n\n"
                    f"Смотреть: {link}",
                    parse_mode="HTML"
                )
                await asyncio.sleep(0.5)
    except Exception as e:
        await message.answer(f"Произошла ошибка при проверке: {e}")

async def handle_ping(request):
    return web.Response(text="Bot is alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    await start_web_server()
    print("Бот и веб-сервер успешно запущены!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
