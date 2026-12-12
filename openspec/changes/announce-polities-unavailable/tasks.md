# Tasks

Ветка `claude/map-fixes`. Поток S4, изменение C22. Аудит: §6 C22, проблема GLOBE-01.
Артефакт polities — отдельная задача данных/ops; в код фронта не входит.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `geo-timeline`, `tasks.md`,
  `progress.md`
- [x] 1.2 Самопроверка: GLOBE-01 → бейдж, повтор, кегль подписи

## 2. Код (разработчик)

- [x] 2.1 `geo/polities.ts`: `unavailable`, `retry()`, `pending` на повторе
- [x] 2.2 `geo/GlobeView.tsx`: бейдж «Исторические границы недоступны…» и «Повторить»
- [x] 2.3 `styles/map-geo.css`: бейдж, подпись источника не мельче 12 px
- [x] 2.4 `i18n/{ru,en}.ts`: ключи бейджа (аддитивно, S0)

## 3. Тесты

- [x] 3.1 `web/unit/geo/polities.test.ts`: 503 — `unavailable`, повтор просит текущий год
- [x] 3.2 `tests/web/test_geo_polities.py`: при 503 бейдж и «Повторить», повтор снова
  запрашивает слой (сценарий «Артефакта нет»)
- [x] 3.3 `tests/web/test_geo_polities.py`: подпись источника современного режима не мелкая
  (сценарий «Подпись источника»)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_geo_polities.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью: бейдж не влияет на раскладку медальонов, повтор не спамит
- [ ] 5.2 `verification.md`
- [ ] 5.3 Вердикт судьи

## 6. Данные/ops (вне S4)

- [ ] 6.1 Собрать и опубликовать артефакт `polities` (задача данных/ops; на фронт не влияет)
