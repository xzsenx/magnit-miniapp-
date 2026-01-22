# database.py
import sqlite3
from datetime import datetime


def init_db():
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()

    # Магазины
    c.execute('''CREATE TABLE IF NOT EXISTS stores (
        id INTEGER PRIMARY KEY,
        shop_code TEXT UNIQUE,
        address TEXT,
        name TEXT
    )''')

    # Товары
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id TEXT PRIMARY KEY,
        name TEXT,
        price REAL,
        category TEXT,
        category_id TEXT,
        store_code TEXT,
        rating REAL,
        reviews_count INTEGER,
        url TEXT,
        updated_at TIMESTAMP,
        FOREIGN KEY (store_code) REFERENCES stores(shop_code)
    )''')

    # Пользователи
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        telegram_id INTEGER PRIMARY KEY,
        selected_store TEXT,
        allergies TEXT,
        created_at TIMESTAMP,
        FOREIGN KEY (selected_store) REFERENCES stores(shop_code)
    )''')

    # Корзина
    c.execute('''CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id TEXT,
        quantity INTEGER,
        FOREIGN KEY (user_id) REFERENCES users(telegram_id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )''')

    # Избранное
    c.execute('''CREATE TABLE IF NOT EXISTS favorites (
        user_id INTEGER,
        product_id TEXT,
        added_at TIMESTAMP,
        PRIMARY KEY (user_id, product_id),
        FOREIGN KEY (user_id) REFERENCES users(telegram_id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )''')

    conn.commit()
    conn.close()


def add_store(shop_code, address, name):
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO stores VALUES (NULL, ?, ?, ?)',
              (shop_code, address, name))
    conn.commit()
    conn.close()


def get_all_stores():
    """Получить все магазины"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('SELECT shop_code, address, name FROM stores')
    stores = c.fetchall()
    conn.close()
    return [{'shop_code': s[0], 'address': s[1], 'name': s[2]} for s in stores]


def get_product_count_by_store(store_code):
    """Получить количество товаров магазина"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM products WHERE store_code = ?', (store_code,))
    count = c.fetchone()[0]
    conn.close()
    return count


def add_products(products):
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()

    for p in products:
        c.execute('''INSERT OR REPLACE INTO products VALUES 
                     (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (p['id'], p['name'], p['price'], p['category'],
                   p['category_id'], p.get('store_code', '312327'),
                   p.get('rating', 0), p.get('reviews_count', 0),
                   p['url'], datetime.now()))

    conn.commit()
    conn.close()


def get_user_store(telegram_id):
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('SELECT selected_store FROM users WHERE telegram_id = ?', (telegram_id,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else None


def set_user_store(telegram_id, store_code):
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO users VALUES (?, ?, NULL, ?)',
              (telegram_id, store_code, datetime.now()))
    conn.commit()
    conn.close()


def get_products_by_store(store_code):
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('SELECT * FROM products WHERE store_code = ?', (store_code,))
    rows = c.fetchall()
    conn.close()

    products = []
    for row in rows:
        products.append({
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'rating': row[6],
            'reviews': row[7]
        })
    return products


def get_product_by_id(product_id):
    """Получить товар по ID"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('SELECT * FROM products WHERE id = ?', (product_id,))
    row = c.fetchone()
    conn.close()

    if row:
        return {
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'rating': row[6],
            'reviews_count': row[7],
            'url': row[8]
        }
    return None


def search_products(query, store_code=None):
    """Поиск товаров по названию"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()

    if store_code:
        c.execute('''SELECT * FROM products 
                     WHERE name LIKE ? AND store_code = ?
                     LIMIT 20''',
                  (f'%{query}%', store_code))
    else:
        c.execute('''SELECT * FROM products 
                     WHERE name LIKE ?
                     LIMIT 20''',
                  (f'%{query}%',))

    rows = c.fetchall()
    conn.close()

    products = []
    for row in rows:
        products.append({
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'rating': row[6],
            'reviews_count': row[7],
            'url': row[8]
        })
    return products


def add_to_cart(user_id, product_id, quantity=1):
    """Добавить товар в корзину"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()

    # Проверяем есть ли уже этот товар
    c.execute('SELECT quantity FROM cart WHERE user_id = ? AND product_id = ?',
              (user_id, product_id))
    existing = c.fetchone()

    if existing:
        # Обновляем количество
        new_quantity = existing[0] + quantity
        c.execute('UPDATE cart SET quantity = ? WHERE user_id = ? AND product_id = ?',
                  (new_quantity, user_id, product_id))
    else:
        # Добавляем новый товар
        c.execute('INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, ?)',
                  (user_id, product_id, quantity))

    conn.commit()
    conn.close()


def get_cart(user_id):
    """Получить корзину пользователя"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('''SELECT c.product_id, c.quantity, p.name, p.price, p.category
                 FROM cart c
                 JOIN products p ON c.product_id = p.id
                 WHERE c.user_id = ?''', (user_id,))
    rows = c.fetchall()
    conn.close()

    cart = []
    for row in rows:
        cart.append({
            'product_id': row[0],
            'quantity': row[1],
            'name': row[2],
            'price': row[3],
            'category': row[4]
        })
    return cart


def clear_cart(user_id):
    """Очистить корзину"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('DELETE FROM cart WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()


def remove_from_cart(user_id, product_id):
    """Удалить товар из корзины"""
    conn = sqlite3.connect('magnit.db')
    c = conn.cursor()
    c.execute('DELETE FROM cart WHERE user_id = ? AND product_id = ?',
              (user_id, product_id))
    conn.commit()
    conn.close()