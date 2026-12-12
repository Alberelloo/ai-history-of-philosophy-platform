# Progress

## Кто ведёт

Одна сессия-субагент (`s5-epochs`): роли совмещены. Судья — отдельный субагент вне сессии.

## Статус

Все пункты `tasks.md` до 4.3 закрыты; 4.4 — вне сессии.

## Что сделано

- `web/src/epochs/api.ts`: `epochDating()` — основная дата = самое позднее начало … самый ранний конец; нечёткие границы отдаются вариантами; исходная запись — только если отличается от основной.
- `web/src/epochs/EpochsPage.tsx`: `.epochs-details__range` — одна дата, `data-original` и `title` — исходная запись; `.epochs-details__variants` — «начало/конец уточняется: …»; «Источник даты: …» отдельной подписью; Wikidata — ссылкой из проверенного QID. У эпохи без датировки — «даты уточняются» (и в описании, и в списке «Без датировки»).
- `web/src/epochs/Timeline.tsx` + `web/src/styles/epochs.css`: полоса — `<button>`, `.epochs-span__fill { pointer-events: none }`, подпись растушёвки под лентой.
- `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи датировки (владелец S0).
- `tests/web/test_epochs.py`: «Основная дата и варианты», «ссылка на источник даты — только из проверенного QID», «Эпоха без датировки», инвариант «полоса — кнопка, заливка не перехватывает указатель».

## Проверки (сырые результаты)

- `pytest -q tests/web/test_epochs.py` — `58 passed in 91.73s`.
- `pytest -q tests/knowledge/test_epoch*.py tests/knowledge/test_context*.py` — `290 passed`.
- `ruff check .`, `ruff format --check .`, `lint-imports` (3 kept / 0 broken), `check_traceability.py` (463 из 463), `npm run build` — зелёные.

## Остаток (вне S5)

- Ссылка на **абзац** датировки (а не только Wikidata) требует нового поля `dating.evidence` в `GET /v1/epochs` и учёта региона в маршруте `knowledge/app.py`; `app.py` не закреплён за S5. Сейчас у источников без QID — подпись источника без ссылки. Задача для изменения-продолжения.
- Ссылка «Wikidata» у эпохи без `dating.wikidata` не строится (правильно), но проверить «источник даты = source» на живых данных с абзацами можно только после поля выше.

## Следующий шаг

Ревью, судья потока, PR draft.
