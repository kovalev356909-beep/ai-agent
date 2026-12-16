import subprocess
import sys
from pathlib import Path

import pytest

import logic
import main

ENTRY_POINT = Path(main.__file__).resolve()


def run_cli(directory, *commands):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ENTRY_POINT)],
        cwd=directory,
        check=False,
        input="\n".join(commands) + "\n",
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    )


def test_cart_survives_restarts(tmp_path):
    first = run_cli(tmp_path, "list", "add Хлеб 50", "add Сыр 90", "add Чай 75", "exit")
    assert first.returncode == 0
    assert "Корзина пуста." in first.stdout

    second = run_cli(tmp_path, "list", "remove 2", "exit")
    assert second.returncode == 0
    assert "1. Хлеб — 50 руб." in second.stdout
    assert "2. Сыр — 90 руб." in second.stdout
    assert "3. Чай — 75 руб." in second.stdout
    assert "Итого к оплате: 215 руб." in second.stdout

    third = run_cli(tmp_path, "list", "checkout", "exit")
    assert third.returncode == 0
    assert "1. Хлеб — 50 руб." in third.stdout
    assert "2. Чай — 75 руб." in third.stdout
    assert "Сыр" not in third.stdout
    assert "Итого к оплате: 125 руб." in third.stdout
    assert "Заказ на сумму 125 руб. успешно оформлен" in third.stdout

    fourth = run_cli(tmp_path, "list", "exit")
    assert fourth.returncode == 0
    assert "Корзина пуста." in fourth.stdout


def test_cli_continues_after_invalid_commands(tmp_path):
    result = run_cli(
        tmp_path,
        "",
        "ошибка",
        "exit лишнее",
        "add Сыр",
        "add Сыр abc",
        "remove",
        "remove 1 2",
        "help",
        "add Хлеб 50",
        "list",
        "exit",
    )
    assert result.returncode == 0
    for message in (
        "пустая команда",
        "неизвестная команда 'ошибка'",
        "не принимает аргументы",
        "укажи название и цену",
        "цена должна быть целым числом",
        "Доступные команды",
        "1. Хлеб — 50 руб.",
        "Пока!",
    ):
        assert message in result.stdout
    assert result.stdout.count("укажи один номер товара") == 2


@pytest.mark.parametrize(
    "contents",
    [
        b"{",
        b'[{"name": " ", "price": 50}]',
        rb'[{"name": "\ud800", "price": 50}]',
    ],
    ids=["invalid-json", "blank-name", "invalid-unicode-name"],
)
def test_cli_reports_unreadable_cart(tmp_path, contents):
    storage = tmp_path / "data" / "cart.json"
    storage.parent.mkdir()
    storage.write_bytes(contents)
    result = run_cli(tmp_path, "add Хлеб 50", "exit")
    assert result.returncode == 1
    assert "Ошибка чтения корзины" in result.stdout
    assert storage.read_bytes() == contents


def test_cli_can_retry_after_write_error(tmp_path, monkeypatch, capsys):
    storage = tmp_path / "data" / "cart.json"
    monkeypatch.setattr(logic, "STORAGE_FILE", storage)
    monkeypatch.setattr(logic, "cart", [])

    def commands():
        storage.mkdir(parents=True)
        yield "add Хлеб 50"
        yield "list"
        storage.rmdir()
        yield "add Чай 75"
        yield "exit"

    inputs = commands()
    monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
    main.main()
    output = capsys.readouterr().out
    assert "Ошибка сохранения корзины" in output
    assert "Корзина пуста." in output
    assert "Чай (75 руб.) добавлено" in output
    assert logic.load_cart() == [{"name": "Чай", "price": 75}]


def test_product_input_errors_do_not_interrupt_cli(tmp_path):
    result = run_cli(tmp_path, "help", "product", "product abc", "list", "exit")
    assert result.returncode == 0
    assert "product <штрихкод>" in result.stdout
    assert "укажи один штрихкод" in result.stdout
    assert "штрихкод должен содержать" in result.stdout
    assert "Корзина пуста." in result.stdout


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        ("timeout", "истекло время ожидания Open Food Facts."),
        ("missing_name", "в ответе Open Food Facts нет названия товара."),
    ],
)
def test_product_cli_keeps_cart_after_lookup_error(
    tmp_path, monkeypatch, capsys, failure, message
):
    import httpx

    import products

    seed = run_cli(tmp_path, "add Хлеб 50", "add Чай 75", "exit")
    assert seed.returncode == 0, seed.stderr
    cart_file = tmp_path / "data" / "cart.json"
    original_cart = cart_file.read_bytes()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(logic, "cart", [])
    attempts = iter([True, False])

    def respond(request):
        if next(attempts):
            if failure == "timeout":
                raise httpx.ReadTimeout("test timeout", request=request)
            return httpx.Response(200, json={"product": {}})
        return httpx.Response(200, json={"product": {"product_name": "Молоко"}})

    def lookup(barcode):
        return products.lookup_product(barcode, transport=httpx.MockTransport(respond))

    monkeypatch.setattr(main, "lookup_product", lookup)
    commands = iter(["product 3017620422003", "product 3017620422003", "list", "exit"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(commands))
    main.main()

    output = capsys.readouterr().out
    assert f"Ошибка поиска товара: {message}" in output
    assert "Товар: Молоко" in output
    assert "Nutri-Score: нет данных" in output
    assert "1. Хлеб — 50 руб." in output
    assert "2. Чай — 75 руб." in output
    assert "Итого к оплате: 125 руб." in output
    assert "Пока!" in output
    assert cart_file.read_bytes() == original_cart

    reopened = run_cli(tmp_path, "list", "exit")
    assert reopened.returncode == 0, reopened.stderr
    assert "Итого к оплате: 125 руб." in reopened.stdout
    assert cart_file.read_bytes() == original_cart


def test_chat_commands_and_return(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    result = run_cli(
        tmp_path,
        "help",
        "chat лишнее",
        "add Хлеб 50",
        "chat",
        "",
        "/clear",
        "/ошибка",
        "Что купить?",
        "/exit",
        "list",
        "exit",
    )
    assert result.returncode == 0
    assert "Советы по покупкам" in result.stdout
    assert "не принимает аргументы" in result.stdout
    assert "История чата очищена." in result.stdout
    assert "доступны /clear и /exit" in result.stdout
    assert result.stdout.count("задайте LLM_BASE_URL") == 1
    assert "1. Хлеб — 50 руб." in result.stdout
