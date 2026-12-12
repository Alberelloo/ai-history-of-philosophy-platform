# Progress

- **Кто ведёт:** субагент `s4-map` (прораб S4, роли совмещены).
- **Ветка:** `claude/map-fixes`.
- **Статус:** фронтовая часть выполнена; артефакт polities — задача данных/ops (п. 6.1).

## Сделано

- `PolityStore.unavailable` и `retry()`; повтор ставит `pending` и просит текущий год.
- Бейдж `[data-geo-polities-note="unavailable"]` с «Повторить»; не влияет на раскладку.
- Подпись источника 12 px.

## Следующий шаг

- Данным/ops: собрать артефакт. Ревьюеру: сверить, что бейдж не перекрывает медальоны.

## Как проверить

- Стенд без `PHILOGRAPH_POLITIES_DB`: `/graph?view=globe&t=1650` — бейдж и повтор.
- `pytest -q tests/web/test_geo_polities.py -k no_artifact`.
