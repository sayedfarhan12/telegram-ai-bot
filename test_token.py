import asyncio
import telegram
import os

async def test_token():
    TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8740289322:AAHzO4Qar0l4wcKKv30iNECBfkTZS2ckPOc")
    bot = telegram.Bot(TOKEN)
    try:
        me = await bot.get_me()
        print(f"Bot is valid: @{me.username}")
    except telegram.error.InvalidToken:
        print("Invalid token")
    except telegram.error.TimedOut:
        print("Timed out - check network or token")
    except Exception as e:
        print(f"Other error: {e}")

asyncio.run(test_token())