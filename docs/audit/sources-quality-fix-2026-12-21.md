# Снятие ложных блокеров качества источников — отчёт захода `source-quality`

Дата: 2026-12-21. Исполнитель: субагент `source-quality` (worktree `claude/source-quality` от
`claude/myth-cleanup` 6a4ffc0). Продуктовый код менялся через OpenSpec-изменение
`fix-quality-false-blockers`; данные — в основном каталоге
`ai-history-of-philosophy-platform` (`.stack/stack.library.db`), только штатными сервисами,
без ручных UPDATE. Извлечение онтологии и переиндексация поиска не запускались.

## Резюме

Сняты два ложных блокера, которые мешали публикации 23 уже загруженных и проверенных
экспертом источников. Итог: **327 опубликовано** (было 304), `structured` 20 → **0**,
`deferred` 10 → **7** (3 фр./нем. приняты), 1 ждёт оператора (OpenStax), 2 без версии (DOAJ).

## 1. Что изменено (код и спецификация)

| # | Блокер | Было | Стало |
|---|---|---|---|
| 1 | Порядок страниц (`library/checks.py`) | любой обратный переход номеров — ошибка, публикация блокируется | доля обратных переходов > порога (`page_order_share=0.2`) — ошибка; единичные сбросы нумерации и ошибки распознавания в номере — предупреждение, не блокируют |
| 2 | Латиница с диакритикой (`library/quality.py`) | слова `traité`, `München` считались мусором, занижая долю словарных слов | акцентированная латиница — как прочая латиница (словаря нет, не учитывается); русская/греческая проверки не тронуты |
| 3 | Приём `deferred` (`library/processing.py`) | `decide_quality` принимал только `awaiting_quality` | принимает и `deferred`; приём записывает решение (кто/когда/причина) и событие `library.quality.decided`, версия идёт на разбор без новой версии |

Конвейер поднят до `PIPELINE_VERSION = 5` (`STEP_VERSIONS = {extract: 4, parse: 5}`) — распознавание
переиспользовано из кеша, платных вызовов не было. Спецификации: `document-structure` и
`text-quality-check` (MODIFIED).

## 2. Обработка данных

20 `structured` переобработаны штатным `sync` (новые версии конвейера 5), 3 `deferred`
приняты штатным `decide accept` с причиной «текст чистый; ложное срабатывание словаря для
акцентированной латиницы». Outbox не диспетчерился. Резервная копия —
`.stack/backup-source-quality-2026-12-21/`.

| Показатель | Было | Стало |
|---|---|---|
| Опубликованных версий | 304 | **327** (+23) |
| `structured` | 20 | 0 |
| `deferred` | 10 | **7** |
| `checked` (ждёт оператора) | 1 | 1 |
| без версии | 2 | 2 |

**Осталось не опубликовано (10):**

- 7 `deferred` — по делу, качество OCR плохое: `aristotel-katigorii` (греч. → кириллица),
  `debolskii-vvedenie-uchenie-poznanii` (нет текстового слоя), `leontev-vizantizm-slavyanstvo`,
  `lopatin-polozhitel-nyia-zadachi` (микроформа), `mikhaylovich-sredniy-period` (мусор),
  `radishchev-sochineni-n-2` (повреждён франц. текст), `nachalnyya-osnovaniya-logiki`.
- 1 `checked` — OpenStax `introduction-to-philosophyweb-pdf` (решение по лицензии `cc-by-nc-sa`).
- 2 без версии — DOAJ (De Gruyter Brill за бот-защитой, нужен ручной снимок PDF).

**Остаток (отдельная задача):** 117 событий `source.published` лежат в `outbox` не
диспетчеризованными (переиндексация поиска и извлечение онтологии не запускались — по
инструкции). Их передача в очередь и переиндексация — отдельная задача владельца, сюда не
входит.

## 3. Проверки

- `pytest -q tests/library` — 175 passed; `ruff check .`, `ruff format --check .`,
  `lint-imports`, `python scripts/check_traceability.py` — чисто (484/484 требований с тестами).
- Мутационная проверка ключевых правил — в `openspec/changes/fix-quality-false-blockers/verification.md`.

## 4. Ссылки

- Изменение: `openspec/changes/fix-quality-false-blockers/` (proposal, design, tasks, verification).
- Предыдущий отчёт загрузки: [sources-all-2026-12-20.md](sources-all-2026-12-20.md).
