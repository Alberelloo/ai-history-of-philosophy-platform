# Решения владельца по источникам и план извлечения — отчёт захода `source-quality`

Дата: 2026-12-22. Исполнитель: субагент `source-quality` (worktree `claude/source-quality`,
данные — в основном каталоге `ai-history-of-philosophy-platform`). Платных вызовов и извлечения
не было: только штатная публикация одного источника, подготовка списка целей и документы.

## 1. Решения владельца (22.12.2026)

1. **OpenStax** (`introduction-to-philosophyweb-pdf`, лицензия CC BY-NC-SA 4.0) разрешён к
   использованию. Источник относится к разделу `epistemology` — опубликован.
2. **2 DOAJ-статьи и 7 источников с плохим OCR исключены из объёма** — не обрабатывать.
3. **Извлечение GLM разрешено только по разделу «Теория познания»** (epistemology), ориентир
   бюджета $80–90, старт 23.12 06:05. Сегодня (22.12) GLM не запускался.

## 2. OpenStax — опубликован

- Источник `s_491a16222e07` «Introduction to Philosophy»: лицензия `cc-by-nc-sa-4.0`, основание
  `open_license`, правовой статус `open_license`, не заблокирован (`blocked_reason=None`).
- Версия `v_8c6603def25b` в состоянии `checked` опубликована штатно через `Registry.publish`
  (актор `operator`). Решение записано: действие `publish_version` (актор, время) в журнале
  оператора; события `library.publish.started`, `library.version.switched`; в outbox добавлено
  `source.published` (не диспетчировалось — переиндексация/извлечение не запускались).
- Итог: **328 опубликованных**, `checked` 1 → **0**.

## 3. Список целей извлечения epistemology

Машиночитаемый список: **`sources-all/.stack/epistemology_targets.json`** (скрипт-генератор —
`sources-all/.stack/build_epistemology_targets.py`, читает `sources/catalog.yaml` +
`stack.library.db`). Формат: `targets` (catalog_id/source_id/version_id/title/chars/fragments),
`excluded`, `totals`.

| Показатель | Значение |
|---|---|
| Целей (опубликованные `epistemology`, извлекаемые) | **100** |
| Суммарный объём (searchable-абзацы) | 48 798 868 символов |
| Фрагментов (≈ chars / 3000) | **≈ 16 266** |
| Оценка стоимости GLM ($0,0076/фрагмент) | **≈ $123** (диапазон $98–172) |

Исключено (не попадают в цели):

| Причина | Число | Записи |
|---|---|---|
| DOAJ без версии (PDF не получен) | 2 | `epistemology-political-perils-ethnocentrism-problem-in`, `translating-epistemology-into-ontology-two-versions` |
| Плохой OCR (`deferred`), epistemology | 3 | `aristotel-katigorii-archive`, `debolskii-vvedenie-uchenie-poznanii-archive`, `nachalnyya-osnovaniya-logiki-archive` |
| `external_processing: false` (`public-domain-ru`) | 2 | `aristotle-soul-en-wikisource`, `berdyaev-poznanie-obshchenie-ru-wikisource` |
| Не загружены (rejected/draft, без `catalog_links`) | 10 | 7 rejected + 3 draft |

Проверка утечки из других разделов: **0** (в целях только `section == "epistemology"`).
Остальные 4 источника с плохим OCR (`leontev-vizantizm-slavyanstvo`, `lopatin-polozhitel-nyia-zadachi`,
`mikhaylovich-sredniy-period`, `radishchev-sochineni-n-2`) относятся к другим разделам и в
epistemology-список не входят.

## 4. Итоговые числа источников

| Показатель | Было (21.12) | Стало (22.12) |
|---|---|---|
| Активных источников | 337 | 337 |
| Опубликовано | 327 | **328** |
| `deferred` (исключены решением) | 7 | 7 |
| `checked` | 1 | **0** |
| Без версии (DOAJ, исключены решением) | 2 | 2 |
| `source.published` в outbox (не диспетчированы) | 117 | **118** |

## 5. Замечания к плану 23.12

- Фактический объём epistemology выше прежнего ориентира: **100 источников → ≈ $123**, а не
  $80–90 (оценка $80–90 относилась к ~75 источникам по размеру файлов, без замера абзацев).
  Владельцу при запуске 23.12 стоит учесть: либо принять ~$123, либо сузить подмножество
  (например, только первоисточники/учебники), либо `--max-sources`/`--limit-fragments` в
  `extract_glm.py`.
- Некоторые опубликованные epistemology-источники уже частично извлекались DeepSeek ранее;
  скрипт GLM идемпотентен по `filling_runs`/`extract_state_glm.json` только для GLM, поэтому
  при необходимости точечного добора — `extract_glm.py --source-id`.
- Перед запуском GLM — резервная копия `stack.knowledge.db` (как в `extract_glm.py`).

## 6. Что осталось (вне этого захода)

- 7 `deferred` (плохой OCR) и 2 DOAJ — **исключены решением владельца**, не обрабатываются.
- Диспетчеризация outbox (118 `source.published`) и переиндексация поиска — отдельная задача.
- Извлечение GLM по epistemology — старт 23.12 06:05 (не здесь).
