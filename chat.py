import os
from unicodedata import category

import httpx

SYSTEM_PROMPT = (
    "Ты помощник по покупке продуктов. Предлагай товары и объясняй выбор по-русски. "
    "Ты не видишь корзину и не можешь оформить заказ."
)
TIMEOUT = 15.0


class ChatError(Exception):
    """Ошибка, которую можно показать пользователю."""


def request_reply(messages, *, transport=None):
    base, model, key = (
        os.getenv(name, "").strip()
        for name in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY")
    )
    if not all((base, model, key)):
        raise ChatError("задайте LLM_BASE_URL, LLM_MODEL и LLM_API_KEY.")
    try:
        url = httpx.URL(base)
        local = url.scheme == "http" and url.host in {"127.0.0.1", "::1", "localhost"}
        if (
            not url.host
            or (url.scheme != "https" and not local)
            or url.userinfo
            or url.query
            or url.fragment
        ):
            raise ValueError
        if not key.isascii() or not key.isprintable() or " " in key:
            raise ValueError
        with httpx.Client(timeout=TIMEOUT, transport=transport) as client:
            response = client.post(
                base.rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + key},
                json={"model": model, "messages": messages},
            )
            response.raise_for_status()
    except (httpx.InvalidURL, ValueError) as error:
        raise ChatError("проверьте настройки подключения и текст запроса.") from error
    except httpx.TimeoutException as error:
        raise ChatError("истекло время ожидания ответа.") from error
    except httpx.HTTPStatusError as error:
        raise ChatError(f"сервис вернул HTTP {error.response.status_code}.") from error
    except httpx.RequestError as error:
        raise ChatError("ошибка сети при обращении к модели.") from error
    try:
        reply = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, RecursionError) as error:
        raise ChatError("сервис вернул некорректный ответ.") from error
    if (
        not isinstance(reply, str)
        or not reply.strip()
        or any(category(c) in {"Cc", "Cs"} and c not in "\n\t\r" for c in reply)
    ):
        raise ChatError("ответ модели не содержит пригодного текста.")
    return reply.strip()


class ChatSession:
    def __init__(self):
        self.history = []

    def clear(self):
        self.history.clear()

    def ask(self, prompt, *, transport=None):
        user = {"role": "user", "content": prompt}
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *self.history, user]
        reply = request_reply(messages, transport=transport)
        self.history.extend([user, {"role": "assistant", "content": reply}])
        return reply
