import asyncio
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.errors import (
    ExternalServiceError,
    ExternalServiceTimeoutError,
    ExternalServiceUnavailableError,
)


async def post_json(
    url: str,
    payload: dict[str, Any],
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 60,
) -> dict[str, Any]:
    def send() -> dict[str, Any]:
        request = Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode())
        except TimeoutError as exc:
            raise ExternalServiceTimeoutError(f"LLM request timed out: {url}") from exc
        except (HTTPError, URLError) as exc:
            raise ExternalServiceUnavailableError(f"LLM request failed: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExternalServiceError("LLM returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise ExternalServiceError("LLM returned an invalid response")
        return result

    return await asyncio.to_thread(send)
