import asyncio
import logging
import os
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile
import yt_dlp

BOT_TOKEN = "9024533798:AAFxQtfGf0SgTU9DvxuosVHaYYyT25edXIU"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

def download_tiktok(url: str, output_path: str) -> str:
    ydl_opts = {
        'outtmpl': output_path,
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'noplaylist': True,
        'quiet': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer("Привет! Отправь мне ссылку на видео из TikTok, и я скачаю его без водяного знака.")

@dp.message(F.text.regexp(r'(https?://(?:www\.|vm\.|vt\.)?tiktok\.com/\S+)'))
async def handle_tiktok_link(message: types.Message):
    url = re.search(r'(https?://(?:www\.|vm\.|vt\.)?tiktok\.com/\S+)', message.text).group(0)
    status_msg = await message.answer("⏳ Скачиваю видео, подожди немного...")

    file_template = os.path.join(DOWNLOAD_DIR, f"{message.from_user.id}_{message.message_id}.%(ext)s")
    downloaded_file = None

    try:
        loop = asyncio.get_event_loop()
        downloaded_file = await loop.run_in_executor(None, download_tiktok, url, file_template)

        video_file = FSInputFile(downloaded_file)
        await message.answer_video(video=video_file, caption="Готово! ✅")
        await status_msg.delete()

    except Exception as e:
        logging.error(f"Ошибка при скачивании: {e}")
        await status_msg.edit_text("❌ Не удалось скачать видео. Проверь ссылку или попробуй позже.")

    finally:
        if downloaded_file and os.path.exists(downloaded_file):
            os.remove(downloaded_file)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
