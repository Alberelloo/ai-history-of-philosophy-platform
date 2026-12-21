# Verification

Роли тестировщика, ревьювера и судьи совмещены в одной сессии (субагенты недоступны, глубина
делегирования исчерпана) — отмечено в `progress.md`. Судья перечитывает артефакты с чистого
листа ниже.

## Тестировщик

Команда: `python -m pytest tests/library -q` (venv основного каталога, `PYTHONPATH=source-quality/src`).
Итог: **175 passed** (`tests/library` целиком). Отдельно затронутые файлы — 61 passed.

| Требование | Тест | Результат |
|---|---|---|
| document-structure · Автоматические проверки структуры (сброс нумерации) | `test_structure.py::test_page_order_single_reset_is_warning` | passed |
| document-structure · Автоматические проверки структуры (ошибка номера) | `test_structure.py::test_page_order_single_ocr_error_is_warning` | passed |
| document-structure · Автоматические проверки структуры (хаос) | `test_structure.py::test_page_order_chaos_is_error` | passed |
| text-quality-check · Автоматические метрики (латиница с диакритикой) | `test_quality.py::test_accented_latin_is_not_garbage` | passed |
| text-quality-check · Решение по качеству (приём отложенной) | `test_quality.py::test_accept_deferred_after_review` | passed |
| text-quality-check · Отложенные версии (регрессия) | `test_quality.py::test_deferred_versions_retry` | passed |
| source-processing · версия конвейера | `test_unrendered_parts.py::test_pipeline_version_raised_for_placeholders` | passed |

События, которые проверяет тест приёма отложенной версии: `library.quality.decided`
(`decision=accept`, `actor=operator`, `reason`), переход версии в `checked`, `deferred_reason`
очищен, число версий не выросло.

### Мутационная проверка

| Сломал | Упал тест | Результат |
|---|---|---|
| `page_order_share = 0.0` (любой обратный переход → ошибка) | `test_page_order_single_reset_is_warning`, `test_page_order_single_ocr_error_is_warning` | 2 failed |
| `is_known`: вернул `word.isascii() and word.isalpha()` | `test_accented_latin_is_not_garbage` | failed |
| `decide_quality`: вернул `state != "awaiting_quality"` | `test_accept_deferred_after_review` | failed |

После каждой мутации код возвращён, `pytest tests/library -q` — 175 passed.

### Данные (основной стенд)

Резервная копия: `.stack/backup-source-quality-2026-12-21/` (`stack.library.db`,
`stack.knowledge.db`, `stack.queue.db`, `stack.search.db`, `stack.operator.db`).

Скрипт `.stack/process_23.py` (штатный `CatalogService.sync`/`decide`, без `dispatch_outbox` —
поиск и извлечение не трогались). Журнал `.stack/process_23.jsonl`, сверка `.stack/verify_23.json`.

| Итог | Число |
|---|---|
| Цели (20 structured + 3 deferred) | 23 |
| Опубликовано | **23 из 23** |
| Новых версий (structured, конвейер 5) | 20 |
| Принято без новой версии (deferred, та же версия) | 3 |

## Судья (совмещённый)

Независимый прогон с чистого чтения дельт и диффа:

- `pytest tests/library -q` — 175 passed; дельта-тесты из таблицы выше — все passed.
- Мутации из таблицы выше воспроизведены: падают нужные тесты, код возвращён.
- Стенд (основной каталог): `verify_23.py` — «опубликовано: 23 из 23»; сводка состояний:
  published 327, deferred 7, checked 1, без версии 2.
- Событие решения по трём `deferred`: `quality.decision = {decision: accept, actor: catalog,
  reason: «текст чистый…»}`, `deferred_reason` очищен.

Вердикт: **принято** (с оговоркой: независимые ревью и судья не выполнялись отдельными
субагентами, роли совмещены).
