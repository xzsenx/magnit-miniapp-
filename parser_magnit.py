# parser_magnit.py
import requests
from bs4 import BeautifulSoup
import json
import time
import re
import csv

CATEGORIES = [
    {"id": "47161", "slug": "alkogol_core_mm_gm", "name": "Алкоголь"},
    {"id": "65055", "slug": "testmmgotovaya_eda", "name": "Готовая еда"},
    {"id": "63963", "slug": "testmmmolochnyy_prilavok", "name": "Молочный прилавок"},
    {"id": "63905", "slug": "testmmovoshchi_i_frukty", "name": "Овощи и фрукты"},
    {"id": "65001", "slug": "testmmkhleb_i_vypechka", "name": "Хлеб и выпечка"},
    {"id": "64121", "slug": "testmmbakaleya", "name": "Бакалея"},
    {"id": "64199", "slug": "testmmkonservy", "name": "Консервы"},
    {"id": "64243", "slug": "testmmptitsa_myaso_ryba", "name": "Птица, мясо"},
    {"id": "4998", "slug": "ryba_moreprodukty", "name": "Рыба, морепродукты"},
    {"id": "64467", "slug": "testmmzamorozka", "name": "Заморозка"},
    {"id": "64697", "slug": "testmmsladosti", "name": "Сладости"},
    {"id": "63829", "slug": "testmmsneki", "name": "Снеки"},
    {"id": "63873", "slug": "testmmchay_kofe_kakao", "name": "Чай, кофе, какао"},
    {"id": "63791", "slug": "testmmvoda_i_napitki", "name": "Вода и напитки"},
    {"id": "64419", "slug": "testmmdlya_detey_1_uroven", "name": "Для детей"},
    {"id": "64799", "slug": "testmmdlya_zhivotnykh", "name": "Для животных"},
    {"id": "64893", "slug": "testmmgigiena_i_ukhod1", "name": "Гигиена и уход"},
    {"id": "64603", "slug": "testmmdom", "name": "Для дома и не только"},
]

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}


def parse_category(category_id, slug, category_name, store_code="312327"):
    """Парсим всю категорию со всех страниц"""

    base_url = f"https://magnit.ru/catalog/{category_id}-{slug}?shopCode={store_code}&shopType=express"

    print(f"\n{'=' * 60}")
    print(f"📦 {category_name}")
    print(f"{'=' * 60}")

    all_products = []
    seen_ids = set()
    page = 1

    while True:
        url = f"{base_url}&page={page}"

        print(f"  Страница {page}... ", end="", flush=True)

        try:
            r = requests.get(url, headers=headers, timeout=15)

            if r.status_code != 200:
                print(f"Ошибка {r.status_code}")
                break

            soup = BeautifulSoup(r.text, 'html.parser')
            cards = soup.find_all('article', class_='unit-catalog-product-preview')

            if not cards:
                print("Нет товаров")
                break

            new_count = 0

            for card in cards:
                try:
                    # Название
                    title_elem = card.find('div', class_='unit-catalog-product-preview-title')
                    name = title_elem.get_text(strip=True) if title_elem else None

                    # Цена
                    price_elem = card.find('span', class_='unit-catalog-product-preview-prices__regular')
                    price_text = price_elem.get_text(strip=True) if price_elem else "0"
                    price = float(
                        re.sub(r'[^\d.]', '', price_text.replace('₽', '').replace(',', '.'))) if price_text else 0

                    # ID и URL
                    link = card.find('a')
                    href = link.get('href', '') if link else ''

                    prod_id = None
                    if href:
                        match = re.search(r'/product/(\d+)', href)
                        if match:
                            prod_id = match.group(1)

                    # Рейтинг
                    rating = 0.0
                    rating_elem = card.find('span', class_='unit-catalog-product-preview-rating-score')
                    if rating_elem:
                        rating_text = rating_elem.get_text(strip=True)
                        try:
                            rating = float(rating_text)
                        except:
                            rating = 0.0

                    # Количество отзывов
                    reviews_count = 0
                    reviews_elem = card.find('span', class_='unit-catalog-product-preview-rating-comments')
                    if reviews_elem:
                        reviews_text = reviews_elem.get_text(strip=True)
                        match = re.search(r'(\d+)', reviews_text)
                        if match:
                            reviews_count = int(match.group(1))

                    if name and prod_id:
                        if prod_id not in seen_ids:
                            seen_ids.add(prod_id)
                            all_products.append({
                                'id': prod_id,
                                'name': name,
                                'price': price,
                                'url': f"https://magnit.ru{href}",
                                'category': category_name,
                                'category_id': category_id,
                                'store_code': store_code,
                                'rating': rating,
                                'reviews_count': reviews_count
                            })
                            new_count += 1

                except:
                    continue

            print(f"{new_count} новых")

            if new_count == 0:
                break

            page += 1
            time.sleep(1)

        except Exception as e:
            print(f"Ошибка: {e}")
            break

    print(f"  ✅ ИТОГО: {len(all_products)} товаров")
    return all_products


def parse_store(store_code="312327"):
    """Парсим весь магазин"""

    all_products = []

    print(f"\n🚀 ПАРСИНГ МАГАЗИНА {store_code}\n")

    for i, cat in enumerate(CATEGORIES, 1):
        print(f"[{i}/{len(CATEGORIES)}]")

        products = parse_category(cat['id'], cat['slug'], cat['name'], store_code)
        all_products.extend(products)

        print(f"  📦 Всего: {len(all_products)} товаров\n")

        time.sleep(2)

    return all_products


def save_to_json(products, filename="products.json"):
    """Сохраняем в JSON"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(products, f, ensure_ascii=False, indent=2)
    print(f"✅ Сохранено в {filename}")


def save_to_csv(products, filename="products.csv"):
    """Сохраняем в CSV"""
    if not products:
        return

    with open(filename, 'w', encoding='utf-8-sig', newline='') as f:
        fields = ['id', 'name', 'price', 'category', 'category_id', 'store_code', 'rating', 'reviews_count', 'url']
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(products)

    print(f"✅ Сохранено в {filename}")


if __name__ == "__main__":
    print("🧪 ТЕСТ парсера")

    # Тест на одной категории
    test = parse_category("63963", "testmmmolochnyy_prilavok", "Молочный прилавок")

    if test:
        print(f"\n📋 Первые 5 товаров:")
        for p in test[:5]:
            print(f"  {p['price']}₽ - {p['name'][:50]}")
            print(f"     ⭐ {p['rating']} • {p['reviews_count']} отзывов")

        ans = input("\n▶️  Парсить весь магазин? (y/n): ")

        if ans.lower() == 'y':
            all_prod = parse_store()

            save_to_json(all_prod)
            save_to_csv(all_prod)

            print(f"\n🎉 ГОТОВО! {len(all_prod)} товаров")