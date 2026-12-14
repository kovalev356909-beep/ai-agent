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


def test_product_cli_shows_result_and_recovers_after_timeout(
    tmp_path, monkeypatch, capsys
):
    import httpx

    import products

    monkeypatch.chdir(tmp_path)
    attempts = iter([True, False])

    def respond(request):
        if next(attempts):
            raise httpx.ReadTimeout("test timeout", request=request)
        return httpx.Response(200, json={"product": {"product_name": "Хлеб"}})

    def lookup(barcode):
        return products.lookup_product(barcode, transport=httpx.MockTransport(respond))

    monkeypatch.setattr(main, "lookup_product", lookup)
    commands = iter(["product 3017620422003", "product 3017620422003", "list", "exit"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(commands))
    main.main()

    output = capsys.readouterr().out
    assert "истекло время ожидания" in output
    assert "Товар: Хлеб" in output
    assert "Nutri-Score: нет данных" in output
    assert "Корзина пуста." in output
    assert not (tmp_path / "data" / "cart.json").exists()
