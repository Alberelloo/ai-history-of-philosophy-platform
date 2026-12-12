# Tasks

Ветка `claude/epochs-fixes` от `claude/map-fixes`. Поток S5, изменение C30. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C30, §7.2 S5. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S5: `web/src/epochs/**`, `web/src/styles/epochs.css`, `src/philograph/knowledge/{epochs,epoch_context,context,dating}.py`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0).

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/epochs/` (ADDED «Описание эпохи») и `specs/visual-design/` (ADDED «Пустое состояние с объяснением»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: проверяемо по DOM; пустое состояние — интерфейсный результат без журнала

## 2. Код (разработчик)

- [x] 2.1 `web/src/epochs/EpochsPage.tsx`: блок «Описание» у любой эпохи; при `summary = null` — «Описание появится по мере пополнения» и подсказка, где искать контекст
- [x] 2.2 `web/src/epochs/EpochsPage.tsx`: сгенерированное описание — с меткой `StatusMark status="generated"` и `data-generated="true"`
- [x] 2.3 `web/src/styles/epochs.css`: стили блока описания и подсказки
- [x] 2.4 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `epochs.description.*` (владелец S0)
- [x] 2.5 `cd web && npm run build`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_epochs.py`: сценарии «Описания ещё нет», «Сгенерированное описание помечено», инвариант «у каждой эпохи есть блок описания»
- [x] 3.2 Прогон `pytest -q tests/web/test_epochs.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 3.3 В `progress.md` отмечено, что сервер уже отдаёт `summary`/`generated` — данные не менялись

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build`
- [x] 4.3 Коммит `wip(add-epoch-description-empty-state): …`
- [ ] 4.4 Вердикт судьи потока — вне этой сессии
