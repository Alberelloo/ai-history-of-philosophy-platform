# Tasks

Ветка `claude/epochs-fixes` от `claude/map-fixes`. Поток S5, изменение C19. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C19, §7.2 S5. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S5: `web/src/epochs/**`, `web/src/styles/epochs.css`, `src/philograph/knowledge/{epochs,epoch_context,context,dating}.py`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0).

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/epochs/` (MODIFIED «Датировка эпохи», «Страница эпох») и `specs/entity-dating/` (ADDED «Показ нечёткой датировки»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый THEN наблюдаем по DOM; ссылка на источник строится только из проверенного QID

## 2. Код (разработчик)

- [x] 2.1 `web/src/epochs/api.ts`: `epochDating()` — основная дата, варианты нечёткости, исходная запись, источник и проверенная ссылка
- [x] 2.2 `web/src/epochs/EpochsPage.tsx`: читаемая строка датировки, «Источник даты», подпись растушёвки под лентой, «даты уточняются» у эпохи без датировки и в списке
- [x] 2.3 `web/src/epochs/Timeline.tsx`: полоса — `<button role="option">`, декоративная заливка с `pointer-events: none`, даты рядом с названием (также в C18)
- [x] 2.4 `web/src/styles/epochs.css`: сброс стилей кнопки-полосы, `pointer-events: none` у заливки, стили вариантов датировки и подписи растушёвки
- [x] 2.5 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи датировки (владелец S0)
- [x] 2.6 `cd web && npm run build`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_epochs.py`: сценарии «Одна основная дата и варианты», «Ссылка на источник даты», «Подпись растушёвки», «Даты уточняются», инвариант «полоса — кнопка, заливка не перехватывает указатель»
- [x] 3.2 Прогон `pytest -q tests/web/test_epochs.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 3.3 Отметить в `progress.md` остаток: ссылка на абзац датировки требует поля API и правки маршрута (вне S5)

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build`
- [x] 4.3 Коммит `wip(make-epoch-dating-readable): …`
- [ ] 4.4 Вердикт судьи потока — вне этой сессии
