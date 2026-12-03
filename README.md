<p align="center"><strong>中文</strong> · <a href="README_en.md">English</a> · <a href="README_ru.md">Русский</a> · <a href="README_ja.md">日本語</a></p>

<div align="center">

<h1><img src="https://raw.githubusercontent.com/OMSociety/astrbot_plugin_bilicaption/main/logo.png" width="192" alt="BiliCaption Logo"><br>BiliCaption B站字幕提取</h1>

**B 站字幕提取助手** —— 理解与总结视频 · 字幕原文提取 · 多种链接格式 · 长字幕翻页

[![Version](https://img.shields.io/github/v/tag/OMSociety/astrbot_plugin_bilicaption?label=version&color=blue)](https://github.com/OMSociety/astrbot_plugin_bilicaption)
[![AstrBot](https://img.shields.io/badge/AstrBot-%E2%89%A54.30.0-green.svg)](https://github.com/AstrBotDevs/AstrBot)
[![License](https://img.shields.io/badge/license-AGPL--3.0-orange.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/stargazers)
[![Issues](https://img.shields.io/github/issues/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues)

[快速开始](#快速开始) • [配置项说明](#配置项说明) • [LLM 可调用工具](#llm-可调用工具) • [更新日志](CHANGELOG.md)

</div>

> 源码基于 [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) 二次开发

---

## 两个工具的分工

| 用户想要 | 工具 |
|:----|:----|
| 理解、总结、评价视频，或回答关于视频内容的问题 | `bili_view` |
| 字幕文本本身，或字幕 txt 文件 | `bili_caption` |

字幕是否可取，取决于视频是否自带字幕与账号权限。

---

## 快速开始

### 第一步：安装

需要 AstrBot 4.30.0 或更高版本。

AstrBot WebUI → 插件市场 → 搜索 `bilicaption`

> **提示**：插件安装时会自动读取 `requirements.txt` 安装依赖（bilibili-api-python 17.x / aiohttp / aiofiles），无需手动安装。

### 第二步：配置 B 站 Cookie（必需）

> **提示**：B 站字幕接口需要登录态，**不配置 Cookie 无法获取字幕**（AI 字幕对匿名用户隐藏）。请先配置再使用。出现鉴权失败提示时，重新复制 Cookie 填入配置并重载插件即可。

在插件配置的 `bilibili_cookie` 分组中填写：

| 字段 | 获取方式 |
|:----|:----|
| `sessdata` | 浏览器登录 [bilibili.com](https://www.bilibili.com) → F12 → Application → Cookies → 复制 `SESSDATA` 的值 |
| `bili_jct` | 同上，复制 `bili_jct` 的值（可留空） |

### 第三步：重启生效

配置完成后在 WebUI 重载插件（或重启 AstrBot），即可在对话中发送 B 站链接测试。

---

## 配置项说明

| 配置项 | 类型 | 默认值 | 说明 |
|:------|:-----|:-------|:-----|
| `bilibili_cookie.sessdata` | string | `""` | B 站 SESSDATA Cookie（必需，字幕接口需要登录态） |
| `bilibili_cookie.bili_jct` | string | `""` | B 站 bili_jct Cookie |
| `subtitle_language` | string | `zh` | 优先选用的字幕语言（语言代码前缀）；同语言内优先人工字幕 |
| `view_max_chars` | int | `20000` | `bili_view` 单次返回的字幕最大字符数，`0` 表示不限制 |
| `auto_send_txt` | bool | `false` | 开启后 `bili_caption` 自动发送字幕 txt 文件到聊天 |
| `auto_forward_enabled` | bool | `false` | 开启后在群聊中自动转发 B 站视频的省流摘要与完整字幕 txt；私聊不触发 |
| `auto_forward_whitelist` | list[string] | `[]` | 自动省流群白名单，留空表示所有群；可填群号或完整 `unified_msg_origin` |

### 配置示例（`data/config/astrbot_plugin_bilicaption_config.json`）

```json
{
  "bilibili_cookie": {
    "sessdata": "你的SESSDATA",
    "bili_jct": "你的bili_jct"
  },
  "view_max_chars": 20000,
  "auto_send_txt": false,
  "auto_forward_enabled": false,
  "auto_forward_whitelist": []
}
```

### 自动省流转发行为

开启 `auto_forward_enabled` 后，插件会在群聊中识别 B 站完整链接、短链、BV 号、av 号、分享文本以及 QQ 小程序卡片中的链接，并自动发送合并转发：

1. 视频标题与链接；
2. 沿用当前会话人格生成的省流摘要；
3. 完整字幕 txt 文件（UTF-8 带 BOM，Windows 打开不乱码）。

为避免重复回复，包含 B 站候选的消息会停止继续进入普通 LLM 回复流程：

- 单纯分享链接、@Bot 发送“提取字幕/省流/解析/总结”等简单指令：只转发，不额外回复。
- @Bot 或唤醒 Bot 后提出明确问题（如“具体讲解视频中的某个概念”）：先完成转发，再结合字幕回答。
- 未 @Bot 的追问：只转发，不额外回答。
- 视频没有字幕：未 @Bot 时静默忽略；@Bot 时回复失败原因。
- 同一群同一视频 10 分钟内不重复转发；重复链接带明确问题时只回答、不重复转发。

自动转发后，插件会在该会话保留 30 分钟的临时追问上下文：普通后续消息注入摘要，用户追问视频细节时注入字幕。临时内容不会写入会话历史，最多保留 32 个会话。

> Docker 部署时，AstrBot 与 QQ 适配器可能不在同一文件系统。若字幕文件发送失败，请把 AstrBot 的 `callback_api_base` 配置为 QQ 适配器可访问的地址，例如同一 Docker 网络下的 `http://astrbot:6185`。

---

## LLM 可调用工具

模型自动判断何时调用，你只需用自然语言说需求：

```
用户: 总结一下这个视频 BV1GJ411x7h7
bot → bili_view(video=BV1GJ411x7h7)

用户: 把这个视频的字幕发我 https://b23.tv/4bdIZBf
bot → bili_caption(video=https://b23.tv/4bdIZBf)
```

### bili_view

| 参数 | 类型 | 必填 | 说明 |
|:----|:----|:----:|:-----|
| `video` | string | 是 | BV 号 / av 号 / 完整链接 / 短链 / 含链接的分享文本 |
| `page` | integer | 否 | 分 P 号，从 1 开始；链接已带 `?p=N` 时可省略 |
| `offset` | integer | 否 | 从该字符位置起继续读取；结果提示可继续读取时使用 |

字幕超过 `view_max_chars` 时，结果保留开头 60% 与结尾 40%，并给出总长、省略比例与可用的 `offset`。

### bili_caption

| 参数 | 类型 | 必填 | 说明 |
|:----|:----|:----:|:-----|
| `video` | string | 是 | 同上 |
| `page` | integer | 否 | 分 P 号，从 1 开始 |

字幕正文超过 20000 字符时，只返回开头 20000 字符并标注总长；`auto_send_txt` 发送的 txt 文件始终是完整字幕。

---

## 更新日志

> **[查看更新日志 →](CHANGELOG.md)**

## 支持与致谢

如果这个插件对你有帮助，欢迎点亮 Star，有问题和建议请提交 [Issue](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues) 或 [Pull Request](https://github.com/OMSociety/astrbot_plugin_bilicaption/pulls)。

- [AstrBot](https://github.com/AstrBotDevs/AstrBot) 开源聊天机器人框架
- [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) 上游插件（AGPL-3.0）

## 许可证与作者

本项目采用 **AGPL-3.0** 开源协议（继承上游 BiliRead）。

[@OMSociety](https://github.com/OMSociety)

