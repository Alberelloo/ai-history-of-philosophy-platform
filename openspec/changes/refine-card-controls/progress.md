# Progress

## Кто ведёт

Одна сессия-субагент (`s3-cards`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии. Совмещение отмечено здесь по `docs/process/working-principles.md` (раздел 1).

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.2, 3.1–3.6, 4.1–4.2, 5.1–5.3 закрыты. 5.4 — судья потока, вне сессии.

Коммиты ветки: спека — `f1aaae4`; реализация — `ef63d40` (действия, фильтр, заглушка); контрольные точки — `71fddaa`.

## Что сделано

- `src/philograph/knowledge/cards.py`: таблица `ACTIONS` (по типу) и функция `actions_for`; ответ карточки получил поле `actions` (`{code, title, kind, target}`). У места — `map` («На карте», `kind=graph`, без рецепта) и `residents` («Кто здесь жил», `kind=section`, `target=residents`) только при непустом разделе; рецепты графа у места не показываются (`recipes` остаётся полем ответа, но в `actions` места их нет). У остальных типов `actions` — рецепты графа.
- `web/src/FullCard.tsx`: действия рисуются из `actions` (`graph` — `/graph/<id>[?recipe=…]`, `section` — раскрыть и прокрутить раздел); фильтр «Показывать только то, чего нет в учебнике» с пояснением `[data-card-filter-hint]`; при скрытии всех строк — `[data-card-filtered-empty]`; компактная заглушка `[data-card-portrait=empty]` (монограмма + «Изображений нет», высота 44px) вместо кадра 4:5.
- `web/src/CardPopup.tsx`: первое действие-переход вместо первого рецепта (у места — «На карте», ведёт на `/graph/<id>`).
- `web/src/styles/card.css`: стили компактной заглушки, пояснения фильтра и `[data-card-filtered-empty]`.
- `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `card.filterMissing`, `card.filterMissingHint`, `card.filterEmpty`, `card.actions` (владелец S0, отмечено).
- Тесты: `tests/knowledge/test_card_controls.py` (3) — действия места/идеи; `tests/web/test_card_controls.py` (5) — «Действия места», «Действия идеи», «Фильтр скрыл все строки» (два случая), «Компактная заглушка портрета».
- `tests/web/test_reader_cards.py::test_t16_portrait_gallery`: последний шаг «без изображений» обновлён под новый контракт C13 — `[data-card-portrait=empty]` вместо `.pg-portrait-gallery` (спека изменена, ожидание не ослаблено: проверяются монограмма, подпись, отсутствие галереи и высота ≤ 48px).

## Выбор по S0-компонентам

Легенда полной карточки остаётся `[data-card-legend]` с пунктами `[data-legend]`: это контракт `entity-cards` (сценарий «Одна легенда») и трёх браузерных наборов — `test_card_content.py`, `test_reader_cards.py`, `test_status_legend.py`. `StatusLegend` из S0 отдаёт `[data-status-legend]`/`[data-mark]`, поэтому замена сломала бы контракт, а не «встроила» компонент. Тексты легенды уже общий набор S0 (`t.card.legend = STATUS_LEGEND`), `StatusMark` используется в окне у упоминания (`CardPopup.tsx`). Остаток: расширить `StatusLegend` атрибутами `data-card-legend`/`data-legend` в S0, тогда S3 заменит локальный `Legend` без правки тестов.

## Проверки (сырые результаты)

- `pytest -q tests/knowledge/test_card_controls.py tests/knowledge/test_card_generation_off.py tests/web/test_card_controls.py tests/web/test_card_generation_off.py` — `27 passed in 13.37s`.
- `pytest -q tests/web/test_reader_cards.py` (в общем наборе карточек) — `118 passed, 1 deselected in 215.02s`; отдельно `test_t16_portrait_gallery` — `1 passed in 6.78s`.
- `ruff check .` — All checks passed; `ruff format --check .` — 916 files already formatted.
- `lint-imports` — 3 kept, 0 broken.
- `python scripts/check_traceability.py` — 463 из 463.
- `cd web && npm run build` — собрано.

## Известные проблемы и остаток

- `tests/web/test_card_layout.py::test_card_on_map_in_three_sizes` падает на базовой ветке без S3 (проверено `git stash` + пересборка). К C13 не относится; исключён из прогона.
- Заглушка портрета сделана в `FullCard.tsx`, а не в `PortraitGallery` (файл S0): при **ошибке загрузки** имеющегося портрета остаётся прежнее поведение галереи (монограмма и «Изображений нет» в кадре). Компактность нужна только для случая «портретов нет»; отдельный остаток для S0 — компактный fallback ошибки загрузки.
- CTX-04 («Дата и место» в карточке события) из S5 не входит в C13: это отдельная задача потока S3/бэклог, здесь не менялась.

## Следующий шаг

Ревью, судья потока, PR draft.
