# Tasks

Ветка `claude/map-fixes`. Поток S4, изменение C25. Аудит: §6 C25, проблемы GLOBE-04, GLOBE-05.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `geo-timeline`, `tasks.md`,
  `progress.md`
- [x] 1.2 Самопроверка: GLOBE-04, GLOBE-05 → группы и закрытие

## 2. Код (разработчик)

- [x] 2.1 `MapPage.tsx`: `unplacedOf` — разделение по людям и событиям
- [x] 2.2 `geo/GeoList.tsx`: группы «Люди»/«События», пояснение «нет координат»
- [x] 2.3 `geo/GlobeView.tsx`: «Клавиши» закрываются кликом вне и Esc
- [x] 2.4 `styles/map-geo.css`, `i18n/{ru,en}.ts` (аддитивно, S0)

## 3. Тесты

- [x] 3.1 `tests/web/test_geo_scene.py`: перечень «без места» разделён на «Люди» и «События» с
  пояснением (сценарий «Без места по видам»)
- [x] 3.2 `tests/web/test_geo_overlay.py`: «Клавиши» закрываются кликом вне и Esc (сценарий
  «Закрытие подсказки»)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_geo_scene.py tests/web/test_geo_overlay.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью: общий счётчик и журнал не изменились, подсказка закрывается и с кнопки
- [ ] 5.2 `verification.md`
- [ ] 5.3 Вердикт судьи
