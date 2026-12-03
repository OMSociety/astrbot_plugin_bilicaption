<p align="center"><a href="README.md">中文</a> · <a href="README_en.md">English</a> · <strong>Русский</strong> · <a href="README_ja.md">日本語</a></p>

<div align="center">

<h1><img src="https://raw.githubusercontent.com/OMSociety/astrbot_plugin_bilicaption/main/logo.png" width="192" alt="BiliCaption Logo"><br>BiliCaption Извлечение субтитров Bilibili</h1>

**Помощник по извлечению субтитров Bilibili** —— понимание и краткий пересказ видео · исходный текст субтитров · разные форматы ссылок · постраничное чтение длинных субтитров

[![Version](https://img.shields.io/github/v/tag/OMSociety/astrbot_plugin_bilicaption?label=version&color=blue)](https://github.com/OMSociety/astrbot_plugin_bilicaption)
[![AstrBot](https://img.shields.io/badge/AstrBot-%E2%89%A54.30.0-green.svg)](https://github.com/AstrBotDevs/AstrBot)
[![License](https://img.shields.io/badge/license-AGPL--3.0-orange.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/stargazers)
[![Issues](https://img.shields.io/github/issues/OMSociety/astrbot_plugin_bilicaption)](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues)

[Быстрый старт](#быстрый-старт) • [Настройки](#настройки) • [Инструменты, вызываемые LLM](#инструменты-вызываемые-llm) • [Список изменений](CHANGELOG.md)

</div>

> Исходный код основан на [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread)

---

## Какой инструмент

| Что нужно пользователю | Инструмент |
|:----|:----|
| Понять, пересказать или оценить видео, ответить на вопрос о его содержании | `bili_view` |
| Сам текст субтитров или txt-файл с ними | `bili_caption` |

Доступны ли субтитры, зависит от того, есть ли они у видео, и от прав аккаунта.

---

## Быстрый старт

### Шаг 1: Установка

Требуется AstrBot 4.30.0 или новее.

WebUI AstrBot → Магазин плагинов → поиск `bilicaption`

> **Примечание**: зависимости (bilibili-api-python 17.x / aiohttp / aiofiles) плагин ставит из `requirements.txt` автоматически, вручную ничего устанавливать не нужно.

### Шаг 2: Настройка Cookie Bilibili (обязательно)

> **Примечание**: API субтитров Bilibili требует вход в аккаунт — **без Cookie субтитров не будет** (ИИ-субтитры скрыты от анонимных пользователей). Настройте его до первого использования. Если инструмент сообщает об ошибке авторизации, скопируйте Cookie заново, сохраните настройки и перезагрузите плагин.

Заполните группу `bilibili_cookie` в настройках плагина:

| Поле | Где взять |
|:----|:----|
| `sessdata` | Войдите на [bilibili.com](https://www.bilibili.com) → F12 → Application → Cookies → скопируйте значение `SESSDATA` |
| `bili_jct` | Там же скопируйте значение `bili_jct` (необязательно) |

### Шаг 3: Перезагрузка

Перезагрузите плагин в WebUI (или перезапустите AstrBot), затем отправьте ссылку Bilibili в чат для проверки.

---

## Настройки

| Параметр | Тип | По умолчанию | Описание |
|:------|:-----|:-------|:-----|
| `bilibili_cookie.sessdata` | string | `""` | Cookie SESSDATA Bilibili (обязательно, API субтитров требует вход в аккаунт) |
| `bilibili_cookie.bili_jct` | string | `""` | Cookie bili_jct Bilibili |
| `subtitle_language` | string | `zh` | Предпочитаемый язык субтитров (префикс кода языка); в пределах языка сначала ручные |
| `view_max_chars` | int | `20000` | Максимум символов за вызов `bili_view`; `0` — без ограничения |
| `auto_send_txt` | bool | `false` | Если включено, `bili_caption` отправляет txt-файл с субтитрами в чат |
| `auto_forward_enabled` | bool | `false` | Автоматически отправлять краткий пересказ и полный txt-файл субтитров видео Bilibili в групповые чаты; личные чаты не затрагиваются |
| `auto_forward_whitelist` | list[string] | `[]` | Белый список групп для автоматической отправки; пустой список означает все группы. Можно указать ID группы или полный `unified_msg_origin` |

### Пример конфигурации (`data/config/astrbot_plugin_bilicaption_config.json`)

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

## Инструменты, вызываемые LLM

Модель сама решает, когда их вызывать; достаточно сформулировать задачу обычными словами:

```
Пользователь: перескажи это видео BV1GJ411x7h7
бот → bili_view(video=BV1GJ411x7h7)

Пользователь: пришли субтитры этого видео https://b23.tv/4bdIZBf
бот → bili_caption(video=https://b23.tv/4bdIZBf)
```

### bili_view

| Параметр | Тип | Обязателен | Описание |
|:----|:----|:----:|:-----|
| `video` | string | Да | BV-код / номер av / полная ссылка / короткая ссылка / текст со ссылкой |
| `page` | integer | Нет | Номер части с 1; можно опустить, если в ссылке есть `?p=N` |
| `offset` | integer | Нет | Продолжить чтение с этой позиции, когда в результате указано, что есть продолжение |

Если субтитры длиннее `view_max_chars`, в результате остаются первые 60% и последние 40%, а также указываются общая длина, доля пропущенного и подходящий `offset`.

### bili_caption

| Параметр | Тип | Обязателен | Описание |
|:----|:----|:----:|:-----|
| `video` | string | Да | Как выше |
| `page` | integer | Нет | Номер части с 1 |

Если тело субтитров длиннее 20000 символов, возвращаются только первые 20000 символов с указанием общей длины; txt-файл, отправляемый при `auto_send_txt`, всегда содержит полные субтитры.

---

## Список изменений

> **[Открыть список изменений →](CHANGELOG.md)**

## Поддержка и благодарности

Если плагин оказался полезен, поставьте ему Star. Вопросы и предложения создавайте [Issue](https://github.com/OMSociety/astrbot_plugin_bilicaption/issues) или отправляйте [Pull Request](https://github.com/OMSociety/astrbot_plugin_bilicaption/pulls).

- [AstrBot](https://github.com/AstrBotDevs/AstrBot) фреймворк чат-ботов с открытым исходным кодом
- [SodaCodeSave/astrbot_plugin_biliread](https://github.com/SodaCodeSave/astrbot_plugin_biliread) исходный плагин (AGPL-3.0)

## Лицензия и автор

Проект распространяется по лицензии **AGPL-3.0** (унаследована от исходного BiliRead).

[@OMSociety](https://github.com/OMSociety)
