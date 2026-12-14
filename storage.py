import json
from pathlib import Path
from tempfile import NamedTemporaryFile


class StorageError(Exception):
    pass


def valid_name(name: object) -> bool:
    if not isinstance(name, str) or not name.strip():
        return False
    try:
        # JSON допускает одиночный суррогат, который нельзя записать в UTF-8.
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def load_cart(path: Path) -> list:
    try:
        with path.open(encoding="utf-8") as file:
            items = json.load(file)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise StorageError(f"Не удалось прочитать корзину: {path}") from error

    if not isinstance(items, list) or not all(
        isinstance(item, dict)
        and valid_name(item.get("name"))
        and type(item.get("price")) is int
        and item["price"] >= 0
        for item in items
    ):
        raise StorageError(f"Неверный формат корзины: {path}")
    return items


def save_cart(path: Path, items: list) -> None:
    temporary_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary_path = Path(file.name)
            json.dump(items, file, ensure_ascii=False, indent=4)
        temporary_path.replace(path)
    except (OSError, ValueError) as error:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise StorageError(
                    f"Не удалось удалить временный файл: {temporary_path}"
                ) from cleanup_error
        raise StorageError(f"Не удалось сохранить корзину: {path}") from error
