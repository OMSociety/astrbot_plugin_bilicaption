"""B 站自动省流的纯逻辑：候选提取、白名单判断与有界去重。"""

import re
import time
from collections import OrderedDict
from collections.abc import Callable

from .subtitle_utils import AVID_PATTERN, B23_HOSTS, BVID_PATTERN

# 完整视频链接与短链候选。短链代码只含 URL 合法字符，遇到中文标点即停止。
_FULL_LINK_PATTERN = re.compile(
    r"https?://(?:[A-Za-z0-9-]+\.)*bilibili\.com/video/"
    r"[^\s\"'<>\\，。！？、）】」]+",
    re.IGNORECASE,
)
_SHORT_LINK_CANDIDATE_PATTERN = re.compile(
    r"(?<![\w.\-])(?:https?://)?("
    + "|".join(re.escape(host) for host in B23_HOSTS)
    + r")(/[^\s\"'<>\\，。！？、）】」]+)",
    re.IGNORECASE,
)
_TRAILING_LINK_CHARS = "，。,.!！?？)）」】\"'<>"
_URL_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s，。！？、）】\"'<>]+|"
    r"(?:b23\.tv|bili2233\.cn|b23\.wtf)/[^\s，。！？、）】\"'<>]+",
    re.IGNORECASE,
)
_MENTION_PATTERN = re.compile(r"@\S+")
_SHARE_TITLE_PATTERN = re.compile(r"【[^】]*】|《[^》]*》|\[[^\]]*\]")
_SIMPLE_COMMAND_PATTERN = re.compile(
    r"提取(?:一下)?字幕|字幕(?:文件|原文)?|省流|解析(?:一下)?|总结(?:一下)?|"
    r"这个视频|这个链接|视频|链接|帮忙|请|一下|来一个|来个|看看|看一下|给我|我要|我想"
)
_QUESTION_PATTERN = re.compile(
    r"[?？]|吗|呢|什么|怎么|为何|为什么|如何|怎样|哪些|哪个|谁|是否|能否|"
    r"讲讲|讲解|解释|评价|分析|评论|看法|观点|结论|主要内容|核心|价值|意义|"
    r"亮点|槽点|区别|比较"
)


def _clean_link(value: str) -> str:
    return value.rstrip(_TRAILING_LINK_CHARS)


def extract_video_candidates(text: str) -> list[str]:
    """按出现顺序提取完整链接、短链、BV 号和 av 号，并去除完全重复的候选。"""
    text = text or ""
    # Json.data 为 dict 时 json.dumps 会再次转义反斜杠，需反复还原转义斜杠。
    while "\\/" in text:
        text = text.replace("\\/", "/")
    found: list[tuple[int, str]] = []
    link_spans: list[tuple[int, int]] = []

    for match in _FULL_LINK_PATTERN.finditer(text):
        candidate = _clean_link(match.group(0))
        if candidate:
            found.append((match.start(), candidate))
            link_spans.append(match.span())

    for match in _SHORT_LINK_CANDIDATE_PATTERN.finditer(text):
        host = match.group(1).lower()
        path = _clean_link(match.group(2))
        if path:
            found.append((match.start(), f"https://{host}{path}"))
            link_spans.append(match.span())

    # 完整链接内部已包含 BV/av 号，不再把编号重复作为候选。
    for pattern in (BVID_PATTERN, AVID_PATTERN):
        for match in pattern.finditer(text):
            if any(start <= match.start() < end for start, end in link_spans):
                continue
            found.append((match.start(), match.group(0)))

    candidates: list[str] = []
    seen: set[str] = set()
    for _, candidate in sorted(found, key=lambda item: item[0]):
        if candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)
    return candidates


def extract_explicit_question(text: str) -> str | None:
    """清理链接、分享标题与简单指令后，提取仍然成立的显式问题。"""
    cleaned = _URL_PATTERN.sub(" ", text or "")
    cleaned = BVID_PATTERN.sub(" ", cleaned)
    cleaned = AVID_PATTERN.sub(" ", cleaned)
    cleaned = _MENTION_PATTERN.sub(" ", cleaned)
    cleaned = _SHARE_TITLE_PATTERN.sub(" ", cleaned)
    cleaned = _SIMPLE_COMMAND_PATTERN.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned or not _QUESTION_PATTERN.search(cleaned):
        return None
    question = cleaned.strip(" ,，。.!！?？、:：;；")
    return question or None


def is_whitelisted(whitelist: list[str], umo: str, group_id: str) -> bool:
    """空白名单允许所有群；否则群号或完整 unified_msg_origin 命中即可。"""
    return not whitelist or umo in whitelist or group_id in whitelist


class RecentForwardCache:
    """固定 TTL、容量有界的去重字典；过期条目在写入时清理。"""

    def __init__(
        self,
        ttl_seconds: float = 600.0,
        max_entries: int = 512,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._clock = clock
        self._items: OrderedDict[tuple, float] = OrderedDict()

    def __len__(self) -> int:
        return len(self._items)

    def reserve(self, key: tuple) -> bool:
        """记录一次处理；键已存在且未过期时返回 False。"""
        now = self._clock()
        expired = [
            item for item, expires_at in self._items.items() if expires_at <= now
        ]
        for item in expired:
            del self._items[item]
        if key in self._items:
            return False
        self._items[key] = now + self._ttl
        while len(self._items) > self._max:
            self._items.popitem(last=False)
        return True

    def clear(self) -> None:
        self._items.clear()
