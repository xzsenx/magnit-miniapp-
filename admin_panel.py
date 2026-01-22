# admin_panel.py
from flask import Flask, render_template, request, jsonify, send_file
import sqlite3
import json
from datetime import datetime
import os

app = Flask(__name__)

# Пароль админки (поменяй!)
ADMIN_PASSWORD = "admin123"


def get_db():
    """Подключение к БД"""
    return sqlite3.connect('magnit.db')


def check_auth(password):
    """Проверка пароля"""
    return password == ADMIN_PASSWORD


# === ГЛАВНАЯ СТРАНИЦА ===
@app.route('/')
def index():
    password = request.args.get('password', '')

    if not check_auth(password):
        return render_template('login.html')

    # Статистика
    conn = get_db()
    c = conn.cursor()

    c.execute('SELECT COUNT(*) FROM stores')
    stores_count = c.fetchone()[0]

    c.execute('SELECT COUNT(*) FROM products')
    products_count = c.fetchone()[0]

    c.execute('SELECT COUNT(*) FROM users')
    users_count = c.fetchone()[0]

    c.execute('SELECT COUNT(*) FROM cart')
    cart_items = c.fetchone()[0]

    conn.close()

    return render_template('admin.html',
                           stores=stores_count,
                           products=products_count,
                           users=users_count,
                           cart_items=cart_items,
                           password=password)


# === МАГАЗИНЫ ===
@app.route('/api/stores')
def api_stores():
    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT shop_code, address, name, 
                 (SELECT COUNT(*) FROM products WHERE store_code = shop_code) as product_count
                 FROM stores''')

    stores = []
    for row in c.fetchall():
        stores.append({
            'shop_code': row[0],
            'address': row[1],
            'name': row[2],
            'products': row[3]
        })

    conn.close()
    return jsonify(stores)


# === ТОВАРЫ МАГАЗИНА ===
@app.route('/api/store/<shop_code>/products')
def api_store_products(shop_code):
    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT id, name, price, category, rating, reviews_count, updated_at
                 FROM products WHERE store_code = ?
                 ORDER BY updated_at DESC''', (shop_code,))

    products = []
    for row in c.fetchall():
        products.append({
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'rating': row[4],
            'reviews': row[5],
            'updated': row[6]
        })

    conn.close()
    return jsonify(products)


# === ЭКСПОРТ ТОВАРОВ В JSON ===
@app.route('/api/store/<shop_code>/export')
def export_store(shop_code):
    conn = get_db()
    c = conn.cursor()

    c.execute('SELECT * FROM products WHERE store_code = ?', (shop_code,))

    products = []
    for row in c.fetchall():
        products.append({
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'category_id': row[4],
            'store_code': row[5],
            'rating': row[6],
            'reviews_count': row[7],
            'url': row[8],
            'updated_at': row[9]
        })

    conn.close()

    # Сохраняем в файл
    filename = f'export_{shop_code}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(products, f, ensure_ascii=False, indent=2)

    return send_file(filename, as_attachment=True)


# === УДАЛИТЬ ТОВАРЫ МАГАЗИНА ===
@app.route('/api/store/<shop_code>/delete', methods=['POST'])
def delete_store_products(shop_code):
    password = request.json.get('password')

    if not check_auth(password):
        return jsonify({'error': 'Неверный пароль'}), 403

    conn = get_db()
    c = conn.cursor()

    c.execute('DELETE FROM products WHERE store_code = ?', (shop_code,))
    deleted = c.rowcount

    conn.commit()
    conn.close()

    return jsonify({'deleted': deleted})


# === ПОЛЬЗОВАТЕЛИ ===
@app.route('/api/users')
def api_users():
    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT u.telegram_id, u.selected_store, u.created_at,
                 (SELECT COUNT(*) FROM cart WHERE user_id = u.telegram_id) as cart_count
                 FROM users u''')

    users = []
    for row in c.fetchall():
        users.append({
            'telegram_id': row[0],
            'store': row[1],
            'registered': row[2],
            'cart_items': row[3]
        })

    conn.close()
    return jsonify(users)


# === ПОИСК ТОВАРА ===
@app.route('/api/search')
def api_search():
    query = request.args.get('q', '')

    if not query:
        return jsonify([])

    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT id, name, price, category, store_code, rating
                 FROM products 
                 WHERE name LIKE ?
                 LIMIT 50''', (f'%{query}%',))

    results = []
    for row in c.fetchall():
        results.append({
            'id': row[0],
            'name': row[1],
            'price': row[2],
            'category': row[3],
            'store': row[4],
            'rating': row[5]
        })

    conn.close()
    return jsonify(results)


# === СТАТИСТИКА ПО КАТЕГОРИЯМ ===
@app.route('/api/categories')
def api_categories():
    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT category, COUNT(*) as count, AVG(price) as avg_price
                 FROM products
                 GROUP BY category
                 ORDER BY count DESC
                 LIMIT 20''')

    categories = []
    for row in c.fetchall():
        categories.append({
            'name': row[0],
            'count': row[1],
            'avg_price': round(row[2], 2) if row[2] else 0
        })

    conn.close()
    return jsonify(categories)


# === АНАЛИЗ ЦЕН ===
@app.route('/api/price_analysis')
def price_analysis():
    conn = get_db()
    c = conn.cursor()

    c.execute('''SELECT category, 
                 MIN(price) as min_price,
                 MAX(price) as max_price,
                 AVG(price) as avg_price,
                 COUNT(*) as count
                 FROM products
                 GROUP BY category
                 ORDER BY count DESC
                 LIMIT 20''')

    analysis = []
    for row in c.fetchall():
        analysis.append({
            'category': row[0],
            'min': round(row[1], 2),
            'max': round(row[2], 2),
            'avg': round(row[3], 2),
            'count': row[4]
        })

    conn.close()
    return jsonify(analysis)

# === ОЧИСТКА СТАРЫХ ТОВАРОВ ===
@app.route('/api/cleanup', methods=['POST'])
def cleanup_old():
    password = request.json.get('password')
    days = request.json.get('days', 7)

    if not check_auth(password):
        return jsonify({'error': 'Неверный пароль'}), 403

    conn = get_db()
    c = conn.cursor()

    c.execute('''DELETE FROM products 
                 WHERE updated_at < datetime('now', '-' || ? || ' days')''', (days,))

    deleted = c.rowcount
    conn.commit()
    conn.close()

    return jsonify({'deleted': deleted})


# === МАССОВЫЙ ПАРСИНГ ===
@app.route('/api/parse_all', methods=['POST'])
def parse_all_stores():
    password = request.json.get('password')

    if not check_auth(password):
        return jsonify({'error': 'Неверный пароль'}), 403

    from parser_magnit import parse_store
    from database import add_products

    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT shop_code FROM stores')
    stores = [row[0] for row in c.fetchall()]
    conn.close()

    total_products = 0

    for shop_code in stores:
        try:
            products = parse_store(shop_code)
            add_products(products)
            total_products += len(products)
        except Exception as e:
            print(f"Ошибка парсинга {shop_code}: {e}")

    return jsonify({'stores': len(stores), 'products': total_products})


# === ОБНОВИТЬ ТОВАРЫ МАГАЗИНА (ПЕРЕПАРСИТЬ) ===
@app.route('/api/store/<shop_code>/refresh', methods=['POST'])
def refresh_store(shop_code):
    password = request.json.get('password')

    if not check_auth(password):
        return jsonify({'error': 'Неверный пароль'}), 403

    try:
        from parser_magnit import parse_store
        from database import add_products

        # Сначала удаляем старые
        conn = get_db()
        c = conn.cursor()
        c.execute('DELETE FROM products WHERE store_code = ?', (shop_code,))
        conn.commit()
        conn.close()

        # Парсим заново
        products = parse_store(shop_code)
        add_products(products)

        # Логируем
        log_action('refresh_store', f'Обновлён магазин {shop_code}: {len(products)} товаров')

        return jsonify({'products': len(products)})

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# === ЗАПУСК ===
if __name__ == '__main__':
    # Создаём папку для шаблонов
    os.makedirs('templates', exist_ok=True)

    print("🔥 Админка запущена на http://localhost:5000")
    print("🔑 Пароль: admin123")

    app.run(debug=True, host='0.0.0.0', port=5000)