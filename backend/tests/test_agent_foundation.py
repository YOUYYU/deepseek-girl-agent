from collections.abc import Iterable

import httpx
import pytest

from app.agent.llm import get_llm_for_user
from app.agent.prompt import SYSTEM_PROMPT
from app.agent.tool_results import ToolSource, deduplicate_sources, safe_public_url
from app.agent.tools import (
    calculate_result,
    current_time_result,
    weather_result,
    web_search_result,
)
from app.errors import APIError
from app.key_crypto import encrypt_api_key
from app.models import User


class FakeResponse:
    def __init__(self, payload: object, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("GET", "https://example.test")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("request failed", request=request, response=response)

    def json(self) -> object:
        return self.payload


class FakeClient:
    def __init__(self, responses: Iterable[FakeResponse]) -> None:
        self.responses = iter(responses)

    async def __aenter__(self) -> "FakeClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        del args

    async def get(self, url: str, **kwargs: object) -> FakeResponse:
        del url, kwargs
        return next(self.responses)


def test_prompt_and_safe_calculator_boundaries() -> None:
    assert 300 <= len(SYSTEM_PROMPT) <= 600
    assert "虚构" in SYSTEM_PROMPT
    assert calculate_result("2 + 3 * 4").summary.endswith("= 14")
    assert calculate_result("__import__('os').system('id')").degraded is True
    assert calculate_result("2 ** 99").degraded is True
    assert calculate_result("1 / 0").degraded is True


def test_public_source_validation_and_deduplication() -> None:
    assert safe_public_url("https://example.com/article") is not None
    assert safe_public_url("http://127.0.0.1/private") is None
    assert safe_public_url("http://10.0.0.8/private") is None
    assert safe_public_url("https://user:pass@example.com/private") is None

    sources = deduplicate_sources(
        (
            ToolSource("First", "https://example.com/article"),
            ToolSource("Duplicate", "https://example.com/article"),
            ToolSource("Private", "http://localhost/admin"),
        )
    )
    assert sources == (ToolSource("First", "https://example.com/article"),)


@pytest.mark.asyncio
async def test_search_sanitizes_and_deduplicates_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = FakeResponse(
        {
            "results": [
                {
                    "title": "Public result",
                    "content": "Useful public information",
                    "url": "https://example.com/news",
                },
                {
                    "title": "Duplicate",
                    "content": "Repeated URL",
                    "url": "https://example.com/news",
                },
                {
                    "title": "Private",
                    "content": "Must be rejected",
                    "url": "http://192.168.1.1/admin",
                },
            ]
        }
    )
    monkeypatch.setattr(
        "app.agent.tools.httpx.AsyncClient",
        lambda **kwargs: FakeClient([response]),
    )

    result = await web_search_result("test query")
    assert result.degraded is False
    assert len(result.as_dict()["sources"]) == 1  # type: ignore[arg-type]
    assert "Useful public information" in result.summary


@pytest.mark.asyncio
async def test_weather_and_time_results_are_structured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    geocoding = FakeResponse(
        {"results": [{"name": "Beijing", "country": "China", "latitude": 39.9, "longitude": 116.4}]}
    )
    forecast = FakeResponse(
        {
            "current": {
                "temperature_2m": 25.5,
                "apparent_temperature": 26.0,
                "weather_code": 1,
                "wind_speed_10m": 8.2,
            }
        }
    )
    monkeypatch.setattr(
        "app.agent.tools.httpx.AsyncClient",
        lambda **kwargs: FakeClient([geocoding, forecast]),
    )

    weather = await weather_result("Beijing")
    assert weather.degraded is False
    assert "25.5 C" in weather.summary
    assert weather.sources[0].url == "https://open-meteo.com/"
    assert current_time_result("Asia/Shanghai").degraded is False
    assert current_time_result("Not/A-Timezone").degraded is True


def test_llm_factory_requires_key_and_server_catalog_model() -> None:
    user = User(username="agent_user", hashed_password="unused", deepseek_model="deepseek-chat")
    with pytest.raises(APIError) as missing_key:
        get_llm_for_user(user)
    assert missing_key.value.code == "API_KEY_REQUIRED"

    user.encrypted_api_key = encrypt_api_key("test-user-owned-key")
    user.deepseek_model = "arbitrary-model"
    with pytest.raises(APIError) as invalid_model:
        get_llm_for_user(user)
    assert invalid_model.value.code == "MODEL_NOT_ALLOWED"

    user.deepseek_model = "deepseek-chat"
    llm = get_llm_for_user(user)
    assert llm.model_name == "deepseek-chat"
    assert llm.streaming is True
    assert llm.openai_api_key.get_secret_value() == "test-user-owned-key"
