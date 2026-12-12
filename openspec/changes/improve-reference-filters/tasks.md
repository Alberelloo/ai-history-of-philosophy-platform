# Tasks

Ветка `claude/assistant-fixes` от `claude/cards-fixes`. Поток S6, изменение C28. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 REF-01…REF-05, §6 C28, §7.2 S6. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S6: правятся только `web/src/reference/**`, `web/src/styles/reference.css`, `web/src/i18n/{ru,en}.ts` (аддитивно, владелец S0).

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `specs/entity-catalog/` (MODIFIED «Фильтры справочника», «Счётчики справочника», «Страница справочника») и `specs/visual-design/` (MODIFIED «Раскладка без наложений»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждая находка REF-01…REF-05 — требование или сценарий

## 2. Клиент (разработчик)

- [x] 2.1 `web/src/reference/ReferencePage.tsx`: подпись фильтра «Источник»; подсказки групп по составу; эпоха только справа (первая, остальные в `title`/доступном имени); убрать эпохи из мета-строки
- [x] 2.2 `web/src/reference/types.ts`: подписи/пояснения групп `ideas` и `term`
- [x] 2.3 `web/src/styles/reference.css`: перенос ряда групп и удаление стрелок; описание — одна строка; подпись «На карте» видна на 1024
- [x] 2.4 Тексты `web/src/i18n/ru.ts`, `en.ts` — аддитивные ключи (`reference.sourceLabel`, `reference.groupsHint`, `reference.epochsMore`)

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_reference.py`: подпись фильтра «Источник» вместо «Раздел»
- [x] 3.2 `tests/web/test_reference_layout.py`: инварианты «группы переносятся и не обрезаются на 1024», «подпись «На карте» видна», «одна эпоха в строке без дубля в мета-строке», «описание в одну строку»
- [x] 3.3 Серверные тесты не меняются: API и счётчики прежние

## 4. Проверки и приёмка

- [x] 4.1 Точечные прогоны `pytest -q tests/web/test_reference.py tests/web/test_reference_layout.py`
- [x] 4.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 Коммиты `wip(improve-reference-filters): …`
- [ ] 4.5 Вердикт судьи потока — вне этой сессии
