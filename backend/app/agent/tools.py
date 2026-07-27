import ast
import asyncio
import math
import operator
from collections.abc import Callable
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from langchain_core.tools import tool

from ..config import get_settings
from .deepseek_docs import DEEPSEEK_DOCS_SNAPSHOT_DATE, retrieve_deepseek_v4_docs
from .tool_results import (
    ToolResult,
    ToolSource,
    bounded_text,
    render_tool_result,
    safe_public_url,
)

MAX_QUERY_LENGTH = 240
MAX_LOCATION_LENGTH = 120
MAX_EXPRESSION_LENGTH = 200
MAX_AST_NODES = 32
MAX_ABSOLUTE_VALUE = 1e100
MAX_EXPONENT = 12

OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_SOURCE = ToolSource("Open-Meteo", "https://open-meteo.com/")

_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


async def _get_json_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, object],
    retry_payload: Callable[[object], bool] | None = None,
) -> object:
    for attempt in range(2):
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            if attempt == 0 and retry_payload is not None and retry_payload(payload):
                await asyncio.sleep(0.15)
                continue
            return payload
        except httpx.HTTPStatusError as exc:
            transient = exc.response.status_code == 429 or exc.response.status_code >= 500
            if attempt == 0 and transient:
                await asyncio.sleep(0.15)
                continue
            raise
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            if attempt == 0:
                await asyncio.sleep(0.15)
                continue
            raise
    raise RuntimeError("unreachable retry state")


def degraded_result(tool_name: str, message: str) -> ToolResult:
    return ToolResult(tool=tool_name, summary=message, degraded=True)


def _searxng_needs_warmup_retry(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    results = payload.get("results")
    unresponsive_engines = payload.get("unresponsive_engines")
    return (
        isinstance(results, list)
        and not results
        and isinstance(unresponsive_engines, list)
        and bool(unresponsive_engines)
    )


async def web_search_result(query: str) -> ToolResult:
    normalized = " ".join(query.split())
    if not normalized or len(normalized) > MAX_QUERY_LENGTH:
        return degraded_result("web_search", "The search query is empty or too long.")

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=settings.tool_timeout_seconds) as client:
            payload = await _get_json_with_retry(
                client,
                f"{settings.searxng_url.rstrip('/')}/search",
                params={"q": normalized, "format": "json", "safesearch": 1},
                retry_payload=_searxng_needs_warmup_retry,
            )
    except (httpx.HTTPError, ValueError, TypeError):
        return degraded_result("web_search", "Web search is temporarily unavailable.")

    lines: list[str] = []
    sources: list[ToolSource] = []
    results = payload.get("results", []) if isinstance(payload, dict) else []
    if not isinstance(results, list):
        results = []
    for item in results[:10]:
        if not isinstance(item, dict):
            continue
        url = safe_public_url(item.get("url"))
        if url is None:
            continue
        title = bounded_text(item.get("title"), 160) or "Search result"
        snippet = bounded_text(item.get("content"), 500)
        lines.append(f"- {title}: {snippet}" if snippet else f"- {title}")
        sources.append(ToolSource(title, url))
        if len(sources) >= 5:
            break

    if not sources:
        return degraded_result("web_search", "No safe public search results were found.")
    return ToolResult(
        tool="web_search",
        summary="\n".join(lines),
        sources=tuple(sources),
    )


async def weather_result(location: str) -> ToolResult:
    normalized = " ".join(location.split())
    if not normalized or len(normalized) > MAX_LOCATION_LENGTH:
        return degraded_result("get_weather", "The location is empty or too long.")

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=settings.tool_timeout_seconds) as client:
            geocoding_payload = await _get_json_with_retry(
                client,
                OPEN_METEO_GEOCODING_URL,
                params={"name": normalized, "count": 1, "language": "en", "format": "json"},
            )
            places = (
                geocoding_payload.get("results") if isinstance(geocoding_payload, dict) else []
            ) or []
            if not places:
                return degraded_result("get_weather", "No matching location was found.")
            place = places[0]
            latitude = float(place["latitude"])
            longitude = float(place["longitude"])
            forecast_payload = await _get_json_with_retry(
                client,
                OPEN_METEO_FORECAST_URL,
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                    "timezone": "auto",
                },
            )
            current = forecast_payload["current"]
    except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError, IndexError):
        return degraded_result("get_weather", "Weather data is temporarily unavailable.")

    place_name = bounded_text(place.get("name"), 100) or normalized
    country = bounded_text(place.get("country"), 100)
    label = f"{place_name}, {country}" if country else place_name
    summary = (
        f"{label}: temperature {current['temperature_2m']} C, "
        f"feels like {current['apparent_temperature']} C, "
        f"weather code {current['weather_code']}, "
        f"wind {current['wind_speed_10m']} km/h."
    )
    return ToolResult(tool="get_weather", summary=summary, sources=(OPEN_METEO_SOURCE,))


def _evaluate_expression(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate_expression(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Only numeric constants are allowed.")
        if not math.isfinite(float(node.value)) or abs(node.value) > MAX_ABSOLUTE_VALUE:
            raise ValueError("Numeric constant is outside the allowed range.")
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        result = _UNARY_OPERATORS[type(node.op)](_evaluate_expression(node.operand))
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate_expression(node.left)
        right = _evaluate_expression(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ValueError("Exponent is outside the allowed range.")
        result = _BINARY_OPERATORS[type(node.op)](left, right)
    else:
        raise ValueError("Expression contains an unsupported operation.")

    if isinstance(result, complex) or not math.isfinite(float(result)):
        raise ValueError("Result is not a finite real number.")
    if abs(result) > MAX_ABSOLUTE_VALUE:
        raise ValueError("Result is outside the allowed range.")
    return result


def calculate_result(expression: str) -> ToolResult:
    normalized = expression.strip()
    if not normalized or len(normalized) > MAX_EXPRESSION_LENGTH:
        return degraded_result("calculate", "The expression is empty or too long.")
    try:
        tree = ast.parse(normalized, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
            raise ValueError("Expression is too complex.")
        result = _evaluate_expression(tree)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return degraded_result("calculate", "The expression is not a safe finite calculation.")

    rendered = str(result) if isinstance(result, int) else format(result, ".15g")
    return ToolResult(tool="calculate", summary=f"{normalized} = {rendered}")


def current_time_result(timezone: str = "UTC") -> ToolResult:
    normalized = timezone.strip() or "UTC"
    if len(normalized) > 64:
        return degraded_result("get_current_time", "The timezone name is too long.")
    try:
        zone = ZoneInfo(normalized)
    except ZoneInfoNotFoundError:
        return degraded_result("get_current_time", "Use a valid IANA timezone name.")
    now = datetime.now(zone)
    return ToolResult(
        tool="get_current_time",
        summary=f"Current time in {normalized}: {now.isoformat(timespec='seconds')}",
    )


def deepseek_v4_docs_result(query: str) -> ToolResult:
    matches = retrieve_deepseek_v4_docs(query)
    if not matches:
        return degraded_result(
            "deepseek_v4_docs",
            "No matching topic was found in the bundled DeepSeek V4 documentation snapshot.",
        )

    sections = [
        f"Official DeepSeek V4 documentation snapshot: {DEEPSEEK_DOCS_SNAPSHOT_DATE}. "
        "Prices and service limits can change; use the linked official page as the final authority."
    ]
    sources: list[ToolSource] = []
    for match in matches:
        sections.append(f"[{match.title}]\n{match.content}")
        sources.append(ToolSource(match.title, match.url))
    return ToolResult(
        tool="deepseek_v4_docs",
        summary="\n\n".join(sections),
        sources=tuple(sources),
    )


@tool
async def web_search(
    query: Annotated[str, "A concise search query, at most 240 characters."],
) -> str:
    """Search the public web through the server's SearXNG instance."""
    return render_tool_result(await web_search_result(query))


@tool
async def get_weather(
    location: Annotated[str, "A city or place name, such as Beijing."],
) -> str:
    """Get current weather from the free Open-Meteo service."""
    return render_tool_result(await weather_result(location))


@tool
def calculate(
    expression: Annotated[str, "A finite arithmetic expression using numbers and operators."],
) -> str:
    """Evaluate a small arithmetic expression with a restricted parser."""
    return render_tool_result(calculate_result(expression))


@tool
def get_current_time(
    timezone: Annotated[str, "An IANA timezone such as Asia/Shanghai."] = "UTC",
) -> str:
    """Return the current time in an IANA timezone."""
    return render_tool_result(current_time_result(timezone))


@tool
def deepseek_v4_docs(
    query: Annotated[
        str,
        "A concise V4 question about models, pricing, thinking, tools, caching, or limits.",
    ],
) -> str:
    """Retrieve cited facts from the bundled official DeepSeek V4 documentation snapshot."""
    return render_tool_result(deepseek_v4_docs_result(query))


AGENT_TOOLS = [web_search, get_weather, calculate, get_current_time, deepseek_v4_docs]
