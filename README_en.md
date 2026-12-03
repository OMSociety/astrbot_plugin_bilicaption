<p align="center"><strong>English</strong> · <a href="README.md">中文</a> · <a href="README_ru.md">Русский</a> · <a href="README_ja.md">日本語</a></p>

<div align="center">

<h1><img src="https://raw.githubusercontent.com/OMSociety/astrbot_plugin_bilicaption/main/logo.png" width="192" alt="BiliCaption Logo"><br>BiliCaption Bilibili Subtitle Extractor</h1>

**Bilibili subtitle extraction assistant** —— Understand and summarize videos · Raw subtitle text · Many link formats · Paging for long subtitles

[![Version](https://img.shields.io/github/v/tag/OMSociety/astrbot_plugin_bilicaption?label=version&color=blue)](https://github.com/OMSociety/astrbot_plugin_bilicaption)
[![AstrBot](https://img.shields.io/badge/AstrBot-%E2%89%A54.30.0-green.svg)](https://github.com/AstrBotDevs/AstrBot)
[![License](https://img.shields.io/badge/license-AGPL--3.0-orange.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/stargazers)
[![Issues](https://img.shields.io/github/issues/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues)

[Quick Start](#quick-start) • [Configuration](#configuration) • [LLM-callable tools](#llm-callable-tools) • [Changelog](CHANGELOG.md)

</div>

> This project is a fork of [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread)

---

## Which tool

| The user wants | Tool |
|:----|:----|
| To understand, summarize, or review a video, or to ask about its content | `bili_view` |
| The subtitle text itself, or a subtitle txt file | `bili_caption` |

Whether subtitles can be fetched depends on whether the video carries subtitles and on the permissions of the account.

---

## Quick Start

### Step 1: Install

Requires AstrBot 4.30.0 or later.

AstrBot WebUI → Plugin Market → search `bilicaption`

> **Note**: the plugin installs its dependencies from `requirements.txt` automatically (bilibili-api-python 17.x / aiohttp / aiofiles), no manual install needed.

### Step 2: Configure the Bilibili cookie (required)

> **Note**: the Bilibili subtitle API needs a login session — **no cookie means no subtitles** (AI subtitles are hidden from anonymous users). Configure it before use. When a tool reports an authentication failure, copy the cookie again, save it, and reload the plugin.

Fill in the `bilibili_cookie` group of the plugin configuration:

| Field | How to get it |
|:----|:----|
| `sessdata` | Log in at [bilibili.com](https://www.bilibili.com) → F12 → Application → Cookies → copy the value of `SESSDATA` |
| `bili_jct` | Same place, copy the value of `bili_jct` (optional) |

### Step 3: Reload to take effect

Reload the plugin in the WebUI (or restart AstrBot), then send a Bilibili link in chat to test.

---

## Configuration

| Option | Type | Default | Description |
|:------|:-----|:-------|:-----|
| `bilibili_cookie.sessdata` | string | `""` | Bilibili SESSDATA cookie (required, the subtitle API needs a login session) |
| `bilibili_cookie.bili_jct` | string | `""` | Bilibili bili_jct cookie |
| `subtitle_language` | string | `zh` | Preferred subtitle language (language code prefix); manual subtitles come first within a language |
| `view_max_chars` | int | `20000` | Maximum characters `bili_view` returns per call; `0` means no limit |
| `auto_send_txt` | bool | `false` | When enabled, `bili_caption` sends a subtitle txt file to the chat |
| `auto_forward_enabled` | bool | `false` | Automatically forward a Bilibili video summary and complete subtitle txt in group chats; private chats are ignored |
| `auto_forward_whitelist` | list[string] | `[]` | Group whitelist for automatic forwarding; empty means all groups. Entries may be group IDs or full `unified_msg_origin` values |

### Example configuration (`data/config/astrbot_plugin_bilicaption_config.json`)

```json
{
  "bilibili_cookie": {
    "sessdata": "your-SESSDATA",
    "bili_jct": "your-bili_jct"
  },
  "view_max_chars": 20000,
  "auto_send_txt": false,
  "auto_forward_enabled": false,
  "auto_forward_whitelist": []
}
```

---

## LLM-callable tools

The model decides when to call them; just state your need in natural language:

```
User: summarize this video BV1GJ411x7h7
bot → bili_view(video=BV1GJ411x7h7)

User: send me the subtitles of this video https://b23.tv/4bdIZBf
bot → bili_caption(video=https://b23.tv/4bdIZBf)
```

### bili_view

| Parameter | Type | Required | Description |
|:----|:----|:----:|:-----|
| `video` | string | Yes | BV ID / av number / full link / short link / share text containing a link |
| `page` | integer | No | Part number starting at 1; may be omitted when the link has `?p=N` |
| `offset` | integer | No | Continue reading from this character position when the result says more is available |

When the subtitles exceed `view_max_chars`, the result keeps the first 60% and last 40% and reports the total length, the omitted ratio, and the usable `offset`.

### bili_caption

| Parameter | Type | Required | Description |
|:----|:----|:----:|:-----|
| `video` | string | Yes | Same as above |
| `page` | integer | No | Part number starting at 1 |

When the subtitle body exceeds 20000 characters, only the first 20000 characters are returned and the total length is noted; the txt file sent by `auto_send_txt` always holds the complete subtitles.

---

## Changelog

> **[View changelog →](CHANGELOG.md)**

## Support & Acknowledgements

If this plugin helps you, please consider giving it a Star. For issues and suggestions, open an [Issue](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues) or a [Pull Request](https://github.com/OMSociety/astrbot_plugin_bilicaption/pulls).

- [AstrBot](https://github.com/AstrBotDevs/AstrBot) open-source chatbot framework
- [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) upstream plugin (AGPL-3.0)

## License & Author

This project is licensed under **AGPL-3.0** (inherited from the upstream BiliRead).

[@OMSociety](https://github.com/OMSociety)
