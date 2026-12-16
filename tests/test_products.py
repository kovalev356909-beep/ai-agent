import httpx
import pytest

from products import Product, ProductLookupError, lookup_product

BARCODE = "3017620422003"


def test_lookup_sends_https_get_and_parses_product():
    def respond(request):
        assert request.method == "GET"
        assert request.url.scheme == "https"
        assert request.url.host == "world.openfoodfacts.org"
        assert request.url.path == f"/api/v2/product/{BARCODE}"
        assert dict(request.url.params) == {"fields": "product_name,nutriscore_grade"}
        assert request.headers["User-Agent"].startswith("SamokatStudentLab/")
        assert request.extensions["timeout"]["read"] == 5.0
        return httpx.Response(
            200,
            json={"product": {"product_name": " Nutella ", "nutriscore_grade": "e"}},
        )

    product = lookup_product(BARCODE, transport=httpx.MockTransport(respond))
    assert product == Product("Nutella", "E")


@pytest.mark.parametrize("barcode", ["12345", "１２３４５６７８", "1234abcd"])
def test_invalid_barcode_never_uses_transport(barcode):
    def unexpected_request(request):
        pytest.fail("Некорректный ввод не должен приводить к запросу")

    with pytest.raises(ProductLookupError, match="штрихкод"):
        lookup_product(barcode, transport=httpx.MockTransport(unexpected_request))


@pytest.mark.parametrize(
    ("failure", "message"),
    [(httpx.ReadTimeout, "время ожидания"), (httpx.ConnectError, "сетевая ошибка")],
)
def test_transport_errors(failure, message):
    def respond(request):
        raise failure("test", request=request)

    with pytest.raises(ProductLookupError, match=message):
        lookup_product(BARCODE, transport=httpx.MockTransport(respond))


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        (503, b"<html>", "HTTP 503"),
        (404, b"<html>", "не найден"),
        (200, b"invalid JSON", "некорректный JSON"),
        (200, b'{"status":0}', "не найден"),
        (200, b'{"product":{"nutriscore_grade":"e"}}', "нет названия"),
        (200, b"[]", "нет названия"),
    ],
)
def test_unsuccessful_responses(status, body, message):
    def respond(request):
        return httpx.Response(status, content=body)

    with pytest.raises(ProductLookupError, match=message):
        lookup_product(BARCODE, transport=httpx.MockTransport(respond))


def test_optional_grade_may_be_unavailable():
    def respond(request):
        return httpx.Response(200, json={"product": {"product_name": " Хлеб ржаной "}})

    assert lookup_product(BARCODE, transport=httpx.MockTransport(respond)) == Product(
        "Хлеб ржаной", None
    )


@pytest.mark.parametrize("name", [None, 42, "  "])
def test_product_name_requires_non_empty_text(name):
    def respond(request):
        return httpx.Response(200, json={"product": {"product_name": name}})

    with pytest.raises(ProductLookupError, match="нет названия"):
        lookup_product(BARCODE, transport=httpx.MockTransport(respond))


def test_product_name_must_fit_on_one_line():
    def respond(request):
        return httpx.Response(200, json={"product": {"product_name": "Хлеб\nржаной"}})

    with pytest.raises(ProductLookupError, match="непригодное название"):
        lookup_product(BARCODE, transport=httpx.MockTransport(respond))
