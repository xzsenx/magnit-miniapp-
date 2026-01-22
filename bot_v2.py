# bot_v2.py
import logging
import json
import re
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
    ConversationHandler
)
from openai import OpenAI

from database import (
    init_db,
    get_user_store,
    set_user_store,
    get_all_stores,
    get_products_by_store,
    get_product_by_id,
    get_product_count_by_store,
    add_to_cart,
    get_cart,
    clear_cart,
)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# DeepSeek клиент
client = OpenAI(
    api_key="sk-96f17ba91eeb4455a452f89bcfc2e6f8",
    base_url="https://api.deepseek.com"
)

# Состояния ConversationHandler
BUDGET, QUALITY, ALLERGIES, FREE_REQUEST = range(4)


def clean_markdown(text):
    """Удаляет все markdown-символы"""
    text = re.sub(r'\*\*', '', text)
    text = re.sub(r'\*', '', text)
    text = re.sub(r'__', '', text)
    text = re.sub(r'_', '', text)
    text = re.sub(r'`', '', text)
    text = re.sub(r'~~', '', text)
    return text


def format_address(address):
    """Красиво форматирует адрес"""
    address = re.sub(r'^Белгородская обл,?\s*г?\s*Белгород,?\s*', '', address)
    return address.strip()


def get_store_address(shop_code):
    """Получить адрес магазина по коду"""
    stores = get_all_stores()
    for store in stores:
        if store['shop_code'] == shop_code:
            return format_address(store['address'])
    return shop_code


def format_cart_from_db(user_id):
    """Форматирование корзины"""
    cart_items = get_cart(user_id)

    if not cart_items:
        return "🛒 Корзина пуста"

    text = "🛒 ТВОЯ КОРЗИНА:\n\n"
    total = 0

    for item in cart_items:
        subtotal = item['price'] * item['quantity']
        text += f"• {item['name']}\n"
        text += f"  💰 {item['price']} ₽ × {item['quantity']} = {subtotal} ₽\n\n"
        total += subtotal

    text += f"━━━━━━━━━━━━━━━\n💳 ИТОГО: {total} ₽"
    return text


def get_products_for_ai(user_id):
    """Получаем товары магазина для AI"""
    store_code = get_user_store(user_id)

    if not store_code:
        return None

    products = get_products_by_store(store_code)

    products_text = "\n".join([
        f"[{p['id']}] {p['name']} - {p['price']} ₽ - ⭐{p['rating']}"
        for p in products
    ])

    return products_text


# === КЛАВИАТУРЫ ===

def product_keyboard(product_id):
    """Кнопки для товара"""
    keyboard = [
        [
            InlineKeyboardButton("🛒 В корзину", callback_data=f"addcart_{product_id}"),
            InlineKeyboardButton("⭐ В избранное", callback_data=f"addfav_{product_id}")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def cart_keyboard():
    keyboard = [
        [InlineKeyboardButton("📝 Редактировать", callback_data="edit_cart")],
        [
            InlineKeyboardButton("🗑 Очистить", callback_data="clear_cart"),
            InlineKeyboardButton("✅ Подтвердить", callback_data="confirm_cart")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def main_menu_keyboard():
    keyboard = [
        [InlineKeyboardButton("📋 По вопросам (бюджет, качество)", callback_data="create_structured")],
        [InlineKeyboardButton("✍️ Свободный запрос", callback_data="create_free")],
    ]
    return InlineKeyboardMarkup(keyboard)


def stores_keyboard(page=0, per_page=5):
    """Клавиатура выбора магазина с пагинацией"""
    stores = get_all_stores()

    start = page * per_page
    end = start + per_page
    page_stores = stores[start:end]

    keyboard = []

    for store in page_stores:
        formatted_address = format_address(store['address'])
        keyboard.append([
            InlineKeyboardButton(
                f"📍 {formatted_address}",
                callback_data=f"store_{store['shop_code']}"
            )
        ])

    # Навигация
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("◀️ Назад", callback_data=f"stores_page_{page - 1}"))
    if end < len(stores):
        nav_buttons.append(InlineKeyboardButton("Вперёд ▶️", callback_data=f"stores_page_{page + 1}"))

    if nav_buttons:
        keyboard.append(nav_buttons)

    return InlineKeyboardMarkup(keyboard)


# === КОМАНДЫ ===

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_store = get_user_store(user_id)

    if not user_store:
        await update.message.reply_text(
            "👋 Привет! Я умный ассистент для покупок в Магните.\n\n"
            "📍 Сначала выбери свой магазин:",
            reply_markup=stores_keyboard()
        )
    else:
        store_address = get_store_address(user_store)
        await update.message.reply_text(
            "👋 Привет! Я умный AI-ассистент для покупок в Магните.\n\n"
            f"📍 Твой магазин: {store_address}\n\n"

            "🎯 ЧТО Я УМЕЮ:\n\n"

            "🛒 СОЗДАНИЕ КОРЗИН:\n"
            "• По бюджету, качеству и аллергиям\n"
            "• Свободный запрос (\"студент, 3000₽ на неделю\")\n"
            "• Умный AI подбор товаров\n\n"

            "🔍 ПОИСК ТОВАРОВ:\n"
            "• AI понимает синонимы (гандоны → презервативы)\n"
            "• Поиск по смыслу, не только по словам\n"
            "• Товары отображаются кнопками\n\n"

            "⚡ БЫСТРЫЕ ДЕЙСТВИЯ:\n"
            "• Добавление в корзину одной кнопкой\n"
            "• Сохранение в избранное\n"
            "• Редактирование корзины голосом\n\n"

            "📦 АВТОПАРСИНГ:\n"
            "• Если товаров магазина нет — автоматически загружаю\n"
            "• Уведомление о завершении парсинга\n\n"

            "🎨 УДОБСТВО:\n"
            "• Красивые адреса магазинов\n"
            "• Пагинация при выборе магазина\n"
            "• Чистые названия без лишней инфы\n\n"

            "━━━━━━━━━━━━━━━━━━━━\n\n"

            "📋 КОМАНДЫ:\n"
            "/cart — создать корзину с AI помощью\n"
            "/mycart — показать текущую корзину\n"
            "/store — сменить магазин\n"
            "/search <товар> — умный поиск товара\n"
            "/clear — очистить корзину\n\n"

            "💡 ПРИМЕРЫ:\n"
            "• /search презервативы\n"
            "• /search молочка\n"
            "• /cart → \"студент, 3000₽, качество среднее\"\n\n"

            "Начни с /cart или /search! 🚀"
        )


async def choose_store_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /store"""
    await update.message.reply_text(
        "🏪 Выбери свой магазин:",
        reply_markup=stores_keyboard()
    )


async def parse_store_task(user_id, store_code, context):
    """Фоновый парсинг магазина"""
    try:
        from parser_magnit import parse_store
        from database import add_products

        # Парсим товары
        products = await asyncio.to_thread(parse_store, store_code)

        # Добавляем в БД
        add_products(products)

        store_address = get_store_address(store_code)

        # Уведомляем пользователя
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ ПАРСИНГ ЗАВЕРШЁН!\n\n"
                 f"📍 {store_address}\n"
                 f"📦 Загружено товаров: {len(products)}\n\n"
                 f"Теперь можешь создавать корзины! /cart"
        )

    except Exception as e:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"❌ Ошибка парсинга: {str(e)}\n\nПопробуй выбрать другой магазин."
        )


async def store_selection_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора магазина"""
    query = update.callback_query
    await query.answer()

    data = query.data

    # Пагинация
    if data.startswith("stores_page_"):
        page = int(data.split("_")[-1])
        await query.edit_message_text(
            "🏪 Выбери свой магазин:",
            reply_markup=stores_keyboard(page)
        )
        return

    # Выбор магазина
    if data.startswith("store_"):
        store_code = data.replace("store_", "")
        user_id = update.effective_user.id

        # Проверяем есть ли товары в БД
        product_count = get_product_count_by_store(store_code)

        set_user_store(user_id, store_code)
        store_address = get_store_address(store_code)

        if product_count == 0:
            # Товаров нет - запускаем парсинг
            await query.edit_message_text(
                f"✅ Магазин сохранён!\n\n"
                f"📍 {store_address}\n\n"
                f"⚠️ Товары ещё не загружены!\n"
                f"🚀 Начинаю парсинг... Это займёт 5-10 минут.\n\n"
                f"Я сообщу когда закончу! ⏳"
            )

            # Запускаем парсинг в фоне
            asyncio.create_task(parse_store_task(user_id, store_code, context))
        else:
            # Товары есть
            await query.edit_message_text(
                f"✅ Магазин сохранён!\n\n"
                f"📍 {store_address}\n"
                f"📦 Товаров в базе: {product_count}\n\n"
                f"Теперь можешь создавать корзины!\n\n"
                f"Используй /cart"
            )


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /search с AI"""
    user_id = update.effective_user.id

    if not context.args:
        await update.message.reply_text("❌ Укажи что искать!\n\nПример: /search молоко")
        return

    query_text = " ".join(context.args)
    store_code = get_user_store(user_id)

    if not store_code:
        await update.message.reply_text("❌ Сначала выбери магазин! /store")
        return

    status_msg = await update.message.reply_text("🔍 Ищу...")

    try:
        # Получаем товары
        products = get_products_by_store(store_code)
        products_text = "\n".join([f"[{p['id']}] {p['name']}" for p in products[:500]])

        # AI поиск
        prompt = f"""Пользователь ищет: "{query_text}"

Доступные товары:
{products_text}

Найди 5-10 НАИБОЛЕЕ подходящих товаров.

ВАЖНО:
- Учитывай синонимы (гандоны = презервативы, молочка = молочные продукты)
- Ищи по смыслу

Верни ТОЛЬКО массив ID в JSON:
["123456", "789012"]

ТОЛЬКО JSON массив!"""

        response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )

        ai_response = response.choices[0].message.content

        # Парсим JSON
        start = ai_response.find('[')
        end = ai_response.rfind(']') + 1

        if start != -1 and end > start:
            product_ids = json.loads(ai_response[start:end])

            if not product_ids:
                await status_msg.edit_text(f"😔 Ничего не найдено по запросу '{query_text}'")
                return

            await status_msg.edit_text(f"🔍 Найдено {len(product_ids)} товаров:")

            # Отправляем каждый товар с кнопками
            for pid in product_ids[:10]:
                product = get_product_by_id(pid)
                if product:
                    text = (
                        f"• {product['name']}\n"
                        f"💰 {product['price']} ₽ | ⭐ {product['rating']}"
                    )
                    await update.message.reply_text(
                        text,
                        reply_markup=product_keyboard(pid)
                    )
                    await asyncio.sleep(0.3)
        else:
            await status_msg.edit_text(f"❌ Ошибка поиска. Попробуй по-другому.")

    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка: {str(e)}")


async def cart_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not get_user_store(user_id):
        await update.message.reply_text(
            "❌ Сначала выбери магазин!\n\nИспользуй /store"
        )
        return

    await update.message.reply_text(
        "🛒 КАК СОЗДАТЬ КОРЗИНУ?\n\nВыбери способ:",
        reply_markup=main_menu_keyboard()
    )


async def my_cart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cart_display = format_cart_from_db(user_id)

    await update.message.reply_text(
        cart_display,
        reply_markup=cart_keyboard()
    )


# === AI ОБРАБОТЧИКИ ===

async def cart_type_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "create_structured":
        await query.edit_message_text("💰 Укажи свой бюджет в рублях:")
        return BUDGET

    elif query.data == "create_free":
        await query.edit_message_text(
            "✍️ СВОБОДНЫЙ ЗАПРОС\n\n"
            "Опиши свою ситуацию своими словами, например:\n\n"
            "• \"Я студент, у меня 3000 руб на неделю, собери полноценную корзину\"\n"
            "• \"Нужны продукты на 5000р для семьи из 3 человек, качество среднее\"\n\n"
            "Напиши свой запрос:"
        )
        return FREE_REQUEST


async def handle_free_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_request = update.message.text

    status_message = await update.message.reply_text("⏳ Думаю...")

    try:
        store_code = get_user_store(user_id)

        if not store_code:
            await status_message.edit_text("❌ Ошибка: магазин не выбран!")
            return ConversationHandler.END

        # ШАГ 1: AI определяет нужные категории
        products = get_products_by_store(store_code)

        # Получаем уникальные категории
        categories = list(set([p['category'] for p in products]))
        categories_text = ", ".join(categories[:30])  # Ограничиваем

        await status_message.edit_text("🤔 Выбираю категории...")

        prompt_categories = f"""Пользователь хочет: "{user_request}"

Доступные категории товаров:
{categories_text}

Выбери 3-5 НАИБОЛЕЕ подходящих категорий для этого запроса.

Верни ТОЛЬКО массив названий категорий в JSON:
["Хлеб и выпечка", "Молочные продукты", "Мясо и птица"]

ТОЛЬКО JSON массив!"""

        response1 = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt_categories}],
            temperature=0.3,
            max_tokens=500
        )

        ai_categories = response1.choices[0].message.content
        start = ai_categories.find('[')
        end = ai_categories.rfind(']') + 1

        if start == -1 or end <= start:
            await status_message.edit_text("❌ Ошибка определения категорий")
            return ConversationHandler.END

        selected_categories = json.loads(ai_categories[start:end])

        # ШАГ 2: Фильтруем товары только по выбранным категориям
        filtered_products = [
            p for p in products
            if p['category'] in selected_categories
        ]

        # Ограничиваем до 200 товаров
        filtered_products = filtered_products[:200]

        products_text = "\n".join([
            f"[{p['id']}] {p['name'][:50]} - {p['price']}₽"
            for p in filtered_products
        ])

        await status_message.edit_text("🛒 Собираю корзину...")

        # ШАГ 3: AI составляет корзину из отфильтрованных товаров
        prompt = f"""Ты — умный ассистент по составлению корзин продуктов.

ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
"{user_request}"

ДОСТУПНЫЕ ПРОДУКТЫ (только релевантные категории):
{products_text}

ЗАДАЧА:
1. Проанализируй запрос
2. Составь оптимальную корзину
3. Учитывай разнообразие и логику
4. Укладывайся в бюджет (допустимо +100₽)

ВАЖНО: НЕ используй Markdown!

ФОРМАТ ОТВЕТА (JSON):
{{
  "analysis": "Понял: студент, 3000₽ на неделю",
  "cart": [
    {{"id": "123456", "quantity": 1}},
    {{"id": "789012", "quantity": 2}}
  ],
  "explanation": "Собрал базовую корзину..."
}}

Верни ТОЛЬКО JSON!"""

        response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=2000
        )

        ai_text = response.choices[0].message.content

        start = ai_text.find('{')
        end = ai_text.rfind('}') + 1

        if start != -1 and end > start:
            ai_response = json.loads(ai_text[start:end])

            clear_cart(user_id)

            for item in ai_response.get("cart", []):
                add_to_cart(user_id, item['id'], item['quantity'])

            analysis = clean_markdown(ai_response.get("analysis", ""))
            explanation = clean_markdown(ai_response.get("explanation", ""))

            cart_display = format_cart_from_db(user_id)

            await status_message.edit_text(
                f"✅ {analysis}\n\n"
                f"{cart_display}\n\n"
                f"💡 {explanation}",
                reply_markup=cart_keyboard()
            )
        else:
            cleaned_text = clean_markdown(ai_text)
            await status_message.edit_text(f"Собрал корзину:\n\n{cleaned_text}")

    except Exception as e:
        try:
            await status_message.edit_text(f"❌ Ошибка: {str(e)}\n\nПопробуй ещё раз!")
        except:
            await update.message.reply_text(f"❌ Ошибка: {str(e)}")

    return ConversationHandler.END


async def get_budget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['budget'] = update.message.text
    await update.message.reply_text("⭐ Какое качество товаров?\n(эконом / среднее / премиум)")
    return QUALITY


async def get_quality(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['quality'] = update.message.text
    await update.message.reply_text("🚫 Есть ли аллергии?\n(молоко, глютен, орехи или 'нет')")
    return ALLERGIES


async def get_allergies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    context.user_data['allergies'] = update.message.text

    status_message = await update.message.reply_text("⏳ Думаю...")

    try:
        store_code = get_user_store(user_id)

        if not store_code:
            await status_message.edit_text("❌ Ошибка: магазин не выбран!")
            return ConversationHandler.END

        # Получаем товары с ОГРАНИЧЕНИЕМ
        products = get_products_by_store(store_code)[:200]  # Только 200 товаров

        products_text = "\n".join([
            f"[{p['id']}] {p['name'][:50]} - {p['price']}₽"
            for p in products
        ])

        prompt = f"""Составь корзину продуктов:
- Бюджет: {context.user_data['budget']} ₽
- Качество: {context.user_data['quality']}
- Аллергии: {context.user_data['allergies']}

ПРОДУКТЫ (первые 200):
{products_text}

ФОРМАТ (JSON):
{{
  "cart": [
    {{"id": "123456", "quantity": 1}},
    {{"id": "789012", "quantity": 2}}
  ],
  "total": 2950,
  "explanation": "Собрал корзину..."
}}

ТОЛЬКО JSON!"""

        response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=2000
        )

        cart_text = response.choices[0].message.content
        start = cart_text.find('{')
        end = cart_text.rfind('}') + 1

        if start != -1 and end > start:
            cart_data = json.loads(cart_text[start:end])

            clear_cart(user_id)
            for item in cart_data.get('cart', []):
                add_to_cart(user_id, item['id'], item['quantity'])

            cart_display = format_cart_from_db(user_id)
            explanation = clean_markdown(cart_data.get('explanation', ''))

            await status_message.edit_text(
                f"{cart_display}\n\n💡 {explanation}",
                reply_markup=cart_keyboard()
            )
        else:
            await status_message.edit_text(f"🛒 Корзина составлена:\n\n{cart_text}")

    except Exception as e:
        try:
            await status_message.edit_text(f"❌ Ошибка: {str(e)}")
        except:
            await update.message.reply_text(f"❌ Ошибка: {str(e)}")

    return ConversationHandler.END


# === ОБРАБОТЧИКИ КНОПОК ===

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопок товаров и корзины"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    data = query.data

    # Добавление в корзину
    if data.startswith("addcart_"):
        product_id = data.replace("addcart_", "")
        add_to_cart(user_id, product_id, 1)
        await query.answer("✅ Добавлено в корзину!", show_alert=True)

    # Добавление в избранное
    elif data.startswith("addfav_"):
        product_id = data.replace("addfav_", "")
        await query.answer("⭐ Добавлено в избранное!", show_alert=True)

    # Очистка корзины
    elif data == "clear_cart":
        clear_cart(user_id)
        await query.edit_message_text("🗑 Корзина очищена!")

    # Подтверждение заказа
    elif data == "confirm_cart":
        cart_display = format_cart_from_db(user_id)
        await query.edit_message_text(
            f"✅ ЗАКАЗ ПОДТВЕРЖДЁН!\n\n{cart_display}\n\nСпасибо! 🎉"
        )

    # Редактирование корзины
    elif data == "edit_cart":
        await query.edit_message_text(
            "💬 Напиши что изменить:\n• \"убери молоко\"\n• \"добавь 2 банана\"\n\n/mycart - назад"
        )


async def clear_cart_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /clear - очистить корзину"""
    user_id = update.effective_user.id
    clear_cart(user_id)
    await update.message.reply_text("🗑 Корзина очищена!")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена диалога"""
    await update.message.reply_text("❌ Отменено")
    return ConversationHandler.END


# === AI ОБРАБОТКА СВОБОДНОГО ТЕКСТА ===

async def free_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """AI обработка свободного текста - определяет намерение пользователя"""
    user_text = update.message.text
    user_id = update.effective_user.id

    # Игнорируем если слишком короткое
    if len(user_text) < 5:
        return

    try:
        # AI определяет намерение
        intent_prompt = f"""Пользователь написал: "{user_text}"

Определи ЧТО он хочет:
1. "search_all" - ищет товар по ВСЕМ магазинам (найди презервативы, где есть молоко, гандоны есть?)
2. "search_my" - ищет товар в СВОЁМ магазине (покажи молоко, что есть из чипсов)
3. "cart_modify" - хочет изменить корзину (убери бананы, добавь 2 молока)
4. "cart_show" - спрашивает про корзину (что в корзине, сколько итого, покажи список)
5. "question" - общий вопрос (что приготовить, хватит ли денег)
6. "other" - другое (привет, спасибо, и тд)

Верни ТОЛЬКО одно слово: search_all, search_my, cart_modify, cart_show, question, или other

ОТВЕТ:"""

        intent_response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": intent_prompt}],
            temperature=0.1,
            max_tokens=10
        )

        intent = intent_response.choices[0].message.content.strip().lower()

        # === ПОИСК ПО ВСЕМ МАГАЗИНАМ ===
        if intent == "search_all":
            await handle_search_all_stores(update, user_text)

        # === ПОИСК В СВОЁМ МАГАЗИНЕ ===
        elif intent == "search_my":
            store_code = get_user_store(user_id)
            if not store_code:
                await update.message.reply_text("❌ Сначала выбери магазин! /store")
                return
            await handle_search_my_store(update, user_text, store_code)

        # === ИЗМЕНЕНИЕ КОРЗИНЫ ===
        elif intent == "cart_modify":
            await handle_cart_modify(update, user_text, user_id)

        # === ПОКАЗАТЬ КОРЗИНУ ===
        elif intent == "cart_show":
            cart_display = format_cart_from_db(user_id)
            await update.message.reply_text(cart_display, reply_markup=cart_keyboard())

        # === ВОПРОС (рецепты, советы) ===
        elif intent == "question":
            await handle_question(update, user_text, user_id)

        # === ДРУГОЕ (игнорируем) ===
        else:
            return

    except Exception as e:
        # Молча игнорируем ошибки AI
        print(f"AI intent error: {e}")
        return


async def handle_search_all_stores(update: Update, query_text: str):
    """Поиск товара по всем магазинам с AI"""
    status_msg = await update.message.reply_text("🔍 Ищу по всем магазинам...")

    try:
        # AI извлекает ЧТО искать
        extract_prompt = f"""Пользователь написал: "{query_text}"

Извлеки ЧТО он ищет (название товара/категория).

Примеры:
"найди презервативы" → презервативы
"где есть молоко?" → молоко
"гандоны есть в магазине?" → презервативы
"нужны чипсы лейс" → чипсы лейс

Верни ТОЛЬКО название товара, без лишних слов!

ОТВЕТ:"""

        extract_response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": extract_prompt}],
            temperature=0.1,
            max_tokens=20
        )

        search_query = extract_response.choices[0].message.content.strip().lower()

        # Ищем в магазинах
        stores = get_all_stores()
        results = {}

        for store in stores:
            products = get_products_by_store(store['shop_code'])

            # Фильтруем товары
            matching = [p for p in products if search_query in p['name'].lower()]

            if matching:
                results[store['shop_code']] = {
                    'address': format_address(store['address']),
                    'products': matching[:5]
                }

        if not results:
            await status_msg.edit_text(f"😔 '{search_query}' не найдено ни в одном магазине")
            return

        # Формируем ответ
        response = f"🔍 НАЙДЕНО '{search_query.upper()}' В {len(results)} МАГАЗИНАХ:\n\n"

        for shop_code, data in list(results.items())[:5]:
            response += f"📍 {data['address']}\n"

            for p in data['products'][:3]:
                response += f"• {p['name']}\n  💰 {p['price']} ₽\n"

            response += "\n"

        await status_msg.edit_text(response[:4000])

    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка: {str(e)}")


async def handle_search_my_store(update: Update, query_text: str, store_code: str):
    """Поиск в магазине пользователя"""
    status_msg = await update.message.reply_text("🔍 Ищу в твоём магазине...")

    try:
        # AI извлекает что искать
        extract_prompt = f"""Из фразы "{query_text}" извлеки название товара.
Верни ТОЛЬКО название, без лишнего!"""

        extract_response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": extract_prompt}],
            temperature=0.1,
            max_tokens=20
        )

        search_query = extract_response.choices[0].message.content.strip()

        # Поиск товаров
        products = get_products_by_store(store_code)
        products_text = "\n".join([f"[{p['id']}] {p['name']}" for p in products[:300]])

        # AI ищет подходящие
        search_prompt = f"""Пользователь ищет: "{search_query}"

Доступные товары:
{products_text}

Найди 5-10 подходящих товаров.

Верни ТОЛЬКО массив ID в JSON:
["123456", "789012"]"""

        search_response = await asyncio.to_thread(
            client.chat.completions.create,
            model="deepseek-chat",
            messages=[{"role": "user", "content": search_prompt}],
            temperature=0.3,
            max_tokens=500
        )

        ai_result = search_response.choices[0].message.content

        start = ai_result.find('[')
        end = ai_result.rfind(']') + 1

        if start != -1 and end > start:
            product_ids = json.loads(ai_result[start:end])

            if not product_ids:
                await status_msg.edit_text(f"😔 '{search_query}' не найдено")
                return

            await status_msg.edit_text(f"🔍 Найдено {len(product_ids)} товаров:")

            for pid in product_ids[:10]:
                product = get_product_by_id(pid)
                if product:
                    text = f"• {product['name']}\n💰 {product['price']} ₽ | ⭐ {product['rating']}"
                    await update.message.reply_text(text, reply_markup=product_keyboard(pid))
                    await asyncio.sleep(0.3)
        else:
            await status_msg.edit_text("❌ Ошибка поиска")

    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка: {str(e)}")


async def handle_cart_modify(update: Update, request: str, user_id: int):
    """AI изменяет корзину"""
    await update.message.reply_text("🛒 Изменяю корзину...")

    cart_display = format_cart_from_db(user_id)

    # TODO: AI парсит "убери молоко" и удаляет из корзины
    await update.message.reply_text(f"(В разработке)\n\n{cart_display}")


async def handle_question(update: Update, question: str, user_id: int):
    """AI отвечает на вопросы"""
    status_msg = await update.message.reply_text("🤔 Думаю...")

    cart_items = get_cart(user_id)
    cart_text = "\n".join([f"{i['name']} ({i['quantity']} шт)" for i in cart_items])

    prompt = f"""Пользователь спрашивает: "{question}"

Его корзина:
{cart_text if cart_text else "Пусто"}

Дай короткий полезный ответ (2-3 предложения).
БЕЗ markdown!"""

    response = await asyncio.to_thread(
        client.chat.completions.create,
        model="deepseek-chat",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=200
    )

    answer = clean_markdown(response.choices[0].message.content)
    await status_msg.edit_text(f"💡 {answer}")

# === MAIN ===

def main():
    # Инициализируем БД
    init_db()

    BOT_TOKEN = "8017319741:AAEoDuAAKFGOodxpbBzsRUB9921bQyQ907I"

    application = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('cart', cart_menu),
            CallbackQueryHandler(cart_type_handler, pattern="^create_")
        ],
        states={
            BUDGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_budget)],
            QUALITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_quality)],
            ALLERGIES: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_allergies)],
            FREE_REQUEST: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_free_request)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("store", choose_store_command))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("mycart", my_cart))
    application.add_handler(CommandHandler("clear", clear_cart_command))
    application.add_handler(CallbackQueryHandler(store_selection_handler, pattern="^store"))
    application.add_handler(CallbackQueryHandler(button_handler, pattern="^(addcart_|addfav_|clear_cart|confirm_cart|edit_cart)"))
    # Обработчик свободного текста (ВАЖНО: добавить ДО conv_handler!)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, free_text_handler))
    application.add_handler(conv_handler)

    # ПРОВЕРКА БД
    all_stores = get_all_stores()
    total_products = 0

    for store in all_stores:
        count = get_product_count_by_store(store['shop_code'])
        total_products += count

    print(f"🤖 Бот запущен!")
    print(f"📊 Магазинов в БД: {len(all_stores)}")
    print(f"📦 Всего товаров: {total_products}")

    if total_products < 1000:
        print("⚠️ ВНИМАНИЕ: Мало товаров в БД! Возможно нужен парсинг.")


    application.run_polling()


if __name__ == '__main__':
    main()