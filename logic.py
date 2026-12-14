import json
from pathlib import Path
from tempfile import TemporaryDirectory

STORAGE_FILE = Path("data", "cart.json")
cart = []


def load_cart() -> list:
    try:
        with STORAGE_FILE.open("r", encoding="utf-8") as file:
            items = json.load(file)
    except FileNotFoundError:
        return []

    if not isinstance(items, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("name"), str)
        or type(item.get("price")) is not int
        or item["price"] < 0
        for item in items
    ):
        raise ValueError("неверный формат корзины")
    return items


def save_cart(items: list) -> None:
    STORAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=STORAGE_FILE.parent) as directory:
        temporary = Path(directory) / STORAGE_FILE.name
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(items, file, ensure_ascii=False, indent=4)
        temporary.replace(STORAGE_FILE)
        cart[:] = items


def add_product(name: str, price_str: str) -> str:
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
