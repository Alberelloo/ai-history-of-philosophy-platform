# Tasks

Ветка `claude/assistant-fixes` от `claude/cards-fixes`. Поток S6, изменение C07. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 ASST-01, §6 C07, §7.2 S6. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S6: правятся только файлы S6 (§7.2). `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). `web/src/AssistantPanel.tsx` (S1) не правится.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/source-scope/` (MODIFIED «Переключатель источников») и `specs/assistant-dialog/` (MODIFIED «Раздел «Ассистент»»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: активность при открытой книге, подсказка причины при `disabled`, объяснение области и запрос `scope=current` — каждое покрыто сценарием

## 2. Клиент (разработчик)

- [x] 2.1 `web/src/scope.tsx`: область — свойство `textbook`, иначе `currentSource`; `checked` показывает сохранённое значение; `disabled` только без книги; подсказка «открытая книга / все источники» и влияние; доступная подпись области (`data-scope-area`)
- [x] 2.2 `web/src/AssistantPage.tsx`: строка об области ответа (вся библиотека / открытая книга); при включённом режиме панель получает `sourceId` текущей книги
- [x] 2.3 Тексты `web/src/i18n/ru.ts`, `web/src/i18n/en.ts` — аддитивные ключи раздела `scope` и `assistantPage`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_scope.py`: сценарии «Книга открыта в разделе «Ассистент»», «Нет открытой книги», «Значение не сбрасывается»; инвариант «при выключенном режиме запрос не содержит `source_id`»
- [x] 3.2 Проверка журнала: запрос содержит `scope=current` и `source_id` текущей книги (запись `AskStub.requests`)

## 4. Проверки и приёмка

- [x] 4.1 Точечные прогоны `pytest -q tests/web/test_scope.py tests/web/test_assistant_page.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 4.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 Коммиты `wip(fix-assistant-textbook-scope): …`
- [ ] 4.5 Вердикт судьи потока — вне этой сессии
