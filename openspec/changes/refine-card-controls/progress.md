# Progress

## Кто ведёт

Одна сессия-субагент (`s3-cards`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии. Совмещение отмечено здесь по `docs/process/working-principles.md` (раздел 1).

## Статус

В работе: предложение и дельта спеки заведены. Код и тесты — по `tasks.md`.

## Что сделано

- `proposal.md`, `design.md` с разделом «Выбор решения» (три варианта, выбран В — таблица действий на сервере).
- Дельта `entity-cards`: MODIFIED «Разделы карточки по типу» (поле `actions`, действия места/идеи), «Пустые разделы» (фильтр и `[data-card-filtered-empty]`), «Карточка персоны» (компактная заглушка портрета).

## Следующий шаг

Задача 2.1: таблица `ACTIONS` и поле `actions` в `cards.py`.

## Как проверить

`pytest -q tests/knowledge/test_card_controls.py tests/web/test_card_controls.py` (TMP/TEMP — `.tmp/pwtmp`), затем `ruff`, `lint-imports`, `check_traceability.py`, `cd web && npm run build`.
