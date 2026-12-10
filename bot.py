import asyncio
import aiohttp
import os
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, InputMediaPhoto
import yt_dlp

BOT_TOKEN = "9024533798:AAFxQtfGf0SgTU9DvxuosVHaYYyT25edXIU"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
SEARCH_CACHE = {}

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎬 Скачать TikTok"), KeyboardButton(text="🎵 Найти музыку")]
    ],
    resize_keyboard=True,
    input_field_placeholder="Кинь ссылку на TikTok или название трека..."
)

def search_tracks(query: str) -> list[dict]:
    ydl_opts = {
        'extract_flat': True,
        'quiet': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"scsearch10:{query}", download=False)
        results = []
        for entry in info.get('entries', []):
            duration = int(entry.get('duration') or 0)
            mins, secs = divmod(duration, 60)
            results.append({
                'url': entry.get('url') or entry.get('webpage_url'),
                'title': entry.get('title', 'Без названия'),
                'uploader': entry.get('uploader', 'Неизвестен'),
                'duration': f"{mins:02d}:{secs:02d}"
            })
        return results

def download_by_url(url: str, output_template: str) -> tuple[str, str, str]:
    ydl_opts = {
        'outtmpl': output_template,
        'format': 'bestaudio[ext=mp3]/bestaudio/best',
        'noplaylist': True,
        'quiet': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename, info.get('title', 'Track'), info.get('uploader', 'Artist')

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! 👋 Выбирай действие на клавиатуре ниже или сразу отправляй запрос:\n\n"
        "• **Ссылка на TikTok** — скачаю видео без водянки или альбом фоток.\n"
        "• **Название трека** — покажу 10 вариантов на выбор.",
        reply_markup=main_menu,
        parse_mode="Markdown"
    )

@dp.message(F.text == "🎬 Скачать TikTok")
async def btn_tiktok(message: types.Message):
    await message.answer("Просто отправь мне ссылку на видео или фото-карусель из TikTok!")

@dp.message(F.text == "🎵 Найти музыку")
async def btn_music(message: types.Message):
    await message.answer("Напиши название песни или исполнителя (например: *Oxxxymiron — Порох*), и я выдам 10 вариантов.", parse_mode="Markdown")

@dp.message(F.text.regexp(r'https?://\S*tiktok\.com/\S+'))
async def handle_tiktok(message: types.Message):
    url = re.search(r'https?://\S*tiktok\.com/\S+', message.text).group(0)
    status_msg = await message.answer("⏳ Загружаю из TikTok...")

    try:
        api_url = "https:" + chr(47)*2 + "www.tik" + "wm.com" + chr(47) + "api" + chr(47)
        async with aiohttp.ClientSession() as session:
            async with session.post(api_url, data={"url": url}) as resp:
                res = await resp.json()
                data = res.get("data", {})

        images = data.get("images")
        if images:
            # Telegram разрешает максимум 10 фото в одном альбоме (MediaGroup), поэтому бьем пачками по 10
            for i in range(0, len(images), 10):
                chunk = images[i:i+10]
                media = [
                    InputMediaPhoto(media=img_url, caption="оксимирон лучший" if (i == 0 and idx == 0) else None)
                    for idx, img_url in enumerate(chunk)
                ]
                await message.answer_media_group(media=media)
        else:
            video_url = data["play"]
            await message.answer_video(video=video_url, caption="оксимирон лучший")

        await status_msg.delete()
    except Exception as e:
        await status_msg.edit_text(f"❌ Не удалось скачать: {e}")

@dp.message(F.text & ~F.text.startswith('/'))
async def handle_music_search(message: types.Message):
    query = message.text.strip()
    status_msg = await message.answer(f"🔎 Ищу варианты для: *{query}*...", parse_mode="Markdown")

    try:
        loop = asyncio.get_event_loop()
        tracks = await loop.run_in_executor(None, search_tracks, query)

        if not tracks:
            await status_msg.edit_text("❌ Ничего не нашлось. Попробуй написать по-другому.")
            return

        SEARCH_CACHE[message.from_user.id] = tracks
        buttons = []
        for idx, t in enumerate(tracks):
            btn_text = f"[{t['duration']}] {t['uploader']} — {t['title']}"[:60]
            buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"dl_{idx}")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await status_msg.edit_text("🎵 Выбери нужный трек:", reply_markup=keyboard)

    except Exception:
        await status_msg.edit_text("❌ Ошибка при поиске. Попробуй еще раз.")

@dp.callback_query(F.data.startswith("dl_"))
async def handle_track_choice(callback: types.CallbackQuery):
    idx = int(callback.data.split("_")[1])
    tracks = SEARCH_CACHE.get(callback.from_user.id)

    if not tracks or idx >= len(tracks):
        await callback.answer("Поиск устарел, напиши название трека заново.", show_alert=True)
        return

    track = tracks[idx]
    await callback.answer("⏳ Скачиваю...")
    status_msg = await callback.message.answer(f"⏳ Качаю: *{track['title']}*...", parse_mode="Markdown")

    file_template = os.path.join(DOWNLOAD_DIR, f"{callback.from_user.id}_{callback.id}.%(ext)s")
    downloaded_file = None

    try:
        loop = asyncio.get_event_loop()
        downloaded_file, title, performer = await loop.run_in_executor(
            None, download_by_url, track['url'], file_template
        )

        await callback.message.answer_audio(
            audio=FSInputFile(downloaded_file),
            title=title,
            performer=performer,
            caption="оксимирон лучший"
        )
        await status_msg.delete()

    except Exception:
        await status_msg.edit_text("❌ Не удалось скачать этот вариант. Попробуй другой из списка.")
    finally:
        if downloaded_file and os.path.exists(downloaded_file):
            os.remove(downloaded_file)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
