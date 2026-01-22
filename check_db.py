# check_db.py
import sqlite3

conn = sqlite3.connect('magnit.db')
c = conn.cursor()

# Магазины
c.execute('SELECT COUNT(*) FROM stores')
stores_count = c.fetchone()[0]

# Товары
c.execute('SELECT COUNT(*) FROM products')
products_count = c.fetchone()[0]

# Товары по магазинам
c.execute('SELECT store_code, COUNT(*) FROM products GROUP BY store_code')
by_store = c.fetchall()

conn.close()

print(f"📊 СТАТИСТИКА БД:\n")
print(f"🏪 Магазинов: {stores_count}")
print(f"📦 Товаров: {products_count}\n")
print(f"По магазинам:")
for store, count in by_store:
    print(f"  {store}: {count} товаров")