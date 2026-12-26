import os
import tempfile

import aiofiles
from astrbot.api import AstrBotConfig, FunctionTool, logger
from astrbot.api.agents import AstrAgentContext, ContextWrapper
from astrbot.api.event import MessageChain
from astrbot.api.message_components import File as FileComponent
from astrbot.api.star import Context, Star
from bilibili_api import Credential
from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from .subtitle_utils import (
    SubtitleCache,
    SubtitleFetchError,
    _sanitize_filename,
    load_subtitle,
    render_view,
)

_VIDEO_PARAM = {
    "type": "string",
    "description": "B 站视频的 BV 号、av 号、完整链接、b23.tv 短链或包含它们的分享文本",
}
_PAGE_PARAM = {
    "type": "integer",
    "description": "分 P 号，从 1 开始计数；仅当用户明确提到分 P 时才传。",
}

# 字幕正文进入模型上下文的硬上限：整篇长字幕一次性灌进上下文会挤爆 token。
# 只裁剪返回给模型的正文，落盘的 txt 文件仍是完整字幕。
_CAPTION_MAX_CHARS = 20000


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class _BiliToolBase(FunctionTool[AstrAgentContext]):
    """B 站字幕工具公共基类：登录凭据、缓存与参数归一。"""

    name: str = ""
    description: str = ""
    parameters: dict = Field(default_factory=dict)

    credential: Credential | None = None
    language: str = "zh"
    cache: SubtitleCache = Field(default_factory=SubtitleCache)

    @staticmethod
    def _int_arg(kwargs: dict, key: str) -> int | None:
        raw = kwargs.get(key)
        if raw is None:
            return None
        try:
            return int(raw)
        except (TypeError, ValueError) as e:
            raise SubtitleFetchError(f"{key} 必须是整数。") from e


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class BiliViewTool(_BiliToolBase):
    name: str = "bili_view"
    description: str = (
        "读取哔哩哔哩视频的字幕，用于理解、总结、评价或回答关于视频内容的问题。"
        "支持 BV 号、av 号、完整视频链接、b23.tv / bili2233.cn 短链以及分享文本。"
        "字幕过长时只返回开头与结尾，并在结果里给出 offset，用它继续读取中间部分。"
        "需要字幕原文时请用 bili_caption。"
    )
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "video": _VIDEO_PARAM,
                "page": _PAGE_PARAM,
                "offset": {
                    "type": "integer",
                    "description": "从该字符位置起继续读取；仅在上次结果提示可继续读取时传。",
                },
            },
            "required": ["video"],
        }
    )
    max_chars: int = 20000

    async def call(self, context: ContextWrapper[AstrAgentContext], **kwargs) -> str:
        try:
            page = self._int_arg(kwargs, "page")
            offset = self._int_arg(kwargs, "offset")
            result = await load_subtitle(
                kwargs.get("video") or "",
                page,
                self.credential,
                self.cache,
                self.language,
            )
            return render_view(result.title, result.text, self.max_chars, offset)
        except SubtitleFetchError as e:
            return str(e)


@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class BiliCaptionTool(_BiliToolBase):
    name: str = "bili_caption"
    description: str = "获取哔哩哔哩视频的字幕原文，以纯文本形式返回。"
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {"video": _VIDEO_PARAM, "page": _PAGE_PARAM},
            "required": ["video"],
        }
    )
    auto_send_txt: bool = False

    def __post_init__(self) -> None:
        if self.auto_send_txt:
            self.description += "同时向当前会话发送完整的 TXT 字幕文件。"
        self.description += "理解、总结或评价视频内容请用 bili_view。"

    async def _send_txt_file(
        self,
        context: ContextWrapper[AstrAgentContext],
        title: str,
        content: str,
    ) -> bool:
        """仅确认 AstrBot 已将文件交给平台处理，不代表对方已收到。"""
        filename = f"{_sanitize_filename(title)}.txt"
        try:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                filepath = os.path.join(folder, filename)
                async with aiofiles.open(filepath, "w", encoding="utf-8") as f:
                    await f.write(f"标题: {title}\n{'=' * 40}\n\n{content}")
                agent_ctx = context.context
                return await agent_ctx.context.send_message(
                    agent_ctx.event.unified_msg_origin,
                    MessageChain([FileComponent(name=filename, file=filepath)]),
                )
        except Exception as e:  # noqa: BLE001 - 发送失败时仍返回字幕正文
            logger.error(f"发送字幕文件失败: {type(e).__name__}")
            return False

    async def call(self, context: ContextWrapper[AstrAgentContext], **kwargs) -> str:
        try:
            page = self._int_arg(kwargs, "page")
            result = await load_subtitle(
                kwargs.get("video") or "",
                page,
                self.credential,
                self.cache,
                self.language,
            )
        except SubtitleFetchError as e:
            return str(e)
        header = f"[字幕] {result.title}"
        if self.auto_send_txt:
            sent = await self._send_txt_file(context, result.title, result.text)
            header += (
                "\nTXT 字幕文件已提交发送。" if sent else "\nTXT 字幕文件发送失败。"
            )
        text = result.text
        if len(text) > _CAPTION_MAX_CHARS:
            text = (
                f"{text[:_CAPTION_MAX_CHARS]}\n\n"
                f"（字幕共 {len(result.text)} 字符，已截断）"
            )
        return f"{header}\n\n{text}"


class BiliCaption(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        cookie = config.get("bilibili_cookie", {})
        sessdata = cookie.get("sessdata", "")
        bili_jct = cookie.get("bili_jct", "")
        credential = (
            Credential(sessdata=sessdata, bili_jct=bili_jct) if sessdata else None
        )
        if credential is None:
            logger.warning("BiliCaption: SESSDATA 未配置，无法读取 B 站字幕。")

        language = str(config.get("subtitle_language", "zh") or "zh")
        # 两个工具共用同一份缓存
        cache = SubtitleCache()
        self.context.add_llm_tools(
            BiliViewTool(
                credential=credential,
                language=language,
                cache=cache,
                max_chars=config.get("view_max_chars", 20000),
            ),
            BiliCaptionTool(
                credential=credential,
                language=language,
                cache=cache,
                auto_send_txt=config.get("auto_send_txt", False),
            ),
        )
