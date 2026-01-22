# load_products.py
from parser_magnit import parse_store
from database import add_products
import sys

if len(sys.argv) < 2:
    print("❌ Укажи shop_code магазина!")
    print("\nИспользование: python load_products.py <shop_code>")
    print("Пример: python load_products.py 312327")
    sys.exit(1)

store_code = sys.argv[1]

print(f"🚀 Парсинг магазина {store_code}...\n")

# Парсим товары
products = parse_store(store_code)

print(f"\n📦 Загрузка {len(products)} товаров в БД...")

# Добавляем в БД
add_products(products)

print("✅ ГОТОВО!")