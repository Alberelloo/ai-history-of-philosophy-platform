# Tasks

Ветка `claude/cards-fixes` от `claude/epochs-fixes`. Поток S3, изменение C12. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 CARD-01, §6 C12, §7.2 S3, §8 п. 4. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S3: правятся только `web/src/FullCard.tsx`, `web/src/CardPopup.tsx`, `web/src/styles/card.css`, `src/philograph/knowledge/cards.py`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Компоненты S0 (`StatusLegend`/`StatusMark`) и `web/src/api.ts` не правятся.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/reader-settings/` (MODIFIED «Связь настроек») и `specs/entity-cards/` (MODIFIED «Описание моделью»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый пункт C12 — требование или сценарий; инвариант API («нет `generated`-полей/строк») и инвариант DOM («нет меток `generated`») сформулированы нормативно

## 2. Сервер (разработчик)

- [x] 2.1 `src/philograph/knowledge/cards.py`: при `generation=false` сгенерированные утверждения не попадают в набор строк (разделы, выводы, «К кому относится», заблуждения), `description = null`, `description_pending = false`
- [x] 2.2 `src/philograph/knowledge/cards.py`: `legend`, `empty`, `sections`, `rows`, `inferred` и событие `knowledge.card.served` (`generation`, `rows`) считаются по отфильтрованным данным; сводка персоны без сгенерированных частей (`years_row = null`, если годы — сгенерированное утверждение)
- [x] 2.3 Серверные тесты `tests/knowledge/test_card_generation_off.py`: сценарий «Генерация выключена» и инвариант «в ответе нет `generated`-полей и строк» на всех типах

## 3. Клиент (разработчик)

- [x] 3.1 `web/src/FullCard.tsx`: при выключенной генерации `generated` не показывается в легенде и не рисуется сгенерированное описание (страховка к серверу)
- [x] 3.2 `web/src/CardPopup.tsx`: окно у упоминания не показывает сгенерированное описание при выключенной генерации
- [x] 3.3 Браузерный инвариант `tests/web/test_card_generation_off.py`: в карточке нет `[data-mark=generated]`, `[data-legend=generated]`, `[data-unverified=true]`

## 4. Проверки и приёмка

- [x] 4.1 Точечные прогоны: `pytest -q tests/knowledge/test_card_generation_off.py tests/web/test_card_generation_off.py` с TMP/TEMP в `.tmp/pwtmp`
- [x] 4.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.3 `cd web && npm run build`
- [ ] 4.4 Коммиты `wip(honor-generation-off-in-cards): …`
- [ ] 4.5 Вердикт судьи потока — вне этой сессии
