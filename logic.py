from pathlib import Path

import storage

STORAGE_FILE = Path("data", "cart.json")
cart = []


def load_cart() -> list:
    return storage.load_cart(STORAGE_FILE)


def save_cart(items: list) -> None:
    storage.save_cart(STORAGE_FILE, items)
    cart[:] = items


def add_product(name: str, price_str: str) -> str:
    if not storage.valid_name(name):
        return "Ошибка: укажи непустое название товара в UTF-8."
    try:
        price = int(price_str)
    except ValueError:
        return "Ошибка: цена должна быть целым числом. Пример: add Молоко 80"
    if price < 0:
        return "Ошибка: цена не может быть отрицательной."
    save_cart([*cart, {"name": name, "price": price}])
    return f"{name} ({price} руб.) добавлено в корзину."


def show_cart() -> str:
    if not cart:
        return "Корзина пуста."

    result = "\n--- Ваша корзина Самокат ---\n"
    total = 0
    for i, item in enumerate(cart):
        result += f"{i + 1}. {item['name']} — {item['price']} руб.\n"
        total += item["price"]

    result += f"\nИтого к оплате: {total} руб."
    return result


def checkout() -> str:
    if not cart:
        return "Ошибка: корзина пуста, нечего заказывать."

    total = sum(item["price"] for item in cart)
    save_cart([])
    return f"Заказ на сумму {total} руб. успешно оформлен! Курьер уже в пути."


def remove_product(number: str) -> str:
    try:
        index = int(number) - 1
    except ValueError:
        return "Ошибка: укажи целый номер товара из списка."
    if not 0 <= index < len(cart):
        return "Ошибка: товара с таким номером нет."
    name = cart[index]["name"]
    save_cart(cart[:index] + cart[index + 1 :])
    return f"Товар «{name}» удалён из корзины."
