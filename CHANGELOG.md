# Changelog

本项目的更改记录在此文件。

All notable changes to this project are documented in this file.

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.4.0] - 2026-12-26

### 修复

- 如果 AI 字幕地址中的视频或分 P 编号不符，或当前分 P 结束 5 秒后仍有字幕，插件会重新获取字幕轨，最多重试 3 次。未通过校验的字幕不会返回或缓存。
- 关闭 `auto_send_txt` 时，工具只提供字幕文本，不再向模型描述文件发送功能。开启时，`bili_caption` 区分文件已提交发送与发送失败，失败时仍返回字幕正文。

### Fixed

- If an AI subtitle URL identifies a different video or part, or a cue ends more than 5 seconds after the part ends, the plugin requests fresh tracks up to 3 more times. It never returns or caches a rejected track.
- With `auto_send_txt` off, the tools return text without advertising file delivery to the model. With it on, `bili_caption` reports whether the file was submitted for sending and still returns the subtitle text if sending fails.

## [1.3.0] - 2026-12-02

### 变更

- 框架基线抬到 AstrBot 4.30.0：`metadata.yaml` 新增 `astrbot_version: ">=4.30.0"`、`category: media` 与 `short_desc`。
- 插件导入改用 `astrbot.api` 公开面：`FunctionTool` 取自 `astrbot.api`，`ContextWrapper` / `AstrAgentContext` 取自 `astrbot.api.agents`，`File` / `Plain` 取自 `astrbot.api.message_components`。
- 插件显示名改为「B站字幕提取」。
- `bili_caption` 返回给模型的字幕正文超过 20000 字符时截断并标注总长，避免长字幕挤爆上下文；落盘的 txt 文件仍是完整字幕。
- 字幕缓存参数改为内置常量：有效期 3600 秒、最多 64 条，超出时淘汰最久未使用的条目；配置面板不再暴露 `cache_ttl_seconds` 与 `cache_max_entries`，已有配置文件里的这两项被忽略。
- WebUI 配置中将 `bilibili_cookie.sessdata` 与 `bilibili_cookie.bili_jct` 标记为密钥。

### Changed

- Framework baseline raised to AstrBot 4.30.0: `metadata.yaml` gains `astrbot_version: ">=4.30.0"`, `category: media`, and `short_desc`.
- Plugin imports now use the public `astrbot.api` surface: `FunctionTool` from `astrbot.api`, `ContextWrapper` / `AstrAgentContext` from `astrbot.api.agents`, and `File` / `Plain` from `astrbot.api.message_components`.
- Plugin display name is now "Bilibili Subtitle Extractor".
- `bili_caption` truncates the subtitle body returned to the model at 20000 characters and reports the total length, so a long subtitle cannot flood the context; the txt file still holds the complete subtitles.
- Subtitle cache parameters are now built-in constants: 3600-second TTL and at most 64 entries, evicting the least recently used one; `cache_ttl_seconds` and `cache_max_entries` are no longer part of the config panel, and both keys are ignored in existing config files.
- Options `bilibili_cookie.sessdata` and `bilibili_cookie.bili_jct` are marked as secrets in the WebUI.

## [1.2.0] - 2026-11-24

### 新增

- 字幕择优：同一视频有多条字幕时，语言匹配的人工字幕优先于语言匹配的 AI 字幕，其次才是其它语言的字幕；默认偏好中文。
- 新增配置项 `subtitle_language`，指定优先选用的字幕语言（如 `zh`、`en`、`ja`）。
- 工具 `bili_view`：读取字幕用于理解、总结、评价视频；默认返回上限 20000 字，超限时保留开头 60% 与结尾 40%，提示总长与省略比例，并可用 `offset` 参数从任意位置翻页读取。
- 链接识别新增 av 号（`av170001` / 纯数字 / `/video/av…` 链接）、`bili2233.cn` 短链与整段分享文本；链接中的 `?p=N` 自动作为分 P 号。
- 字幕缓存：两个工具共用，默认有效期 1 小时、最多 64 条，过期条目顺带清理，超出容量淘汰最久未使用的条目；配置项 `cache_ttl_seconds`、`cache_max_entries`（TTL 为 0 关闭缓存）。
- 失败原因细化：视频不存在、没有字幕、该分 P 没有字幕、登录失效、风控、短链非 B 站域、网络超时分别返回具体提示。
- 新增 `AGENTS.md`。

### 变更

- 工具 `bilibili_caption` 更名为 `bili_caption`，不限制返回长度；工具描述按意图分工：要字幕文本或字幕文件用 `bili_caption`，要理解或总结视频内容用 `bili_view`。
- 配置项 `bilibili_cookie.sessdata` 变为读取字幕必需项；`auto_send_txt` 仅作用于 `bili_caption`。
- 依赖 `bilibili-api-python` 要求 17.x。
- 单元测试覆盖链接解析、SSRF 校验、缓存、长度保护与失败原因映射。

### 移除

- 移除工具 `bilibili_read` 及配置项 `enable_read_tool`、`read_max_subtitle_length`。
- 移除配置项 `max_subtitle_length`。

### Added

- Subtitle selection: when a video has several subtitle tracks, a manual track in the preferred language comes before an AI track in that language, and tracks in other languages come last; the preferred language defaults to Chinese.
- Added option `subtitle_language` to set the preferred subtitle language (such as `zh`, `en`, `ja`).
- Tool `bili_view`: reads subtitles for understanding, summarizing, or reviewing a video; returns at most 20000 characters by default, keeps the first 60% and last 40% when over the limit, reports the total length and omitted ratio, and pages through any position with the `offset` parameter.
- Link recognition now covers av numbers (`av170001`, bare digits, `/video/av…` links), `bili2233.cn` short links, and whole share texts; `?p=N` in a link is used as the part number.
- Subtitle cache shared by both tools: default TTL of 1 hour and up to 64 entries; expired entries are purged on access and the least recently used entry is evicted when over capacity; options `cache_ttl_seconds` and `cache_max_entries` (a TTL of 0 disables the cache).
- Specific failure reasons: video not found, no subtitles, no subtitles for this part, login expired, risk control, short link outside Bilibili domains, and network timeout each return a distinct message.
- Added `AGENTS.md`.

### Changed

- Tool `bilibili_caption` is renamed `bili_caption` and has no length limit; tool descriptions divide work by intent: use `bili_caption` for subtitle text or a subtitle file, and `bili_view` to understand or summarize video content.
- `bilibili_cookie.sessdata` is required to read subtitles; `auto_send_txt` applies only to `bili_caption`.
- Dependency `bilibili-api-python` requires 17.x.
- Unit tests cover link parsing, SSRF validation, cache, length protection, and failure-reason mapping.

### Removed

- Removed tool `bilibili_read` and options `enable_read_tool`, `read_max_subtitle_length`.
- Removed option `max_subtitle_length`.
## [1.1.0] - 2026-09-13

### 新增

- **WebUI 四语本地化**：新增 `zh-CN` / `en-US` / `ru-RU` / `ja-JP` 四份 i18n 文件（`.astrbot-plugin/i18n/`），插件名、简介与全部配置项文案在四种界面语言下均正确显示；中文文案与配置 schema 保持逐字镜像。
- README 新增多语言版本（English / Русский / 日本語），顶部提供语言导航。

### Added

- **Four-language WebUI localization**: four i18n files were added (`zh-CN` / `en-US` / `ru-RU` / `ja-JP`, under `.astrbot-plugin/i18n/`), so the plugin name, description, and all configuration item texts display correctly in the four interface languages; the Chinese texts mirror the configuration schema verbatim.
- The README gained multilingual versions (English / Русский / 日本語), with language navigation at the top.

## [1.0.3] - 2026-09-07

### 修复

- 字幕下载异常日志脱敏：网络异常对象经 `ClientResponseError.__str__` 输出时会把含签名的完整字幕 URL 写进日志，现改为只记录异常消息，防止签名泄露到日志。

### 变更

- b23.tv 短链解析逐跳优化：重定向链中任一跳的 URL 已含 BV 号即提前返回，不再继续请求最终视频页面；短链域名改用 urlparse 按 hostname 精确判断（原先的子串匹配会把路径中偶然含 "b23" 的链接误路由进短链解析）。
- 链接解析失败改为抛出 `BvidParseError` 异常（原先以返回值 `"error"` 作为失败信号），对用户的错误提示保持不变。
- 新增短链逐跳解析、非法域名与异常路径回归测试（27 → 32 用例）。

## [1.0.2] - 2026-09-07

### 新增

- **多分 P 视频字幕支持**：`bilibili_caption` / `bilibili_read` 新增可选参数 `page`（分 P 号，从 1 开始计数，默认 1），可获取多分 P 视频指定分 P 的字幕；多分 P 视频的返回标题行标注分 P（如 `[字幕] 标题 (P2)`），单 P 视频保持原样。分 P 越界时返回友好提示（如「视频《…》没有第 3 个分 P（共 2 个分 P）」）。
- 新增分 P 参数透传与越界拒绝回归测试（23 → 27 用例）。

## [1.0.1] - 2026-09-06

### 修复

- 开启「自动发送 txt」时，txt 文件现在包含完整字幕（此前发送的是截断后的文本）；字幕临时文件发送后即清理，不再堆积在系统临时目录。

### 变更

- 依赖 `bilibili-api-python` 锁定上限版本 `<18`，避免上游大版本破坏性变更导致插件静默失效。
- 移除永不生效的防御分支与空生命周期钩子，两个字幕工具合并为公共基类实现（行为不变）。
