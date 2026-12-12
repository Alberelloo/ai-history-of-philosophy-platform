# Progress

## Кто ведёт

Одна сессия-субагент (`s3-cards`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии. Совмещение отмечено здесь по `docs/process/working-principles.md` (раздел 1).

## Статус

В работе: предложение и дельта спеки заведены. Код и тесты — по `tasks.md`.

## Что сделано

- `proposal.md`, `design.md` с разделом «Выбор решения» (три варианта, выбран В — фильтрация источника на сервере).
- Дельты: `reader-settings` «Связь настроек» (MODIFIED), `entity-cards` «Описание моделью» (MODIFIED).
- Сформулированы инварианты: API — нет `generated`-полей и строк при `generation=false`; DOM — нет меток `generated`.

## Следующий шаг

Задача 2.1: фильтрация сгенерированных утверждений в `cards.py`.

## Как проверить

`pytest -q tests/knowledge/test_card_generation_off.py tests/web/test_card_generation_off.py` (TMP/TEMP — `.tmp/pwtmp`), затем `ruff`, `lint-imports`, `check_traceability.py`, `cd web && npm run build`.
