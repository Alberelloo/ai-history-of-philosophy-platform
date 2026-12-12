# Tasks

Ветка `claude/map-fixes`. Поток S4, изменение C24. Аудит: §6 C24, проблема GLOBE-03.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `geo-timeline`, `tasks.md`,
  `progress.md`
- [x] 1.2 Самопроверка: GLOBE-03 → год, подсказка, панель

## 2. Код (разработчик)

- [x] 2.1 `MapPage.tsx`: выбор в виде «Глобус» закрепляет текущий год
- [x] 2.2 `geo/GlobeView.tsx`: подсказка скрывается при выборе

## 3. Тесты

- [x] 3.1 `tests/web/test_geo_medals.py`: клик по медальону на 1685 не меняет год (сценарий
  «Клик по медальону»)
- [x] 3.2 `tests/web/test_geo_medals.py`: панель «Где в <год> году» и подсказка называют одно
  место (сценарий «Синхронность»)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_geo_medals.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью: год по умолчанию остаётся только для входа по ссылке
- [ ] 5.2 `verification.md`
- [ ] 5.3 Вердикт судьи
