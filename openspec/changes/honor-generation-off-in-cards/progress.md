# Progress

## Кто ведёт

Одна сессия-субагент (`s3-cards`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии. Совмещение отмечено здесь по `docs/process/working-principles.md` (раздел 1).

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.3, 3.1–3.3, 4.1–4.4 закрыты. 4.5 — судья потока, вне сессии.

Коммиты ветки: спека — `27a545b`; реализация — `1265634` (сервер и клиент без сгенерированного); контрольные точки — `71fddaa`.

## Что сделано

- `src/philograph/knowledge/cards.py`:
  - при `generation=false` из набора утверждений до сборки карточки убираются утверждения со статусом `generated`: нет ни строк разделов, ни выведенных через них строк, ни сгенерированного описания, ни сгенерированных ролей/места/годов сводки;
  - заблуждения (`_misconceptions`) тоже не берут сгенерированные отвергнутые утверждения;
  - `legend`, `empty`, `sections`, `rows`, `inferred` считаются по отфильтрованным данным;
  - событие `knowledge.card.served` получило необязательное поле `generation` (`events.define(..., optional=("generation",))`), `rows` равен сумме строк ответа.
- `web/src/FullCard.tsx`: легенда не показывает `generated` при выключенной настройке; сгенерированное описание не рисуется даже если пришло.
- `web/src/CardPopup.tsx`: то же для окна у упоминания; сгенерированные утверждения не выбираются в «до двух» при выключенной генерации.
- Тесты: `tests/knowledge/test_card_generation_off.py` (4 теста, 18 параметров) — сценарии «Генерация выключена — без сгенерированного», «Карточка при выключенной генерации», инвариант API «нет `generated`-полей/строк» на всех типах; `tests/web/test_card_generation_off.py` — инвариант DOM «нет `[data-mark=generated]`, `[data-legend=generated]`, `[data-unverified=true]`».

## Проверки (сырые результаты)

- `pytest -q tests/knowledge/test_card_controls.py tests/knowledge/test_card_generation_off.py tests/web/test_card_controls.py tests/web/test_card_generation_off.py` — `27 passed in 13.37s`.
- `pytest -q tests/knowledge/test_card_generation_off.py tests/knowledge/test_card_controls.py tests/knowledge/test_cards_redesign.py tests/knowledge/test_cards_redesign_unit.py tests/knowledge/test_epoch_card_unit.py` — `207 passed in 78.35s`.
- `pytest -q tests/web/test_card_content.py tests/web/test_card_layout.py tests/web/test_card_controls.py tests/web/test_card_generation_off.py tests/web/test_reader_cards.py tests/web/test_status_legend.py tests/web/test_design_system.py --deselect tests/web/test_card_layout.py::test_card_on_map_in_three_sizes` — `118 passed, 1 deselected in 215.02s`.
- `ruff check .` — All checks passed; `ruff format --check .` — 916 files already formatted.
- `lint-imports` — 3 kept, 0 broken.
- `python scripts/check_traceability.py` — 463 из 463.
- `python -m philograph.library.catalog validate` — ошибок: 0.
- `cd web && npm run build` — собрано.

## Известные проблемы

- `tests/web/test_card_layout.py::test_card_on_map_in_three_sizes` падает и на базовой ветке без правок S3 (проверено `git stash` + пересборка: та же ошибка «Открыть карточку» не найдена в `.map-selected`). К C12/C13 не относится; в прогонах выше исключён через `--deselect`.
- Сохранённое описание со статусом «по источникам» (не моделью) при `generation=false` остаётся: настройка отключает описание **моделью**, а не текст из источника. Спека «Описание моделью» это допускает.

## Следующий шаг

Ревью, судья потока, PR draft.
