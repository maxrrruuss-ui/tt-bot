import asyncio
import aiohttp
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart

BOT_TOKEN = "9024533798:AAFxQtfGf0SgTU9DvxuosVHaYYyT25edXIU"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer("Привет! Отправь мне ссылку на видео из TikTok, и я скачаю его без водяного знака.")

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

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
