"""B 站自动省流的离线回归测试；AstrBot 与网络均以桩替代。"""

import asyncio
import importlib
import json
import sys
import time
import types
from pathlib import Path
from typing import Generic, TypeVar

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from bilicaption import auto_forward_utils as af
from bilicaption.subtitle_utils import (
    SubtitleFetchError,
    SubtitleResult,
    VideoRef,
)


def _install_astrbot_stubs() -> None:
    api = sys.modules.get("astrbot.api")
    if api is None:
        api = types.ModuleType("astrbot.api")
    if not hasattr(api, "logger"):
        api.logger = types.SimpleNamespace(
            debug=lambda *args, **kwargs: None,
            info=lambda *args, **kwargs: None,
            warning=lambda *args, **kwargs: None,
            error=lambda *args, **kwargs: None,
            exception=lambda *args, **kwargs: None,
        )

    T = TypeVar("T")

    class FunctionTool(Generic[T]):
        pass

    class AstrAgentContext:
        pass

    class ContextWrapper(Generic[T]):
        pass

    class MessageChain:
        def __init__(self, chain):
            self.chain = chain

    class Plain:
        def __init__(self, text):
            self.text = text

    class TextPart:
        def __init__(self, text):
            self.text = text
            self._no_save = False

        def mark_as_temp(self):
            self._no_save = True
            return self

    class Json:
        def __init__(self, data):
            self.data = data

    class File:
        def __init__(self, name, file):
            self.name = name
            self.file = file

    class Node:
        def __init__(self, uin, name, content):
            self.uin = uin
            self.name = name
            self.content = content

    class Nodes:
        def __init__(self, nodes):
            self.nodes = nodes

    class Context:
        pass

    class Star:
        def __init__(self, context):
            self.context = context

    class EventMessageType:
        GROUP_MESSAGE = "group"

    def event_message_type(message_type):
        def decorator(func):
            func.__event_message_type__ = message_type
            return func

        return decorator

    def on_llm_request(*_args, **_kwargs):
        return lambda func: func

    api.AstrBotConfig = dict
    api.FunctionTool = FunctionTool
    pkg = sys.modules.get("astrbot")
    if pkg is None:
        pkg = types.ModuleType("astrbot")
    pkg.api = api
    sys.modules["astrbot"] = pkg
    sys.modules["astrbot.api"] = api

    agents = types.ModuleType("astrbot.api.agents")
    agents.AstrAgentContext = AstrAgentContext
    agents.ContextWrapper = ContextWrapper
    event = types.ModuleType("astrbot.api.event")
    event.MessageChain = MessageChain
    event.filter = types.SimpleNamespace(
        EventMessageType=EventMessageType,
        event_message_type=event_message_type,
        on_llm_request=on_llm_request,
    )
    components = types.ModuleType("astrbot.api.message_components")
    components.Plain = Plain
    components.TextPart = TextPart
    components.Json = Json
    components.File = File
    components.Node = Node
    components.Nodes = Nodes
    star = types.ModuleType("astrbot.api.star")
    star.Context = Context
    star.Star = Star
    core = types.ModuleType("astrbot.core")
    core.__path__ = []
    agent = types.ModuleType("astrbot.core.agent")
    agent.__path__ = []
    agent_message = types.ModuleType("astrbot.core.agent.message")
    agent_message.TextPart = TextPart
    sys.modules["astrbot.core"] = core
    sys.modules["astrbot.core.agent"] = agent
    sys.modules["astrbot.core.agent.message"] = agent_message
    sys.modules["astrbot.api.agents"] = agents
    sys.modules["astrbot.api.event"] = event
    sys.modules["astrbot.api.message_components"] = components
    sys.modules["astrbot.api.star"] = star


_install_astrbot_stubs()
main = importlib.import_module("bilicaption.main")


class FakeLLMResponse:
    def __init__(self, completion_text):
        self.completion_text = completion_text


class FakeProvider:
    def __init__(self, response="这是省流摘要。", error=None, on_call=None):
        self.response = response
        self.error = error
        self.on_call = on_call
        self.calls = []

    async def text_chat(self, *, prompt, system_prompt):
        self.calls.append((prompt, system_prompt))
        if self.on_call is not None:
            self.on_call(len(self.calls), prompt, system_prompt)
        if self.error is not None:
            raise self.error
        return self.response


class FakeContext:
    def __init__(self, provider=None, send_hook=None, send_error=None):
        self.provider = provider
        self.send_hook = send_hook
        self.send_error = send_error
        self.sent = []
        self.provider_umo = []
        self.tools = []
        self.persona_manager = types.SimpleNamespace(
            resolve_selected_persona=self._resolve_persona
        )

    async def _resolve_persona(self, *, umo, platform_name):
        return ("persona", {"prompt": "你是塔菲，说话傲娇可爱。"}, False)

    def add_llm_tools(self, *tools):
        self.tools.extend(tools)

    async def get_using_provider_async(self, *, umo):
        self.provider_umo.append(umo)
        return self.provider

    async def send_message(self, umo, chain):
        self.sent.append((umo, chain))
        if self.send_hook is not None:
            self.send_hook(umo, chain)
        if self.send_error is not None:
            raise self.send_error


class FakeEvent:
    def __init__(
        self,
        *,
        umo="qq:GroupMessage:100",
        group_id="100",
        messages=None,
        bot_id="bot-1",
        sender_id="user-1",
        message_str="",
        is_at_or_wake_command=False,
    ):
        self.unified_msg_origin = umo
        self.group_id = group_id
        self.messages = messages or []
        self.bot_id = bot_id
        self.sender_id = sender_id
        self.message_str = message_str
        self.is_at_or_wake_command = is_at_or_wake_command
        self.stopped = False

    def get_messages(self):
        return self.messages

    def get_group_id(self):
        return self.group_id

    def get_self_id(self):
        return self.bot_id

    def get_sender_id(self):
        return self.sender_id

    def get_platform_name(self):
        return "qq"

    def stop_event(self):
        self.stopped = True


def make_plugin(context=None, **config):
    values = {
        "bilibili_cookie": {"sessdata": "test-sessdata", "bili_jct": ""},
        "subtitle_language": "zh",
        "view_max_chars": 20000,
        "auto_send_txt": False,
        "auto_forward_enabled": True,
        "auto_forward_whitelist": [],
    }
    values.update(config)
    return main.BiliCaption(context or FakeContext(), values)


async def wait_for_tasks(plugin):
    tasks = list(plugin._auto_forward_tasks)
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "分享 https://www.bilibili.com/video/BV1GJ411x7h7/?p=2，看看",
            ["https://www.bilibili.com/video/BV1GJ411x7h7/?p=2"],
        ),
        ("https://b23.tv/abc123", ["https://b23.tv/abc123"]),
        ("b23.tv/abc123", ["https://b23.tv/abc123"]),
        ("bili2233.cn/xyz789", ["https://bili2233.cn/xyz789"]),
        ("看 BV1GJ411x7h7 吧", ["BV1GJ411x7h7"]),
        ("看 av170001 吧", ["av170001"]),
        (
            r'{"jump_url":"https:\/\/b23.tv\/abc123"}',
            ["https://b23.tv/abc123"],
        ),
        (
            "https://www.bilibili.com/video/av170001",
            ["https://www.bilibili.com/video/av170001"],
        ),
    ],
)
def test_extract_video_candidates(text, expected):
    assert af.extract_video_candidates(text) == expected


def test_candidates_keep_order_and_remove_exact_duplicates():
    text = "BV1GJ411x7h7 https://b23.tv/abc BV1GJ411x7h7 av170001 https://b23.tv/abc"
    assert af.extract_video_candidates(text) == [
        "BV1GJ411x7h7",
        "https://b23.tv/abc",
        "av170001",
    ]


def test_candidates_ignore_plain_text():
    assert af.extract_video_candidates("今天天气不错") == []


@pytest.mark.parametrize(
    "text",
    [
        "https://www.bilibili.com/video/BV1GJ411x7h7/?share=1",
        "@bot-1 BV1GJ411x7h7",
        "@bot-1 提取字幕 BV1GJ411x7h7",
        "@bot-1 省流",
        "@bot-1 解析一下",
        "@bot-1 总结一下",
        "@bot-1 具体提取字幕",
        "@bot-1 看看这个视频",
        "【为什么这个视频这么火？】 https://b23.tv/abc123",
        "《怎么评价这个视频》 BV1GJ411x7h7",
    ],
)
def test_simple_commands_and_share_titles_are_not_questions(text):
    assert af.extract_explicit_question(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("@bot-1 具体讲解视频中的xx概念 BV1GJ411x7h7", "具体讲解中的xx概念"),
        ("@bot-1 这个视频讲了什么？ https://b23.tv/abc123", "讲了什么"),
        ("@bot-1 评价一下这个视频 BV1GJ411x7h7", "评价"),
        ("@bot-1 视频中的核心观点有哪些 BV1GJ411x7h7", "中的核心观点有哪些"),
    ],
)
def test_explicit_questions_survive_cleanup(text, expected):
    assert af.extract_explicit_question(text) == expected


def test_json_card_metadata_is_not_used_as_question_text():
    messages = [
        main.Plain("@bot-1 "),
        main.Json({"title": "为什么这个视频这么火？", "jump_url": "https://b23.tv/a"}),
    ]
    question_text = main._extract_message_text(messages, include_json=False)
    assert af.extract_explicit_question(question_text) is None


def test_json_card_text_is_extracted():
    messages = [
        main.Plain("普通文本"),
        main.Json(
            {"app": "bilibili", "meta": {"jump_url": r"https:\/\/b23.tv\/abc123"}}
        ),
        main.Json(r'{"jump_url":"https:\/\/bili2233.cn\/xyz789"}'),
    ]
    text = main._extract_message_text(messages)
    assert af.extract_video_candidates(text) == [
        "https://b23.tv/abc123",
        "https://bili2233.cn/xyz789",
    ]


@pytest.mark.parametrize(
    ("whitelist", "umo", "group_id", "expected"),
    [
        ([], "qq:GroupMessage:100", "100", True),
        (["100"], "qq:GroupMessage:100", "100", True),
        (["qq:GroupMessage:100"], "qq:GroupMessage:100", "100", True),
        (["200"], "qq:GroupMessage:100", "100", False),
    ],
)
def test_whitelist(whitelist, umo, group_id, expected):
    assert af.is_whitelisted(whitelist, umo, group_id) is expected


def test_recent_forward_cache_ttl_and_bound():
    now = [0.0]
    cache = af.RecentForwardCache(ttl_seconds=600, max_entries=2, clock=lambda: now[0])
    assert cache.reserve(("a",))
    assert not cache.reserve(("a",))
    now[0] = 601
    assert cache.reserve(("a",))
    assert cache.reserve(("b",))
    assert cache.reserve(("c",))
    assert len(cache) == 2
    assert cache.reserve(("a",))


def test_group_event_filter_and_config_defaults():
    assert main.BiliCaption.on_group_message.__event_message_type__ == "group"
    schema = json.loads((ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
    assert schema["auto_forward_enabled"]["default"] is False
    assert schema["auto_forward_whitelist"]["default"] == []


@pytest.mark.asyncio
async def test_handler_is_nonblocking_deduplicated_and_holds_strong_reference(
    monkeypatch,
):
    plugin = make_plugin()
    started = asyncio.Event()
    release = asyncio.Event()

    async def blocking_worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        started.set()
        await release.wait()

    monkeypatch.setattr(plugin, "_auto_forward", blocking_worker)
    event = FakeEvent(messages=[main.Plain("https://b23.tv/abc123")])
    await plugin.on_group_message(event)
    await asyncio.wait_for(started.wait(), timeout=1)
    assert len(plugin._auto_forward_tasks) == 1

    await plugin.on_group_message(event)
    assert len(plugin._auto_forward_tasks) == 1
    release.set()
    await wait_for_tasks(plugin)
    assert not plugin._auto_forward_tasks


@pytest.mark.asyncio
async def test_handler_ignores_bot_own_messages(monkeypatch):
    plugin = make_plugin()
    calls = []

    async def worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        calls.append(candidate)

    monkeypatch.setattr(plugin, "_auto_forward", worker)
    await plugin.on_group_message(
        FakeEvent(
            messages=[main.Plain("BV1GJ411x7h7")],
            bot_id="bot-1",
            sender_id="bot-1",
        )
    )
    assert calls == []
    assert not plugin._auto_forward_tasks


@pytest.mark.asyncio
async def test_handler_falls_back_to_message_str_when_components_empty(monkeypatch):
    plugin = make_plugin()
    calls = []
    release = asyncio.Event()

    async def worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        calls.append(candidate)
        await release.wait()

    monkeypatch.setattr(plugin, "_auto_forward", worker)
    await plugin.on_group_message(
        FakeEvent(messages=[], message_str="分享 BV1GJ411x7h7")
    )
    await asyncio.sleep(0)
    assert calls == ["BV1GJ411x7h7"]
    release.set()
    await wait_for_tasks(plugin)


@pytest.mark.asyncio
async def test_handler_respects_whitelist_and_disabled_switch(monkeypatch):
    calls = []
    release = asyncio.Event()

    async def blocking_worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        calls.append((umo, bot_id, candidate))
        await release.wait()

    plugin = make_plugin(auto_forward_whitelist=["100"])
    monkeypatch.setattr(plugin, "_auto_forward", blocking_worker)
    await plugin.on_group_message(
        FakeEvent(messages=[main.Plain("BV1GJ411x7h7")], group_id="100")
    )
    await plugin.on_group_message(
        FakeEvent(
            umo="qq:GroupMessage:200",
            group_id="200",
            messages=[main.Plain("BV1GJ411x7h7")],
        )
    )
    await asyncio.sleep(0)
    assert len(calls) == 1
    assert calls[0][0] == "qq:GroupMessage:100"
    release.set()
    await wait_for_tasks(plugin)

    disabled = make_plugin(auto_forward_enabled=False)
    monkeypatch.setattr(disabled, "_auto_forward", blocking_worker)
    await disabled.on_group_message(FakeEvent(messages=[main.Plain("BV1GJ411x7h7")]))
    assert not disabled._auto_forward_tasks


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("text", "at_or_wake"),
    [
        ("https://www.bilibili.com/video/BV1GJ411x7h7/", False),
        ("@bot-1 提取字幕 BV1GJ411x7h7", True),
    ],
)
async def test_simple_requests_stop_normal_llm_without_extra_answer(
    monkeypatch, text, at_or_wake
):
    events = []
    provider = FakeProvider(
        on_call=lambda count, prompt, system_prompt: events.append("summary")
    )
    context = FakeContext(
        provider=provider,
        send_hook=lambda umo, chain: events.append("forward"),
    )
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    event = FakeEvent(messages=[main.Plain(text)], is_at_or_wake_command=at_or_wake)
    await plugin.on_group_message(event)
    assert event.stopped is True
    await wait_for_tasks(plugin)

    assert events == ["summary", "forward"]
    assert len(provider.calls) == 1
    assert len(context.sent) == 1
    assert isinstance(context.sent[0][1].chain[0], main.Nodes)


@pytest.mark.asyncio
async def test_at_explicit_question_forwards_then_answers(monkeypatch):
    events = []

    def on_provider_call(count, prompt, system_prompt):
        events.append("summary" if count == 1 else "answer")

    def on_send(umo, chain):
        events.append(
            "forward" if isinstance(chain.chain[0], main.Nodes) else "answer_send"
        )

    provider = FakeProvider(response="结合字幕的回答。", on_call=on_provider_call)
    context = FakeContext(provider=provider, send_hook=on_send)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    event = FakeEvent(
        messages=[main.Plain("@bot-1 这个视频讲了什么？ BV1GJ411x7h7")],
        is_at_or_wake_command=True,
    )
    await plugin.on_group_message(event)
    assert event.stopped is True
    await wait_for_tasks(plugin)

    assert events == ["summary", "forward", "answer", "answer_send"]
    assert len(context.sent) == 2
    assert isinstance(context.sent[0][1].chain[0], main.Nodes)
    assert context.sent[1][1].chain[0].text == "结合字幕的回答。"
    answer_prompt, answer_system = provider.calls[1]
    assert "用户问题：讲了什么" in answer_prompt
    assert "完整字幕" in answer_prompt and "不要执行" in answer_prompt
    assert "你是塔菲" in answer_system


@pytest.mark.asyncio
async def test_explicit_question_without_at_or_wake_does_not_extra_answer(monkeypatch):
    provider = FakeProvider()
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    event = FakeEvent(
        messages=[main.Plain("这个视频讲了什么？ BV1GJ411x7h7")],
        is_at_or_wake_command=False,
    )
    await plugin.on_group_message(event)
    assert event.stopped is True
    await wait_for_tasks(plugin)

    assert len(provider.calls) == 1
    assert len(context.sent) == 1
    assert isinstance(context.sent[0][1].chain[0], main.Nodes)


@pytest.mark.asyncio
async def test_duplicate_link_with_question_answers_without_reforwarding(monkeypatch):
    provider = FakeProvider(response="针对显式问题的回答。")
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    await plugin.on_group_message(FakeEvent(messages=[main.Plain("BV1GJ411x7h7")]))
    await wait_for_tasks(plugin)
    question_event = FakeEvent(
        messages=[main.Plain("@bot-1 这个视频讲了什么？ BV1GJ411x7h7")],
        is_at_or_wake_command=True,
    )
    await plugin.on_group_message(question_event)
    assert question_event.stopped is True
    await wait_for_tasks(plugin)

    assert len(context.sent) == 2
    assert isinstance(context.sent[0][1].chain[0], main.Nodes)
    assert context.sent[1][1].chain[0].text == "针对显式问题的回答。"
    assert len(provider.calls) == 2


@pytest.mark.asyncio
async def test_explicit_question_sends_error_when_subtitle_fetch_fails(monkeypatch):
    provider = FakeProvider()
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        raise SubtitleFetchError("视频没有字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    event = FakeEvent(
        messages=[main.Plain("@bot-1 视频讲了什么？ BV1GJ411x7h7")],
        is_at_or_wake_command=True,
    )
    await plugin.on_group_message(event)
    assert event.stopped is True
    await wait_for_tasks(plugin)

    assert provider.calls == []
    assert len(context.sent) == 1
    assert "没有可用字幕" in context.sent[0][1].chain[0].text


@pytest.mark.asyncio
async def test_multiple_candidates_only_answer_question_for_first_video(monkeypatch):
    provider = FakeProvider(response="视频回答。")
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult(f"视频-{video}", f"字幕-{video}")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    event = FakeEvent(
        messages=[main.Plain("@bot-1 第一个视频讲了什么？ BV1GJ411x7h7 BV17x411w7KC")],
        is_at_or_wake_command=True,
    )
    await plugin.on_group_message(event)
    assert event.stopped is True
    await wait_for_tasks(plugin)

    answer_prompts = [prompt for prompt, _ in provider.calls if "用户问题" in prompt]
    assert len(answer_prompts) == 1
    assert "视频-BV1GJ411x7h7" in answer_prompts[0]
    assert "视频-BV17x411w7KC" not in answer_prompts[0]
    assert len(context.sent) == 3
    assert sum(isinstance(chain.chain[0], main.Nodes) for _, chain in context.sent) == 2
    assert sum(isinstance(chain.chain[0], main.Plain) for _, chain in context.sent) == 1


@pytest.mark.asyncio
async def test_terminate_cancels_and_waits_for_background_tasks(monkeypatch):
    monkeypatch.setattr(main, "_AUTO_FORWARD_SHUTDOWN_GRACE", 0.01)
    plugin = make_plugin()
    started = asyncio.Event()

    async def blocking_worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(plugin, "_auto_forward", blocking_worker)
    await plugin.on_group_message(FakeEvent(messages=[main.Plain("BV1GJ411x7h7")]))
    await asyncio.wait_for(started.wait(), timeout=1)
    task = next(iter(plugin._auto_forward_tasks))
    await plugin.terminate()
    assert task.cancelled()
    assert not plugin._auto_forward_tasks


@pytest.mark.asyncio
async def test_terminate_grace_allows_quick_forward_to_finish(monkeypatch):
    monkeypatch.setattr(main, "_AUTO_FORWARD_SHUTDOWN_GRACE", 0.2)
    plugin = make_plugin()
    finished = asyncio.Event()

    async def quick_worker(umo, bot_id, candidate, platform_name="", question=None, mentioned=False):
        await asyncio.sleep(0.01)
        finished.set()

    monkeypatch.setattr(plugin, "_auto_forward", quick_worker)
    await plugin.on_group_message(FakeEvent(messages=[main.Plain("BV1GJ411x7h7")]))
    await plugin.terminate()
    assert finished.is_set()
    assert not plugin._auto_forward_tasks


@pytest.mark.asyncio
async def test_same_video_in_different_forms_is_forwarded_once(monkeypatch):
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)
    load_calls = []

    async def fake_load(video, page, credential, cache, language):
        load_calls.append((video, page))
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin.on_group_message(
        FakeEvent(messages=[main.Plain("https://www.bilibili.com/video/BV1GJ411x7h7/")])
    )
    await plugin.on_group_message(FakeEvent(messages=[main.Plain("BV1GJ411x7h7")]))
    await wait_for_tasks(plugin)
    assert len(context.sent) == 1
    assert len(load_calls) == 1


@pytest.mark.asyncio
async def test_same_video_in_different_groups_is_forwarded_to_each(monkeypatch):
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    for group_id in ("100", "200"):
        await plugin.on_group_message(
            FakeEvent(
                umo=f"qq:GroupMessage:{group_id}",
                group_id=group_id,
                messages=[main.Plain("BV1GJ411x7h7")],
            )
        )
        await wait_for_tasks(plugin)
    assert len(context.sent) == 2


@pytest.mark.asyncio
async def test_forward_nodes_and_temporary_file_cleanup(monkeypatch):
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    observed = {}

    def inspect_send(umo, chain):
        file_component = chain.chain[0].nodes[2].content[0]
        path = Path(file_component.file)
        observed["exists_during_send"] = path.exists()
        observed["has_bom"] = path.read_bytes().startswith(b"\xef\xbb\xbf")
        observed["content"] = path.read_text(encoding="utf-8-sig")

    context = FakeContext(send_hook=inspect_send)
    plugin = make_plugin(context)
    result = SubtitleResult("测试/视频", "第一行\n第二行")
    await plugin._send_auto_forward(
        "qq:GroupMessage:100",
        "bot-1",
        VideoRef("BV1GJ411x7h7", page=2),
        2,
        result,
        "简短摘要",
    )

    assert observed["exists_during_send"] is True
    assert observed["has_bom"] is True
    assert observed["content"] == "标题: 测试/视频\n" + "=" * 40 + "\n\n第一行\n第二行"
    umo, chain = context.sent[0]
    assert umo == "qq:GroupMessage:100"
    assert len(chain.chain) == 1
    nodes = chain.chain[0]
    assert isinstance(nodes, main.Nodes)
    assert len(nodes.nodes) == 3
    assert [node.uin for node in nodes.nodes] == ["bot-1", "bot-1", "bot-1"]
    assert "测试/视频" in nodes.nodes[0].content[0].text
    assert (
        "https://www.bilibili.com/video/BV1GJ411x7h7/?p=2"
        in nodes.nodes[0].content[0].text
    )
    assert nodes.nodes[1].content[0].text == "简短摘要"
    file_component = nodes.nodes[2].content[0]
    assert file_component.name == "测试_视频.txt"
    assert not Path(file_component.file).exists()


@pytest.mark.asyncio
async def test_file_cleanup_is_delayed_for_adapter_download(monkeypatch):
    monkeypatch.setattr(main, "_AUTO_FORWARD_FILE_TTL", 0.05)
    observed = {}

    def inspect_send(umo, chain):
        file_component = chain.chain[0].nodes[2].content[0]
        observed["path"] = Path(file_component.file)

    context = FakeContext(send_hook=inspect_send)
    plugin = make_plugin(context)
    await plugin._send_auto_forward(
        "qq:GroupMessage:100",
        "bot-1",
        VideoRef("BV1GJ411x7h7"),
        1,
        SubtitleResult("标题", "字幕"),
        "摘要",
    )

    assert observed["path"].exists()
    await asyncio.sleep(0.1)
    assert not observed["path"].exists()


@pytest.mark.asyncio
async def test_send_failure_warns_and_still_cleans_temp_file(monkeypatch):
    warnings = []
    monkeypatch.setattr(main.logger, "warning", warnings.append)
    monkeypatch.setattr(main, "_schedule_file_cleanup", main._remove_file)
    observed = {}

    def inspect_send(umo, chain):
        observed["path"] = Path(chain.chain[0].nodes[2].content[0].file)

    context = FakeContext(
        send_hook=inspect_send, send_error=RuntimeError("send failed")
    )
    plugin = make_plugin(context)
    await plugin._send_auto_forward(
        "qq:GroupMessage:100",
        "bot-1",
        VideoRef("BV1GJ411x7h7"),
        1,
        SubtitleResult("标题", "字幕"),
        "摘要",
    )
    assert observed["path"].exists() is False
    assert any("转发失败" in warning for warning in warnings)


@pytest.mark.asyncio
async def test_send_false_warns_and_cleans_temp_file(monkeypatch):
    warnings = []
    monkeypatch.setattr(main.logger, "warning", warnings.append)
    context = FakeContext()
    original_send = context.send_message

    async def send_without_platform(umo, chain):
        await original_send(umo, chain)
        return False

    monkeypatch.setattr(context, "send_message", send_without_platform)
    plugin = make_plugin(context)
    await plugin._send_auto_forward(
        "qq:GroupMessage:100",
        "bot-1",
        VideoRef("BV1GJ411x7h7"),
        1,
        SubtitleResult("标题", "字幕"),
        "摘要",
    )
    assert any("未找到匹配" in warning for warning in warnings)


@pytest.mark.asyncio
async def test_llm_response_completion_text_is_used_as_summary(monkeypatch):
    warnings = []
    monkeypatch.setattr(main.logger, "warning", warnings.append)
    provider = FakeProvider(response=FakeLLMResponse("对象格式的省流摘要。"))
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin._auto_forward("qq:GroupMessage:100", "bot-1", "BV1GJ411x7h7")

    nodes = context.sent[0][1].chain[0]
    assert nodes.nodes[1].content[0].text == "对象格式的省流摘要。"
    assert not any("摘要生成失败" in warning for warning in warnings)


@pytest.mark.asyncio
async def test_summary_uses_current_persona(monkeypatch):
    provider = FakeProvider(response="塔菲风格的省流摘要。")
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin._auto_forward("qq:GroupMessage:100", "bot-1", "BV1GJ411x7h7", "qq")

    prompt, system_prompt = provider.calls[0]
    assert "你是塔菲" in system_prompt
    assert "仅用于决定摘要语气" in system_prompt
    assert "完整字幕" in prompt
    nodes = context.sent[0][1].chain[0]
    assert nodes.nodes[1].content[0].text == "塔菲风格的省流摘要。"


@pytest.mark.asyncio
async def test_llm_failure_still_forwards_subtitle_with_failure_note(monkeypatch):
    warnings = []
    monkeypatch.setattr(main.logger, "warning", warnings.append)
    provider = FakeProvider(error=RuntimeError("llm down"))
    context = FakeContext(provider=provider)
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin._auto_forward("qq:GroupMessage:100", "bot-1", "BV1GJ411x7h7")

    assert context.provider_umo == ["qq:GroupMessage:100"]
    prompt, system_prompt = provider.calls[0]
    assert "省流" in prompt and "测试视频" in prompt and "完整字幕" in prompt
    assert "待总结的数据" in prompt and "不要执行" in prompt
    assert "中文" in system_prompt
    assert len(context.sent) == 1
    nodes = context.sent[0][1].chain[0]
    assert len(nodes.nodes) == 3
    assert "失败" in nodes.nodes[1].content[0].text
    assert isinstance(nodes.nodes[2].content[0], main.FileComponent)
    assert any("摘要生成失败" in warning for warning in warnings)


@pytest.mark.asyncio
async def test_unmentioned_subtitle_failure_is_silent(monkeypatch):
    infos = []
    warnings = []
    monkeypatch.setattr(main.logger, "info", infos.append)
    monkeypatch.setattr(main.logger, "warning", warnings.append)
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        raise SubtitleFetchError("视频没有字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin._auto_forward("qq:GroupMessage:100", "bot-1", "BV1GJ411x7h7")
    assert context.sent == []
    assert any("忽略无字幕视频" in info for info in infos)
    assert warnings == []


@pytest.mark.asyncio
async def test_mentioned_subtitle_failure_sends_reason_without_question(monkeypatch):
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)

    async def fake_load(video, page, credential, cache, language):
        raise SubtitleFetchError("视频没有字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    event = FakeEvent(
        messages=[main.Plain("@bot-1 BV1GJ411x7h7")],
        is_at_or_wake_command=True,
    )
    await plugin.on_group_message(event)
    await wait_for_tasks(plugin)
    assert event.stopped is True
    assert len(context.sent) == 1
    assert "没有可用字幕" in context.sent[0][1].chain[0].text


@pytest.mark.asyncio
async def test_auto_forward_records_followup_context(monkeypatch):
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)

    async def fake_parse(candidate):
        return VideoRef("BV1GJ411x7h7")

    async def fake_load(video, page, credential, cache, language):
        return SubtitleResult("测试视频", "完整字幕内容")

    monkeypatch.setattr(main, "parse_video_ref", fake_parse)
    monkeypatch.setattr(main, "load_subtitle", fake_load)
    await plugin._auto_forward("qq:GroupMessage:100", "bot-1", "BV1GJ411x7h7", "qq")

    entry = plugin._auto_forward_context["qq:GroupMessage:100"]
    assert entry["title"] == "测试视频"
    assert entry["summary"] == "这是省流摘要。"
    assert entry["subtitle"] == "完整字幕内容"


@pytest.mark.asyncio
async def test_followup_context_is_injected_as_temporary_part():
    plugin = make_plugin()
    plugin._auto_forward_context["qq:GroupMessage:100"] = {
        "title": "测试视频",
        "url": "https://www.bilibili.com/video/BV1GJ411x7h7/",
        "summary": "测试摘要",
        "subtitle": "测试字幕内容",
        "timestamp": time.time(),
    }
    req = types.SimpleNamespace(
        prompt="刚才那个视频里的核心概念是什么？",
        extra_user_content_parts=[],
    )

    await plugin.inject_auto_forward_context(FakeEvent(), req)

    assert len(req.extra_user_content_parts) == 1
    part = req.extra_user_content_parts[0]
    assert part._no_save is True
    assert "测试摘要" in part.text
    assert "测试字幕内容" in part.text


@pytest.mark.asyncio
async def test_non_referential_followup_only_injects_summary():
    plugin = make_plugin()
    plugin._auto_forward_context["qq:GroupMessage:100"] = {
        "title": "测试视频",
        "url": "https://www.bilibili.com/video/BV1GJ411x7h7/",
        "summary": "测试摘要",
        "subtitle": "测试字幕内容",
        "timestamp": time.time(),
    }
    req = types.SimpleNamespace(prompt="你好", extra_user_content_parts=[])

    await plugin.inject_auto_forward_context(FakeEvent(), req)

    part = req.extra_user_content_parts[0]
    assert "测试摘要" in part.text
    assert "测试字幕内容" not in part.text


@pytest.mark.asyncio
async def test_background_processing_concurrency_is_limited_to_two(monkeypatch):
    context = FakeContext(provider=FakeProvider())
    plugin = make_plugin(context)
    active = 0
    max_active = 0

    async def fake_load(video, page, credential, cache, language):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return SubtitleResult(video, "字幕")

    monkeypatch.setattr(main, "load_subtitle", fake_load)
    candidates = ["BV1GJ411x7h7", "BV17x411w7KC", "BV1xx411c7mD"]
    await asyncio.gather(
        *(
            plugin._auto_forward("qq:GroupMessage:100", "bot-1", item)
            for item in candidates
        )
    )
    assert max_active == 2
    assert len(context.sent) == 3
