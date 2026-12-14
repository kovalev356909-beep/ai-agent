import json
from pathlib import Path

STORAGE_FILE = Path("data", "cart.json")
STORAGE_FILE.parent.mkdir(parents=True, exist_ok=True)


def load_cart() -> list:
    try:
        with STORAGE_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return []


cart = load_cart()


def save_cart() -> None:
    with STORAGE_FILE.open("w", encoding="utf-8") as file:
        json.dump(cart, file, ensure_ascii=False, indent=4)


def add_product(name: str, price_str: str) -> str:
    try:
        price = int(price_str)
        if price < 0:
            return "Ошибка: цена не может быть отрицательной."
        cart.append({"name": name, "price": price})
        save_cart()  # <-- Сохраняем после добавления
        return f"{name} ({price} руб.) добавлено в корзину."
    except ValueError:
        return "Ошибка: цена должна быть целым числом. Пример: add Молоко 80"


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
    cart.clear()
    save_cart()  # <-- Сохраняем очищенную корзину
    return f"Заказ на сумму {total} руб. успешно оформлен! Курьер уже в пути."
