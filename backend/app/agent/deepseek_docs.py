import re
import unicodedata
from dataclasses import dataclass

DEEPSEEK_DOCS_SNAPSHOT_DATE = "2026-07-27"
MAX_DOC_QUERY_LENGTH = 240


@dataclass(frozen=True, slots=True)
class DeepSeekDocChunk:
    title: str
    url: str
    keywords: tuple[str, ...]
    content: str


DEEPSEEK_V4_DOCS = (
    DeepSeekDocChunk(
        title="DeepSeek V4 Models & Pricing",
        url="https://api-docs.deepseek.com/quick_start/pricing/",
        keywords=(
            "deepseek v4",
            "v4",
            "flash",
            "pro",
            "模型",
            "价格",
            "费用",
            "上下文",
            "输出",
            "并发",
            "冷知识",
            "model",
            "pricing",
            "context",
            "output",
            "concurrency",
        ),
        content=(
            "DeepSeek V4 提供 deepseek-v4-flash 与 deepseek-v4-pro。两者上下文长度均为 "
            "1M tokens，最大输出均为 384K tokens，支持 JSON Output 与 Tool Calls，"
            "默认使用思考模式。"
            "OpenAI 格式 Base URL 是 https://api.deepseek.com，Anthropic 格式 Base URL 是 "
            "https://api.deepseek.com/anthropic。Flash/Pro 并发限制分别为 2500/500。按 2026-07-27 "
            "页面价格，Flash 的缓存命中输入、未命中输入、输出每百万 tokens 分别为 $0.0028、$0.14、"
            "$0.28；Pro 分别为 $0.003625、$0.435、$0.87。deepseek-chat 与 deepseek-reasoner "
            "已在 2026-07-24 15:59 UTC 弃用，并分别兼容映射到 Flash 的非思考/思考模式。"
            "价格可能调整。"
        ),
    ),
    DeepSeekDocChunk(
        title="DeepSeek V4 Thinking Mode",
        url="https://api-docs.deepseek.com/guides/thinking_mode",
        keywords=(
            "思考",
            "推理",
            "reasoning",
            "thinking",
            "reasoning_effort",
            "reasoning_content",
            "temperature",
            "top_p",
        ),
        content=(
            "思考模式默认 enabled，普通请求的默认 reasoning_effort 为 high，"
            "部分复杂 Agent 请求会自动使用 max。OpenAI SDK 通过 extra_body 中的 thinking.type "
            "切换 enabled/disabled；reasoning_effort "
            "支持 high/max（兼容输入 low/medium 会映射为 high，xhigh 会映射为 max）。思考模式下 "
            "temperature、top_p、presence_penalty、frequency_penalty 不生效。"
            "发生工具调用时，后续请求必须"
            "完整回传该轮 reasoning_content，否则 API 可能返回 400。"
        ),
    ),
    DeepSeekDocChunk(
        title="DeepSeek V4 Tool Calls",
        url="https://api-docs.deepseek.com/guides/tool_calls",
        keywords=(
            "工具",
            "函数调用",
            "tool call",
            "tool calls",
            "function calling",
            "strict",
            "schema",
            "beta",
        ),
        content=(
            "模型只生成工具调用请求，工具仍由应用执行，再把结果作为 tool 消息回传。"
            "Strict 模式属于 Beta，需使用 https://api.deepseek.com/beta；"
            "对象 schema 的所有 properties 都必须列入 required，"
            "且 additionalProperties 必须为 false。"
            "思考模式的工具链还必须保留并回传 reasoning_content。"
        ),
    ),
    DeepSeekDocChunk(
        title="DeepSeek V4 Context Caching",
        url="https://api-docs.deepseek.com/guides/kv_cache",
        keywords=(
            "缓存",
            "上下文缓存",
            "kv cache",
            "cache hit",
            "cache miss",
            "prompt_cache",
            "前缀",
        ),
        content=(
            "磁盘上下文缓存默认开启，只有完整匹配的缓存前缀单元才会命中。响应 usage 中可通过 "
            "prompt_cache_hit_tokens 与 prompt_cache_miss_tokens 查看命中和未命中的输入 tokens。"
            "缓存是 "
            "best-effort，通常会在数小时到数天后自动清理，不能当作持久存储。"
        ),
    ),
    DeepSeekDocChunk(
        title="DeepSeek V4 Rate Limit & Isolation",
        url="https://api-docs.deepseek.com/quick_start/rate_limit",
        keywords=(
            "限流",
            "并发",
            "429",
            "rate limit",
            "isolation",
            "user_id",
            "keep-alive",
            "超时",
        ),
        content=(
            "Flash 与 Pro 的并发限制分别为 2500 与 500，超限返回 HTTP 429。"
            "user_id 可用于隔离内容安全、KV Cache 和调度。SSE 流会发送 ': keep-alive' 保活；"
            "请求若在 10 分钟内仍未开始推理会断开。"
        ),
    ),
)


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _query_terms(query: str) -> set[str]:
    normalized = _normalize(query)
    latin = set(re.findall(r"[a-z0-9][a-z0-9._/-]*", normalized))
    chinese = re.findall(r"[\u4e00-\u9fff]{2,}", normalized)
    return latin | set(chinese)


def _score_chunk(query: str, terms: set[str], chunk: DeepSeekDocChunk) -> int:
    normalized_query = _normalize(query)
    searchable = _normalize(f"{chunk.title} {chunk.content}")
    score = 0
    for keyword in chunk.keywords:
        normalized_keyword = _normalize(keyword)
        if normalized_keyword in normalized_query:
            score += 12 + min(len(normalized_keyword), 12)
    for term in terms:
        if len(term) >= 2 and term in searchable:
            score += 2
    return score


def retrieve_deepseek_v4_docs(
    query: str,
    *,
    limit: int = 3,
) -> tuple[DeepSeekDocChunk, ...]:
    normalized = _normalize(query)
    if not normalized or len(normalized) > MAX_DOC_QUERY_LENGTH:
        return ()
    terms = _query_terms(normalized)
    ranked = sorted(
        (
            (_score_chunk(normalized, terms, chunk), index, chunk)
            for index, chunk in enumerate(DEEPSEEK_V4_DOCS)
        ),
        key=lambda item: (-item[0], item[1]),
    )
    return tuple(chunk for score, _, chunk in ranked[: max(1, min(limit, 3))] if score > 0)
