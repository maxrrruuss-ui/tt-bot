import asyncio
import aiohttp
import os
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile
import yt_dlp

BOT_TOKEN = "9024533798:AAFxQtfGf0SgTU9DvxuosVHaYYyT25edXIU"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

def download_music(query: str, output_template: str) -> tuple[str, str, str]:
    ydl_opts = {
        'outtmpl': output_template,
        'format': 'bestaudio[ext=mp3]/bestaudio/best',
        'noplaylist': True,
        'quiet': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"scsearch1:{query}", download=True)
        entry = info['entries'][0]
        filename = ydl.prepare_filename(entry)
        title = entry.get('title', query)
        performer = entry.get('uploader', 'Music Bot')
        return filename, title, performer

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! 👋\n"
        "• Кинь **ссылку на TikTok** — скачаю видео без водянки.\n"
        "• Напиши **название трека** — найду и скину музыку.",
        parse_mode="Markdown"
    )

@dp.message(F.text.regexp(r'https?://\S*tiktok\.com/\S+'))
async def handle_tiktok(message: types.Message):
    url = re.search(r'https?://\S*tiktok\.com/\S+', message.text).group(0)
    status_msg = await message.answer("⏳ Скачиваю видео...")

    try:
        api_url = "https:" + chr(47)*2 + "www.tik" + "wm.com" + chr(47) + "api" + chr(47)
        async with aiohttp.ClientSession() as session:
            async with session.post(api_url, data={"url": url}) as resp:
                data = await resp.json()
                video_url = data["data"]["play"]

        await message.answer_video(video=video_url, caption="оксимирон лучший")
        await status_msg.delete()
    except Exception as e:
        await status_msg.edit_text(f"❌ Не удалось скачать видео: {e}")

@dp.message(F.text & ~F.text.startswith('/'))
async def handle_music_search(message: types.Message):
    query = message.text.strip()
    status_msg = await message.answer(f"🔎 Ищу трек: *{query}*...", parse_mode="Markdown")

    file_template = os.path.join(DOWNLOAD_DIR, f"{message.from_user.id}_{message.message_id}.%(ext)s")
    downloaded_file = None

    try:
        loop = asyncio.get_event_loop()
        downloaded_file, title, performer = await loop.run_in_executor(
            None, download_music, query, file_template
        )

        audio_file = FSInputFile(downloaded_file)
        await message.answer_audio(
            audio=audio_file,
            title=title,
            performer=performer,
            caption="оксимирон лучший"
        )
        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text("❌ Трек не найден или не удалось его скачать. Попробуй уточнить запрос.")
    finally:
        if downloaded_file and os.path.exists(downloaded_file):
            os.remove(downloaded_file)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
