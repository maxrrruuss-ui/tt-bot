import asyncio
import aiohttp
from aiohttp import web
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

def parse_entries(entries: list, source_tag: str, limit: int = 5) -> list[dict]:
    parsed = []
    for entry in entries:
        if not entry:
            continue
        url = entry.get('url') or entry.get('webpage_url')
        duration = int(entry.get('duration') or 0)

        if not url or duration < 15 or duration > 900:
            continue

        if source_tag == "YT" and not url.startswith("http"):
            url = f"https://youtube.com{url}"

        mins, secs = divmod(duration, 60)
        parsed.append({
            'source': source_tag,
            'url': url,
            'title': entry.get('title', 'Без названия'),
            'uploader': entry.get('uploader') or entry.get('channel') or 'Неизвестен',
            'duration': f"{mins:02d}:{secs:02d}"
        })
        if len(parsed) == limit:
            break
    return parsed

def search_tracks(query: str) -> list[dict]:
    ydl_opts = {
        'extract_flat': True,
        'quiet': True,
        'no_warnings': True,
    }
    results = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            sc_info = ydl.extract_info(f"scsearch8:{query}", download=False)
            results.extend(parse_entries(sc_info.get('entries', []), "SC", limit=5))
        except Exception:
            pass

        try:
            yt_info = ydl.extract_info(f"ytsearch8:{query}", download=False)
            results.extend(parse_entries(yt_info.get('entries', []), "YT", limit=5))
        except Exception:
            pass

    return results

def download_by_url(url: str, output_template: str) -> tuple[str, str, str]:
    ydl_opts = {
        'outtmpl': output_template,
        'format': 'bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio/best',
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        title = info.get('title', 'Track')
        performer = info.get('uploader') or info.get('channel') or 'Artist'
        return filename, title, performer

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! 👋 Выбирай действие на клавиатуре ниже или сразу отправляй запрос:\n\n"
        "• Ссылка на TikTok — скачаю видео без водянки или альбом фоток.\n"
        "• Название трека — найду 10 вариантов сразу из SoundCloud [SC] и YouTube [YT].",
        reply_markup=main_menu
    )

@dp.message(F.text == "🎬 Скачать TikTok")
async def btn_tiktok(message: types.Message):
    await message.answer("Просто отправь мне ссылку на видео или фото-карусель из TikTok!")

@dp.message(F.text == "🎵 Найти музыку")
async def btn_music(message: types.Message):
    await message.answer("Напиши название песни или исполнителя (например: Oxxxymiron — Порох), и я выдам 10 вариантов из SoundCloud и YouTube.")

@dp.message(F.text.regexp(r'https?://\S*tiktok\.com/\S+'))
async def handle_tiktok(message: types.Message):
    url = re.search(r'https?://\S*tiktok\.com/\S+', message.text).group(0)
    status_msg = await message.answer("⏳ Загружаю из TikTok...")

    try:
        api_url = "https://tikwm.com"
        async with aiohttp.ClientSession() as session:
            async with session.post(api_url, data={"url": url}) as resp:
                res = await resp.json()
                data = res.get("data", {})

        images = data.get("images")
        if images:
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
    status_msg = await message.answer(f"🔎 Ищу в SoundCloud и YouTube: {query}...")

    try:
        loop = asyncio.get_event_loop()
        tracks = await loop.run_in_executor(None, search_tracks, query)

        if not tracks:
            await status_msg.edit_text("❌ Ничего не нашлось. Попробуй написать по-другому.")
            return

        SEARCH_CACHE[message.from_user.id] = tracks
        buttons = []
        for idx, t in enumerate(tracks):
            btn_text = f"[{t['source']}] [{t['duration']}] {t['uploader']} — {t['title']}"[:60]
            buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"dl_{idx}")])

        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await status_msg.edit_text("🎵 Выбери нужный трек (SC — SoundCloud, YT — YouTube):", reply_markup=keyboard)

    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка при поиске: {e}")

@dp.callback_query(F.data.startswith("dl_"))
async def handle_track_choice(callback: types.CallbackQuery):
    idx = int(callback.data.split("_")[1])
    tracks = SEARCH_CACHE.get(callback.from_user.id)

    if not tracks or idx >= len(tracks):
        await callback.answer("Поиск устарел, напиши название трека заново.", show_alert=True)
        return

    track = tracks[idx]
    await callback.answer("⏳ Скачиваю...")
    status_msg = await callback.message.answer(f"⏳ Качаю [{track['source']}]: {track['title']}...")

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

    except Exception as e:
        err_text = str(e)
        if "DRM" in err_text or "Go+" in err_text or "403" in err_text:
            await status_msg.edit_text("❌ Этот трек закрыт подпиской или защищён. Попробуй вариант с [YT] или другой из списка.")
        else:
            await status_msg.edit_text("❌ Не удалось скачать этот вариант. Попробуй другой из списка.")
    finally:
        if downloaded_file and os.path.exists(downloaded_file):
            os.remove(downloaded_file)

async def health_check(request):
    return web.Response(text="Bot is alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

