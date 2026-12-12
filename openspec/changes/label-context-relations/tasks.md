# Tasks

Ветка `claude/epochs-fixes` от `claude/map-fixes`. Поток S5, изменение C20. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C20, §7.2 S5. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S5: `web/src/epochs/**`, `web/src/styles/epochs.css`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Компоненты `StatusMark`/`StatusLegend` — из S0, не правятся.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/epoch-context/` (MODIFIED «Контекст на странице эпохи», «Механизм влияния»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: подписи — статические ключи i18n; проверяемы по DOM; серверного журнала не требуют

## 2. Код (разработчик)

- [x] 2.1 `web/src/epochs/ContextBlock.tsx`: подпись «Стимулировало:» над строками события, «механизм: …», доступное имя абзаца, условная сборка строки (пустые квалификаторы не выводятся)
- [x] 2.2 `web/src/epochs/ContextBlock.tsx`: заголовок события без висящего «·» при отсутствии места; `StatusLegend` из S0 в блоке
- [x] 2.3 `web/src/epochs/api.ts`: тип связи — механизм и подтверждения уже описаны; правок контракта нет (проверено)
- [x] 2.4 `web/src/styles/epochs.css`: стили подписи связей и легенды
- [x] 2.5 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `epochs.context.stimulatedLabel`, `mechanism`, `lastBuild` (владелец S0)
- [x] 2.6 `cd web && npm run build`

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/web/test_epochs.py`: обновлено ожидание строки связи (подпись «механизм:»); сценарии «Стимулировало», «Пустые квалификаторы», инвариант «дата без места — без висящего разделителя», «Общая легенда»
- [x] 3.2 Прогон `pytest -q tests/web/test_epochs.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 3.3 Отметить в `progress.md` остаток: «Дата и место» в карточке события — `FullCard.tsx`, файл S3

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build`
- [x] 4.3 Коммит `wip(label-context-relations): …`
- [ ] 4.4 Вердикт судьи потока — вне этой сессии
