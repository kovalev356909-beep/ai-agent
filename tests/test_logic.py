import pytest

import logic
import storage
from logic import add_product, cart, checkout, show_cart


@pytest.fixture(autouse=True)
def isolated_cart(tmp_path, monkeypatch):
    monkeypatch.setattr(logic, "STORAGE_FILE", tmp_path / "data" / "cart.json")
    cart.clear()
    yield
    cart.clear()


def test_add_product():
    result = add_product("Хлеб", "50")
    assert "добавлено в корзину" in result
    assert len(cart) == 1
    assert cart[0]["name"] == "Хлеб"
    assert cart[0]["price"] == 50


@pytest.mark.parametrize(
    ("price", "message"),
    [("abc", "должна быть целым числом"), ("-1", "не может быть отрицательной")],
)
def test_add_product_error(price, message):
    result = add_product("Сыр", price)
    assert message in result
    assert len(cart) == 0
    assert not logic.STORAGE_FILE.exists()


@pytest.mark.parametrize("name", ["   ", "\ud800"])
def test_add_rejects_invalid_name(name):
    add_product("Хлеб", "50")
    original = logic.STORAGE_FILE.read_bytes()
    assert "Ошибка" in add_product(name, "80")
    assert logic.STORAGE_FILE.read_bytes() == original
    assert cart == logic.load_cart() == [{"name": "Хлеб", "price": 50}]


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
    assert logic.load_cart() == []


def test_first_run():
    assert logic.load_cart() == []
    assert show_cart() == "Корзина пуста."
    assert "нечего заказывать" in checkout()
    assert not logic.STORAGE_FILE.exists()


def test_remove_one_of_two_items_with_same_name():
    add_product("Хлеб", "50")
    add_product("Хлеб", "70")
    assert logic.remove_product("1") == "Товар «Хлеб» удалён из корзины."
    assert cart == logic.load_cart() == [{"name": "Хлеб", "price": 70}]


@pytest.mark.parametrize("number", ["abc", "0", "-1", "2"])
def test_invalid_remove_keeps_cart(number):
    add_product("Хлеб", "50")
    assert "Ошибка" in logic.remove_product(number)
    assert cart == logic.load_cart() == [{"name": "Хлеб", "price": 50}]


@pytest.mark.parametrize(
    "contents",
    [
        b"{",
        b"\xff",
        b"{}",
        b"[null]",
        b'[{"price": 10}]',
        b'[{"name": "Milk", "price": true}]',
        b'[{"name": "Milk", "price": -1}]',
    ],
)
def test_bad_storage_is_preserved(contents):
    logic.STORAGE_FILE.parent.mkdir()
    logic.STORAGE_FILE.write_bytes(contents)
    with pytest.raises(storage.StorageError):
        logic.load_cart()
    assert logic.STORAGE_FILE.read_bytes() == contents


def test_partial_write_keeps_last_saved_cart(monkeypatch):
    add_product("Хлеб", "50")
    original = logic.STORAGE_FILE.read_bytes()

    def interrupted_dump(items, file, **kwargs):
        file.write("[")
        raise OSError("диск заполнен")

    monkeypatch.setattr(storage.json, "dump", interrupted_dump)
    with pytest.raises(storage.StorageError, match="Не удалось сохранить") as error:
        checkout()
    assert isinstance(error.value.__cause__, OSError)
    assert "диск заполнен" in str(error.value.__cause__)
    assert cart == [{"name": "Хлеб", "price": 50}]
    assert logic.STORAGE_FILE.read_bytes() == original
    assert list(logic.STORAGE_FILE.parent.iterdir()) == [logic.STORAGE_FILE]


def test_storage_uses_supplied_path(tmp_path):
    path = tmp_path / "другая корзина" / "товары.json"
    items = [{"name": "Чай", "price": 75}]
    storage.save_cart(path, items)
    assert storage.load_cart(path) == items
    assert cart == []
    assert not logic.STORAGE_FILE.exists()


def test_storage_reports_cleanup_failure(tmp_path, monkeypatch):
    path = tmp_path / "cart.json"
    path.mkdir()

    def deny_cleanup(temporary_path, **kwargs):
        raise PermissionError("нет доступа")

    monkeypatch.setattr(type(path), "unlink", deny_cleanup)
    with pytest.raises(storage.StorageError, match="временный файл") as error:
        storage.save_cart(path, [])
    assert isinstance(error.value.__cause__, PermissionError)
    assert path.is_dir()
