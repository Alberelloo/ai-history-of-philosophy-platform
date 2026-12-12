# Tasks

Ветка `claude/epochs-fixes` от `claude/map-fixes`. Поток S5, изменение C21. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C21, §7.2 S5. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S5: `web/src/epochs/**`, `web/src/styles/epochs.css`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Поток `/graph/build` и `knowledge/graph.py` — S4, не правятся.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `specs/epoch-context/` (MODIFIED «Достройка контекста моделью»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый THEN наблюдаем по DOM и `aria-live`; серверный журнал — `knowledge.graph.*` (не меняется)

## 2. Код (разработчик)

- [x] 2.1 `web/src/epochs/ContextBlock.tsx`: состояние `Build` (`running`, `done`, `message`, `when`, `added`), «Ищу связи…», неактивная кнопка во время запроса
- [x] 2.2 `web/src/epochs/ContextBlock.tsx`: после `done_before` кнопка неактивна навсегда и показывает время из памяти браузера; успех — «Добавлено N связей»; `aria-live`
- [x] 2.3 `web/src/epochs/ContextBlock.tsx`: ошибка — `role="alert"`, кнопка снова активна; причина из `extension`/`notice` показывается текстом
- [x] 2.4 `web/src/styles/epochs.css`: стили подписи времени достройки и ошибки
- [x] 2.5 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `epochs.context.searching`, `builtWhen`, `failed` (владелец S0)
- [x] 2.6 `cd web && npm run build`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_epochs.py`: сценарии «Ищу связи…», «После done_before кнопка неактивна», «Ошибка достройки», инвариант «причина видна, кнопка не приглашает к повтору»
- [x] 3.2 Прогон `pytest -q tests/web/test_epochs.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 3.3 Остаток: серверное время достройки — `graph_extensions.time` и `graph.py` (S4); заведена запись в `progress.md`, отдельного изменения не создаём в этой сессии

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build`
- [x] 4.3 Коммит `wip(add-context-build-feedback): …`
- [ ] 4.4 Вердикт судьи потока — вне этой сессии
