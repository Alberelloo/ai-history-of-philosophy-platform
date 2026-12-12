# Tasks

Ветка `claude/map-fixes` от `claude/library-fixes`. Поток S4, изменение C14.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C14, §7.2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `knowledge-graph` и
  `visual-design`, `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: MAP-01, MAP-06 → требования и сценарии

## 2. Код (разработчик)

- [x] 2.1 `web/src/map/layout.ts`: `layoutOptions(width)` и плотный режим
- [x] 2.2 `web/src/map/MapCanvas.tsx`, `web/src/styles/map-page.css`: класс узкой карты,
  подписи линз, формат годов
- [x] 2.3 `web/src/map/Overview.tsx`: те же поля, формат годов
- [x] 2.4 `web/src/map/MapPage.tsx`: «Карта на всю ширину» (сворачивание правой панели)
- [x] 2.5 `web/src/i18n/{ru,en}.ts`: ключи `map.wide`, `map.wideHint`, `map.narrow`, `map.year`
  (аддитивно, заявка S0)

## 3. Тесты

- [x] 3.1 `tests/web/test_map.py`: на 1024 подписи не выходят за карту, ось и рамка окна
  времени согласованы (сценарий «Узкая карта»)
- [x] 3.2 `tests/web/test_map.py`: кнопка «Карта на всю ширину» сворачивает панель, карта шире
  (сценарий «Карта на всю ширину»)
- [x] 3.3 `tests/web/test_map.py`: отрицательный год на оси — «N до н. э.» (сценарий «Формат
  годов»)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_map.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: один источник полей для карты и обзора, нет `window` в раскладке
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
