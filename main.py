import logic
from chat import ChatError, ChatSession
from products import ProductLookupError, lookup_product
from storage import StorageError


def print_help():
    print("\nДоступные команды:")
    print("  add <название> <цена> - Добавить продукт (пример: add Хлеб 50)")
    print("  list                  - Показать корзину")
    print("  remove <номер>        - Удалить один товар по номеру из list")
    print("  product <штрихкод>    - Найти продукт в Open Food Facts")
    print("  chat                  - Советы по покупкам (/clear, /exit)")
    print("  checkout              - Оформить заказ")
    print("  help                  - Показать эту справку")
    print("  exit                  - Выйти из программы\n")


def run_chat():
    session = ChatSession()
    print("Чат запущен. /clear — очистить историю, /exit — вернуться к корзине.")
    while True:
        try:
            prompt = input("Чат > ").strip()
        except EOFError:
            return
        if not prompt:
            continue
        if prompt == "/exit":
            return
        if prompt == "/clear":
            session.clear()
            print("История чата очищена.")
            continue
        if prompt.startswith("/"):
            print("Ошибка: в чате доступны /clear и /exit без аргументов.")
            continue
        try:
            print(session.ask(prompt))
        except ChatError as error:
            print(f"Ошибка чата: {error}")


def main():
    try:
        logic.cart[:] = logic.load_cart()
    except StorageError as error:
        print(f"Ошибка чтения корзины: {error}")
        return 1
    print("Привет! Я твой консольный помощник по заказу продуктов Самокат.")
    print("Напиши 'help', чтобы узнать, что я умею.")

    while True:
        try:
            user_input = input("\nВведи команду > ").strip()
        except EOFError:
            break

        if not user_input:
            print("Ошибка: пустая команда. Введи что-нибудь.")
            continue

        parts = user_input.split(maxsplit=2)
        command = parts[0].lower()

        if command in {"list", "checkout", "help", "exit", "chat"} and len(parts) != 1:
            print(f"Ошибка: команда '{command}' не принимает аргументы.")
            continue

        try:
            if command == "exit":
                print("Пока! Хорошего дня.")
                break
            elif command == "chat":
                run_chat()
            elif command == "help":
                print_help()
            elif command == "add":
                if len(parts) != 3 or not parts[1]:
                    print("Ошибка: укажи название и цену. Пример: add Молоко 80")
                else:
                    print(logic.add_product(parts[1], parts[2]))
            elif command == "remove":
                if len(parts) == 2:
                    print(logic.remove_product(parts[1]))
                else:
                    print("Ошибка: укажи один номер товара. Пример: remove 1")
            elif command == "product":
                if len(parts) != 2:
                    print("Ошибка: укажи один штрихкод. Пример: product 3017620422003")
                    continue
                product = lookup_product(parts[1])
                print(f"Товар: {product.name}")
                if product.nutri_score:
                    print(f"Nutri-Score: {product.nutri_score}")
                else:
                    print("Nutri-Score: нет данных")
            elif command == "list":
                print(logic.show_cart())
            elif command == "checkout":
                print(logic.checkout())
            else:
                print(
                    f"Ошибка: неизвестная команда '{command}'. "
                    "Напиши 'help' для списка команд."
                )
        except ProductLookupError as error:
            print(f"Ошибка поиска товара: {error}")
        except StorageError as error:
            print(f"Ошибка сохранения корзины: {error}")


if __name__ == "__main__":
    raise SystemExit(main())
