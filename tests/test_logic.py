import pytest
import logic
from logic import cart, add_product, show_cart, checkout

@pytest.fixture(autouse=True)
def clear_cart():
    """Очищает корзину перед каждым тестом, чтобы тесты не мешали друг другу."""
    cart.clear()

def test_add_product():
    result = add_product("Хлеб", "50")
    assert "добавлено в корзину" in result
    assert len(cart) == 1
    assert cart[0]["name"] == "Хлеб"
    assert cart[0]["price"] == 50

def test_add_product_error():
    result = add_product("Сыр", "abc")
    assert "Ошибка" in result
    assert len(cart) == 0

def test_show_cart():
    add_product("Молоко", "80")
    add_product("Хлеб", "50")
    result = show_cart()
    assert "Молоко — 80 руб." in result
    assert "Хлеб — 50 руб." in result
    assert "Итого к оплате: 130 руб." in result

def test_checkout():
    add_product("Молоко", "80")
    result = checkout()
    assert "Заказ на сумму 80 руб. успешно оформлен!" in result
    assert len(cart) == 0  # Корзина должна очиститься
