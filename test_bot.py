# test_bot.py
try:
    import bot_v2
    print("✅ Импорт прошёл!")
except Exception as e:
    print(f"❌ ОШИБКА: {e}")
    import traceback
    traceback.print_exc()