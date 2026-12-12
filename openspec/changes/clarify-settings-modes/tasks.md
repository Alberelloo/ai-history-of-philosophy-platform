# Tasks

Ветка `claude/assistant-fixes` от `claude/cards-fixes`. Поток S6, изменение C26. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 SET-01, SET-03, §6 C26, §7.2 S6. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S6: правятся `web/src/SettingsPage.tsx`, `web/src/scope.tsx`, `web/src/storage.ts`; `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). `web/src/Notice.tsx` (S2) не правится.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `specs/reader-settings/` (MODIFIED «Набор настроек», «Связь настроек»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: SET-01 — сценарий «Настройки независимы» и «Пояснение режимов»; SET-03 — «Область по умолчанию названа честно»

## 2. Клиент (разработчик)

- [x] 2.1 `web/src/SettingsPage.tsx`: пояснение ортогональности режимов и строка текущего сочетания (`data-settings-modes`)
- [x] 2.2 `web/src/SettingsPage.tsx`: раздел «Область по умолчанию» с ведущим текстом о влиянии на карточки, граф и ассистента (`data-settings-scope`)
- [x] 2.3 Тексты `web/src/i18n/ru.ts`, `en.ts` — аддитивные ключи `settings.modes…`, `settings.defaultScope…`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_settings_modes.py`: заголовок «Область по умолчанию» и ведущий текст; пояснение режимов; независимость переключателей (включение «только по источникам» не выключает генерацию) и строка сочетания

## 4. Проверки и приёмка

- [x] 4.1 Точечный прогон `pytest -q tests/web/test_settings_modes.py`
- [x] 4.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 Коммиты `wip(clarify-settings-modes): …`
- [ ] 4.5 Вердикт судьи потока — вне этой сессии
