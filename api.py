# api.py - FastAPI backend для Mini App
import os
import json
import asyncio
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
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
    remove_from_cart,
    search_products,
)

# FastAPI app
app = FastAPI(title="Magnit Mini App API")

# CORS для Telegram
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# DeepSeek клиент
client = OpenAI(
    api_key="sk-96f17ba91eeb4455a452f89bcfc2e6f8",
    base_url="https://api.deepseek.com"
)

# === МОДЕЛИ ===

class StoreSelect(BaseModel):
    user_id: int
    store_code: str

class CartAdd(BaseModel):
    user_id: int
    product_id: str
    quantity: int = 1

class CartRemove(BaseModel):
    user_id: int
    product_id: str

class SearchRequest(BaseModel):
    user_id: int
    query: str

class AICartRequest(BaseModel):
    user_id: int
    request: str  # "студент, 3000₽ на неделю"


# === ХЕЛПЕРЫ ===

def format_address(address: str) -> str:
    """Форматирует адрес"""
    import re
    address = re.sub(r'^Белгородская обл,?\s*г?\s*Белгород,?\s*', '', address)
    return address.strip()


# === API ENDPOINTS ===

@app.get("/")
async def root():
    """Главная страница Mini App"""
    return FileResponse("webapp/index.html")


@app.get("/api/stores")
async def get_stores():
    """Получить список магазинов"""
    stores = get_all_stores()
    result = []
    for store in stores:
        result.append({
            "shop_code": store["shop_code"],
            "address": format_address(store["address"]),
            "name": store["name"],
            "product_count": get_product_count_by_store(store["shop_code"])
        })
    return {"stores": result}


@app.get("/api/user/{user_id}/store")
async def get_user_store_api(user_id: int):
    """Получить выбранный магазин пользователя"""
    store_code = get_user_store(user_id)
    if store_code:
        stores = get_all_stores()
        for store in stores:
            if store["shop_code"] == store_code:
                return {
                    "store_code": store_code,
                    "address": format_address(store["address"]),
                    "product_count": get_product_count_by_store(store_code)
                }
    return {"store_code": None}


@app.post("/api/user/store")
async def set_user_store_api(data: StoreSelect):
    """Установить магазин пользователя"""
    set_user_store(data.user_id, data.store_code)
    return {"success": True}


@app.get("/api/products/{store_code}")
async def get_products(
    store_code: str,
    category: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20
):
    """Получить товары магазина"""
    products = get_products_by_store(store_code)

    # Фильтр по категории
    if category:
        products = [p for p in products if p.get("category") == category]

    # Поиск
    if search:
        search_lower = search.lower()
        products = [p for p in products if search_lower in p["name"].lower()]

    # Пагинация
    total = len(products)
    start = (page - 1) * limit
    end = start + limit
    products = products[start:end]

    return {
        "products": products,
        "total": total,
        "page": page,
        "pages": (total + limit - 1) // limit
    }


@app.get("/api/products/{store_code}/categories")
async def get_categories(store_code: str):
    """Получить категории товаров магазина"""
    products = get_products_by_store(store_code)
    categories = list(set([p["category"] for p in products if p.get("category")]))
    categories.sort()
    return {"categories": categories}


@app.get("/api/product/{product_id}")
async def get_product(product_id: str):
    """Получить товар по ID"""
    product = get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


# === КОРЗИНА ===

@app.get("/api/cart/{user_id}")
async def get_cart_api(user_id: int):
    """Получить корзину"""
    cart = get_cart(user_id)
    total = sum(item["price"] * item["quantity"] for item in cart)
    return {
        "items": cart,
        "total": total,
        "count": len(cart)
    }


@app.post("/api/cart/add")
async def add_to_cart_api(data: CartAdd):
    """Добавить в корзину"""
    add_to_cart(data.user_id, data.product_id, data.quantity)
    return {"success": True}


@app.post("/api/cart/remove")
async def remove_from_cart_api(data: CartRemove):
    """Удалить из корзины"""
    remove_from_cart(data.user_id, data.product_id)
    return {"success": True}


@app.post("/api/cart/clear/{user_id}")
async def clear_cart_api(user_id: int):
    """Очистить корзину"""
    clear_cart(user_id)
    return {"success": True}


# === AI ПОИСК ===

@app.post("/api/search/ai")
async def ai_search(data: SearchRequest):
    """AI поиск товаров"""
    store_code = get_user_store(data.user_id)
    if not store_code:
        raise HTTPException(status_code=400, detail="Store not selected")

    products = get_products_by_store(store_code)
    products_text = "\n".join([f"[{p['id']}] {p['name']}" for p in products[:500]])

    prompt = f"""Пользователь ищет: "{data.query}"

Доступные товары:
{products_text}

Найди 5-10 НАИБОЛЕЕ подходящих товаров.
Учитывай синонимы (гандоны = презервативы, молочка = молочные продукты).

Верни ТОЛЬКО массив ID в JSON:
["123456", "789012"]"""

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )

        ai_response = response.choices[0].message.content
        start = ai_response.find('[')
        end = ai_response.rfind(']') + 1

        if start != -1 and end > start:
            product_ids = json.loads(ai_response[start:end])
            results = []
            for pid in product_ids[:10]:
                product = get_product_by_id(str(pid))
                if product:
                    results.append(product)
            return {"products": results}

        return {"products": []}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === AI КОРЗИНА ===

@app.post("/api/cart/ai")
async def ai_cart(data: AICartRequest):
    """AI составление корзины"""
    store_code = get_user_store(data.user_id)
    if not store_code:
        raise HTTPException(status_code=400, detail="Store not selected")

    products = get_products_by_store(store_code)

    # Получаем категории
    categories = list(set([p['category'] for p in products]))
    categories_text = ", ".join(categories[:30])

    # Шаг 1: AI выбирает категории
    prompt_categories = f"""Пользователь хочет: "{data.request}"

Доступные категории:
{categories_text}

Выбери 3-5 подходящих категорий.
Верни ТОЛЬКО JSON массив: ["Хлеб", "Молоко"]"""

    response1 = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": prompt_categories}],
        temperature=0.3,
        max_tokens=500
    )

    ai_categories = response1.choices[0].message.content
    start = ai_categories.find('[')
    end = ai_categories.rfind(']') + 1

    if start == -1 or end <= start:
        raise HTTPException(status_code=500, detail="AI error")

    selected_categories = json.loads(ai_categories[start:end])

    # Фильтруем товары
    filtered_products = [p for p in products if p['category'] in selected_categories][:200]

    products_text = "\n".join([
        f"[{p['id']}] {p['name'][:50]} - {p['price']}₽"
        for p in filtered_products
    ])

    # Шаг 2: AI составляет корзину
    prompt = f"""Запрос: "{data.request}"

Товары:
{products_text}

Составь корзину. Учитывай бюджет.

JSON формат:
{{
  "analysis": "Понял: студент, 3000₽",
  "cart": [{{"id": "123", "quantity": 1}}],
  "explanation": "Собрал базовую корзину",
  "total": 2950
}}

ТОЛЬКО JSON!"""

    response = client.chat.completions.create(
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

        # Очищаем корзину и добавляем новые товары
        clear_cart(data.user_id)

        cart_items = []
        for item in ai_response.get("cart", []):
            product = get_product_by_id(str(item['id']))
            if product:
                add_to_cart(data.user_id, str(item['id']), item['quantity'])
                cart_items.append({
                    **product,
                    "quantity": item['quantity']
                })

        return {
            "analysis": ai_response.get("analysis", ""),
            "explanation": ai_response.get("explanation", ""),
            "items": cart_items,
            "total": ai_response.get("total", 0)
        }

    raise HTTPException(status_code=500, detail="AI parse error")


# Статические файлы
app.mount("/static", StaticFiles(directory="webapp"), name="static")


# Инициализация
@app.on_event("startup")
async def startup():
    init_db()
    print("🚀 API started!")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
