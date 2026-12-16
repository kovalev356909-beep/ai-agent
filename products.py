from dataclasses import dataclass
from unicodedata import category

import httpx

PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product"
TIMEOUT = 5.0
USER_AGENT = "SamokatStudentLab/0.1 (https://github.com/kovalev356909-beep/ai-agent)"


class ProductLookupError(Exception):
    """Понятная пользователю ошибка поиска товара."""


@dataclass(frozen=True)
class Product:
    name: str
    nutri_score: str | None


def lookup_product(
    barcode: str, *, transport: httpx.BaseTransport | None = None
) -> Product:
    if len(barcode) not in (8, 12, 13, 14) or not (
        barcode.isascii() and barcode.isdecimal()
    ):
        raise ProductLookupError("штрихкод должен содержать 8, 12, 13 или 14 цифр.")

    try:
        with httpx.Client(
            timeout=TIMEOUT,
            verify=True,
            transport=transport,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            response = client.get(
                f"{PRODUCT_URL}/{barcode}",
                params={"fields": "product_name,nutriscore_grade"},
            )
        response.raise_for_status()
    except httpx.TimeoutException as error:
        raise ProductLookupError("истекло время ожидания Open Food Facts.") from error
    except httpx.RequestError as error:
        raise ProductLookupError(
            "сетевая ошибка при запросе Open Food Facts."
        ) from error
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status == 404:
            raise ProductLookupError("товар с таким штрихкодом не найден.") from error
        raise ProductLookupError(f"Open Food Facts вернул HTTP {status}.") from error

    try:
        payload = response.json()
    except ValueError as error:
        raise ProductLookupError("Open Food Facts вернул некорректный JSON.") from error

    if isinstance(payload, dict) and payload.get("status") == 0:
        raise ProductLookupError("товар с таким штрихкодом не найден.")
    product = payload.get("product") if isinstance(payload, dict) else None
    name = product.get("product_name") if isinstance(product, dict) else None
    if not isinstance(name, str) or not name.strip():
        raise ProductLookupError("в ответе Open Food Facts нет названия товара.")
    name = name.strip()
    # Название должно быть однострочным текстом, пригодным для вывода в UTF-8.
    if any(category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in name):
        raise ProductLookupError("Open Food Facts вернул непригодное название товара.")

    grade = product.get("nutriscore_grade")
    score = grade.upper() if isinstance(grade, str) else None
    if score not in ("A", "B", "C", "D", "E"):
        score = None
    return Product(name=name, nutri_score=score)
