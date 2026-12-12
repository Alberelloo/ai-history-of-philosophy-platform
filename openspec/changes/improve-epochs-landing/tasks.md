# Tasks

Ветка `claude/epochs-fixes` от `claude/map-fixes` (S0–S2, S4 влиты). Поток S5, изменение C18. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C18, §7.2 S5. Роли совмещены в одной сессии (прораб + разработчик + тестировщик); отмечено в `progress.md`.

Ограничения S5: `web/src/epochs/**`, `web/src/styles/epochs.css`, `src/philograph/knowledge/{epochs,epoch_context,context,dating}.py`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Чужие файлы не правятся.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения», 3 варианта), дельты `specs/epochs/` (MODIFIED «Страница эпох») и `specs/visual-design/` (MODIFIED «Компоненты дизайн-системы»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый пункт C18 — требование или сценарий; каждый THEN наблюдаем (DOM) и не требует серверного журнала

## 2. Код (разработчик)

- [x] 2.1 `web/src/epochs/api.ts`: `nearestEpoch(epochs, year)` и `epochSpanText` — пролёт и «ближайшая эпоха» в одном месте
- [x] 2.2 `web/src/epochs/Timeline.tsx`: полоса — `<button role="option">`, даты рядом с названием, ширина подписи меряется вместе с датами
- [x] 2.3 `web/src/epochs/EpochsPage.tsx`: подсказка «Нажмите…», авто-выбор ближайшей эпохи с `replaceState`, список эпох с годами и числом участников, «Карточка эпохи» — вторичная кнопка с иконкой
- [x] 2.4 `web/src/styles/epochs.css`: курсор и кольцо фокуса полосы, даты на полосе, подсказка, список эпох, кнопка «Карточка эпохи»
- [x] 2.5 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `epochs.hint`, `epochs.indexTitle`, `epochs.members` (аддитивно, владелец S0)
- [x] 2.6 `cd web && npm run build`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_epochs.py`: сценарии «Авто-выбор ближайшей эпохи», «Список эпох», «Даты на полосах», инвариант «окно без прокрутки при списке»
- [x] 3.2 Обновлены ожидания прежних тестов под авто-выбор (выбор на ленте, порядок фокуса, число ответов справочника) — по новой дельте, без ослабления проверок
- [x] 3.3 Прогон `pytest -q tests/web/test_epochs.py` с TMP/TEMP в `.tmp/pwtmp`; результат — в `progress.md`

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build`
- [x] 4.3 Коммит `wip(improve-epochs-landing): …`; `progress.md` обновлён
- [ ] 4.4 Вердикт судьи потока (отдельный субагент) — вне этой сессии, PR остаётся draft
