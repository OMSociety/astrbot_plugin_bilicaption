<p align="center"><a href="README.md">中文</a> · <a href="README_en.md">English</a> · <a href="README_ru.md">Русский</a> · <strong>日本語</strong></p>

<div align="center">

<h1><img src="https://raw.githubusercontent.com/OMSociety/astrbot_plugin_bilicaption/main/logo.png" width="192" alt="BiliCaption Logo"><br>BiliCaption Bilibili 字幕抽出</h1>

**bilibili 動画の字幕抽出アシスタント** —— 動画の理解と要約 · 字幕原文の取得 · 多様なリンク形式 · 長い字幕のページ送り

[![Version](https://img.shields.io/github/v/tag/OMSociety/astrbot_plugin_bilicaption?label=version&color=blue)](https://github.com/OMSociety/astrbot_plugin_bilicaption)
[![AstrBot](https://img.shields.io/badge/AstrBot-%E2%89%A54.30.0-green.svg)](https://github.com/AstrBotDevs/AstrBot)
[![License](https://img.shields.io/badge/license-AGPL--3.0-orange.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/stargazers)
[![Issues](https://img.shields.io/github/issues/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues)

[クイックスタート](#クイックスタート) • [設定項目](#設定項目) • [LLM 呼び出しツール](#llm-呼び出しツール) • [更新履歴](CHANGELOG.md)

</div>

> ソースコードは [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) をベースに二次開発

---

## ツールの使い分け

| ユーザーの要望 | ツール |
|:----|:----|
| 動画の理解・要約・評価、内容に関する質問への回答 | `bili_view` |
| 字幕テキストそのもの、または字幕の txt ファイル | `bili_caption` |

字幕を取得できるかどうかは、動画に字幕が付いているかと、アカウントの権限によります。

---

## クイックスタート

### ステップ 1：インストール

AstrBot 4.30.0 以降が必要です。

AstrBot WebUI → プラグインマーケット → `bilicaption` を検索

> **ヒント**：インストール時に `requirements.txt` から依存関係（bilibili-api-python 17.x / aiohttp / aiofiles）が自動で入ります。手動での導入は不要です。

### ステップ 2：Bilibili の Cookie を設定（必須）

> **ヒント**：Bilibili の字幕 API にはログイン状態が必要で、**Cookie を設定しないと字幕は取得できません**（AI 字幕は未ログインユーザーには非公開です）。先に設定してから使ってください。認証エラーが通知されたら、Cookie をコピーし直して設定に保存し、プラグインを再読み込みすれば解消します。

プラグイン設定の `bilibili_cookie` グループに入力します：

| 項目 | 取得方法 |
|:----|:----|
| `sessdata` | [bilibili.com](https://www.bilibili.com) にログイン → F12 → Application → Cookies → `SESSDATA` の値をコピー |
| `bili_jct` | 同じ場所で `bili_jct` の値をコピー（空でも可） |

### ステップ 3：再読み込みで反映

設定後、WebUI でプラグインを再読み込み（または AstrBot を再起動）し、チャットに Bilibili のリンクを送って試します。

---

## 設定項目

| 項目 | 型 | 既定値 | 説明 |
|:------|:-----|:-------|:-----|
| `bilibili_cookie.sessdata` | string | `""` | Bilibili の SESSDATA Cookie（必須、字幕 API にはログイン状態が必要） |
| `bilibili_cookie.bili_jct` | string | `""` | Bilibili の bili_jct Cookie |
| `subtitle_language` | string | `zh` | 優先する字幕言語（言語コード接頭辞）。同じ言語では手動字幕を優先します |
| `view_max_chars` | int | `20000` | `bili_view` が 1 回に返す最大文字数。`0` で無制限 |
| `auto_send_txt` | bool | `false` | 有効にすると `bili_caption` が字幕の txt ファイルをチャットへ送信します |
| `auto_forward_enabled` | bool | `false` | グループチャットで Bilibili 動画の省流要約と完全な字幕 txt を自動転送します。個人チャットは対象外です |
| `auto_forward_whitelist` | list[string] | `[]` | 自動転送するグループのホワイトリスト。空の場合はすべてのグループが対象。グループIDまたは完全な `unified_msg_origin` を指定できます |

### 設定例（`data/config/astrbot_plugin_bilicaption_config.json`）

```json
{
  "bilibili_cookie": {
    "sessdata": "あなたのSESSDATA",
    "bili_jct": "あなたのbili_jct"
  },
  "view_max_chars": 20000,
  "auto_send_txt": false,
  "auto_forward_enabled": false,
  "auto_forward_whitelist": []
}
```

---

## LLM 呼び出しツール

呼び出すかどうかはモデルが判断します。自然言語で要望を伝えるだけで構いません：

```
ユーザー: この動画 BV1GJ411x7h7 を要約して
bot → bili_view(video=BV1GJ411x7h7)

ユーザー: この動画の字幕を送って https://b23.tv/4bdIZBf
bot → bili_caption(video=https://b23.tv/4bdIZBf)
```

### bili_view

| パラメータ | 型 | 必須 | 説明 |
|:----|:----|:----:|:-----|
| `video` | string | はい | BV 番号 / av 番号 / 完全なリンク / 短縮リンク / リンクを含む共有テキスト |
| `page` | integer | いいえ | 1 から始まるパート番号。リンクに `?p=N` があれば省略可 |
| `offset` | integer | いいえ | 結果に続きがあると示されたとき、この文字位置から読み進めます |

字幕が `view_max_chars` を超える場合、結果は先頭 60% と末尾 40% を残し、総文字数・省略割合・利用できる `offset` を示します。

### bili_caption

| パラメータ | 型 | 必須 | 説明 |
|:----|:----|:----:|:-----|
| `video` | string | はい | 上と同じ |
| `page` | integer | いいえ | 1 から始まるパート番号 |

字幕本文が 20000 文字を超える場合、先頭 20000 文字のみを返し、総文字数を明示します。`auto_send_txt` が送る txt ファイルは常に字幕全文です。

---

## 更新履歴

> **[更新履歴を見る →](CHANGELOG.md)**

## 応援と謝辞

このプラグインが役に立ったら、Star をぜひお願いします。問題や提案があれば [Issue](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues) または [Pull Request](https://github.com/OMSociety/astrbot_plugin_bilicaption/pulls) を提出してください。

- [AstrBot](https://github.com/AstrBotDevs/AstrBot) オープンソースのチャットボットフレームワーク
- [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) フォーク元プラグイン（AGPL-3.0）

## ライセンスと作者

本プロジェクトは **AGPL-3.0** で公開されています（フォーク元の BiliRead を継承）。

[@OMSociety](https://github.com/OMSociety)
