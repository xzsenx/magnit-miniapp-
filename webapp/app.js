// === TELEGRAM WEB APP ===
const tg = window.Telegram?.WebApp;
let userId = null;

// Инициализация Telegram Web App
if (tg) {
    tg.ready();
    tg.expand();

    // Получаем user_id из Telegram
    userId = tg.initDataUnsafe?.user?.id || null;

    // Применяем тему Telegram
    document.documentElement.style.setProperty('--tg-theme-bg-color', tg.themeParams.bg_color || '#ffffff');
    document.documentElement.style.setProperty('--tg-theme-text-color', tg.themeParams.text_color || '#000000');
    document.documentElement.style.setProperty('--tg-theme-hint-color', tg.themeParams.hint_color || '#999999');
    document.documentElement.style.setProperty('--tg-theme-button-color', tg.themeParams.button_color || '#2481cc');
    document.documentElement.style.setProperty('--tg-theme-secondary-bg-color', tg.themeParams.secondary_bg_color || '#f0f0f0');
}

// Для тестирования без Telegram
if (!userId) {
    userId = 123456789; // тестовый ID
}

// === СОСТОЯНИЕ ===
let currentStore = null;
let currentCategory = '';
let currentPage = 1;
let searchTimeout = null;
let cartCount = 0;

// === API ===
const API_BASE = '';

async function api(endpoint, options = {}) {
    try {
        const response = await fetch(API_BASE + endpoint, {
            ...options,
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            }
        });
        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// === ИНИЦИАЛИЗАЦИЯ ===
document.addEventListener('DOMContentLoaded', async () => {
    await loadUserStore();
    await loadCart();

    if (currentStore) {
        await loadCategories();
        await loadProducts();
    } else {
        showStoreModal();
    }
});

// === МАГАЗИНЫ ===
async function loadUserStore() {
    try {
        const data = await api(`/api/user/${userId}/store`);
        if (data.store_code) {
            currentStore = data.store_code;
            document.getElementById('currentStore').textContent = data.address;
        }
    } catch (e) {
        console.error('Failed to load user store:', e);
    }
}

async function loadStores() {
    const storesList = document.getElementById('storesList');
    storesList.innerHTML = '<div class="loading"><span class="spinner"></span>Загрузка...</div>';

    try {
        const data = await api('/api/stores');

        storesList.innerHTML = data.stores.map(store => `
            <div class="store-item ${store.shop_code === currentStore ? 'selected' : ''}"
                 onclick="selectStore('${store.shop_code}', '${store.address.replace(/'/g, "\\'")}')">
                <div class="store-address">📍 ${store.address}</div>
                <div class="store-products">${store.product_count} товаров</div>
            </div>
        `).join('');
    } catch (e) {
        storesList.innerHTML = '<div class="loading">Ошибка загрузки</div>';
    }
}

async function selectStore(storeCode, address) {
    try {
        await api('/api/user/store', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, store_code: storeCode })
        });

        currentStore = storeCode;
        document.getElementById('currentStore').textContent = address;
        closeStoreModal();

        await loadCategories();
        await loadProducts();

        // Haptic feedback
        if (tg?.HapticFeedback) {
            tg.HapticFeedback.impactOccurred('light');
        }
    } catch (e) {
        alert('Ошибка выбора магазина');
    }
}

function showStoreModal() {
    document.getElementById('storeModal').classList.add('active');
    loadStores();
}

function closeStoreModal() {
    document.getElementById('storeModal').classList.remove('active');
}

// === КАТЕГОРИИ ===
async function loadCategories() {
    if (!currentStore) return;

    try {
        const data = await api(`/api/products/${currentStore}/categories`);
        const container = document.getElementById('categories');

        container.innerHTML = `
            <button class="category-btn active" data-category="" onclick="selectCategory('')">Все</button>
            ${data.categories.map(cat => `
                <button class="category-btn" data-category="${cat}" onclick="selectCategory('${cat.replace(/'/g, "\\'")}')">${cat}</button>
            `).join('')}
        `;
    } catch (e) {
        console.error('Failed to load categories:', e);
    }
}

function selectCategory(category) {
    currentCategory = category;
    currentPage = 1;

    // Обновляем UI кнопок
    document.querySelectorAll('.category-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.category === category);
    });

    loadProducts();
}

// === ТОВАРЫ ===
async function loadProducts() {
    if (!currentStore) {
        document.getElementById('productsList').innerHTML = '<div class="loading">Сначала выберите магазин</div>';
        return;
    }

    const container = document.getElementById('productsList');
    container.innerHTML = '<div class="loading"><span class="spinner"></span>Загрузка...</div>';

    try {
        const searchQuery = document.getElementById('searchInput').value;
        let url = `/api/products/${currentStore}?page=${currentPage}&limit=20`;

        if (currentCategory) url += `&category=${encodeURIComponent(currentCategory)}`;
        if (searchQuery) url += `&search=${encodeURIComponent(searchQuery)}`;

        const data = await api(url);

        if (data.products.length === 0) {
            container.innerHTML = '<div class="loading">Товары не найдены</div>';
            document.getElementById('pagination').innerHTML = '';
            return;
        }

        container.innerHTML = data.products.map(product => `
            <div class="product-card">
                <div class="product-name">${product.name}</div>
                <div class="product-meta">
                    <span class="product-price">${product.price} ₽</span>
                    <span class="product-rating">⭐ ${product.rating || '—'}</span>
                </div>
                <button class="product-add-btn" onclick="addToCart('${product.id}', this)">
                    🛒 В корзину
                </button>
            </div>
        `).join('');

        // Пагинация
        renderPagination(data.page, data.pages);

    } catch (e) {
        container.innerHTML = '<div class="loading">Ошибка загрузки</div>';
    }
}

function renderPagination(current, total) {
    const container = document.getElementById('pagination');

    if (total <= 1) {
        container.innerHTML = '';
        return;
    }

    let html = '';

    html += `<button ${current === 1 ? 'disabled' : ''} onclick="goToPage(${current - 1})">←</button>`;

    for (let i = Math.max(1, current - 2); i <= Math.min(total, current + 2); i++) {
        html += `<button class="${i === current ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
    }

    html += `<button ${current === total ? 'disabled' : ''} onclick="goToPage(${current + 1})">→</button>`;

    container.innerHTML = html;
}

function goToPage(page) {
    currentPage = page;
    loadProducts();
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// === ПОИСК ===
function debounceSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
        currentPage = 1;
        loadProducts();
    }, 500);
}

async function aiSearch() {
    const query = document.getElementById('searchInput').value;
    if (!query) {
        alert('Введите запрос для поиска');
        return;
    }

    const container = document.getElementById('productsList');
    container.innerHTML = '<div class="loading"><span class="spinner"></span>🤖 AI ищет...</div>';

    try {
        const data = await api('/api/search/ai', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, query })
        });

        if (data.products.length === 0) {
            container.innerHTML = '<div class="loading">AI ничего не нашёл</div>';
            return;
        }

        container.innerHTML = data.products.map(product => `
            <div class="product-card">
                <div class="product-name">${product.name}</div>
                <div class="product-meta">
                    <span class="product-price">${product.price} ₽</span>
                    <span class="product-rating">⭐ ${product.rating || '—'}</span>
                </div>
                <button class="product-add-btn" onclick="addToCart('${product.id}', this)">
                    🛒 В корзину
                </button>
            </div>
        `).join('');

        document.getElementById('pagination').innerHTML = '';

        if (tg?.HapticFeedback) {
            tg.HapticFeedback.notificationOccurred('success');
        }

    } catch (e) {
        container.innerHTML = '<div class="loading">Ошибка AI поиска</div>';
    }
}

// === КОРЗИНА ===
async function loadCart() {
    try {
        const data = await api(`/api/cart/${userId}`);
        cartCount = data.count;
        updateCartBadge();
        renderCart(data);
    } catch (e) {
        console.error('Failed to load cart:', e);
    }
}

function updateCartBadge() {
    document.getElementById('cartBadge').textContent = cartCount;
}

function renderCart(data) {
    const container = document.getElementById('cartItems');
    const footer = document.getElementById('cartFooter');

    if (data.items.length === 0) {
        container.innerHTML = '<div class="empty-cart">🛒 Корзина пуста</div>';
        footer.style.display = 'none';
        return;
    }

    container.innerHTML = data.items.map(item => `
        <div class="cart-item">
            <div class="cart-item-info">
                <div class="cart-item-name">${item.name}</div>
                <div class="cart-item-price">${item.price} ₽ × ${item.quantity} = ${item.price * item.quantity} ₽</div>
            </div>
            <div class="cart-item-controls">
                <button class="quantity-btn" onclick="updateQuantity('${item.product_id}', ${item.quantity - 1})">−</button>
                <span class="cart-item-quantity">${item.quantity}</span>
                <button class="quantity-btn" onclick="updateQuantity('${item.product_id}', ${item.quantity + 1})">+</button>
                <button class="remove-btn" onclick="removeFromCart('${item.product_id}')">🗑</button>
            </div>
        </div>
    `).join('');

    document.getElementById('cartTotal').textContent = data.total + ' ₽';
    footer.style.display = 'block';
}

async function addToCart(productId, button) {
    try {
        await api('/api/cart/add', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, product_id: productId, quantity: 1 })
        });

        // Анимация кнопки
        button.textContent = '✓ Добавлено';
        button.classList.add('added');
        setTimeout(() => {
            button.textContent = '🛒 В корзину';
            button.classList.remove('added');
        }, 1500);

        cartCount++;
        updateCartBadge();

        if (tg?.HapticFeedback) {
            tg.HapticFeedback.impactOccurred('light');
        }

    } catch (e) {
        alert('Ошибка добавления');
    }
}

async function updateQuantity(productId, newQuantity) {
    if (newQuantity < 1) {
        await removeFromCart(productId);
        return;
    }

    // Для простоты удаляем и добавляем заново
    try {
        await api('/api/cart/remove', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, product_id: productId })
        });

        await api('/api/cart/add', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, product_id: productId, quantity: newQuantity })
        });

        await loadCart();
    } catch (e) {
        alert('Ошибка');
    }
}

async function removeFromCart(productId) {
    try {
        await api('/api/cart/remove', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, product_id: productId })
        });

        await loadCart();

        if (tg?.HapticFeedback) {
            tg.HapticFeedback.impactOccurred('medium');
        }
    } catch (e) {
        alert('Ошибка удаления');
    }
}

async function clearCart() {
    if (!confirm('Очистить корзину?')) return;

    try {
        await api(`/api/cart/clear/${userId}`, { method: 'POST' });
        cartCount = 0;
        updateCartBadge();
        await loadCart();
    } catch (e) {
        alert('Ошибка');
    }
}

function checkout() {
    if (tg) {
        tg.showAlert('Заказ оформлен! Спасибо за покупку 🎉');
        clearCart();
    } else {
        alert('Заказ оформлен!');
    }
}

// === AI КОРЗИНА ===
function setAIRequest(text) {
    document.getElementById('aiRequest').value = text;
}

async function submitAICart() {
    const request = document.getElementById('aiRequest').value.trim();
    if (!request) {
        alert('Опишите что вам нужно');
        return;
    }

    if (!currentStore) {
        alert('Сначала выберите магазин');
        showStoreModal();
        return;
    }

    const btn = document.getElementById('aiSubmitBtn');
    const resultDiv = document.getElementById('aiResult');

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span>AI думает...';
    resultDiv.innerHTML = '';

    try {
        const data = await api('/api/cart/ai', {
            method: 'POST',
            body: JSON.stringify({ user_id: userId, request })
        });

        resultDiv.innerHTML = `
            <div class="analysis">✅ ${data.analysis}</div>
            ${data.items.map(item => `
                <div class="cart-item">
                    <div class="cart-item-info">
                        <div class="cart-item-name">${item.name}</div>
                        <div class="cart-item-price">${item.price} ₽ × ${item.quantity}</div>
                    </div>
                </div>
            `).join('')}
            <div class="cart-total" style="margin-top: 16px;">
                <span>Итого:</span>
                <span>${data.total} ₽</span>
            </div>
            <div class="explanation">💡 ${data.explanation}</div>
        `;

        await loadCart();

        if (tg?.HapticFeedback) {
            tg.HapticFeedback.notificationOccurred('success');
        }

    } catch (e) {
        resultDiv.innerHTML = '<div class="loading">❌ Ошибка AI. Попробуйте ещё раз.</div>';
    } finally {
        btn.disabled = false;
        btn.textContent = '✨ Собрать корзину';
    }
}

// === ТАБЫ ===
function switchTab(tabName) {
    // Убираем активный класс
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

    // Добавляем активный класс
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    document.getElementById(`${tabName}-tab`).classList.add('active');

    // При переключении на корзину — обновляем
    if (tabName === 'cart') {
        loadCart();
    }
}

// Закрытие модалки по клику вне её
document.getElementById('storeModal').addEventListener('click', (e) => {
    if (e.target.id === 'storeModal') {
        closeStoreModal();
    }
});
