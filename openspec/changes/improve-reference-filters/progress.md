# Progress

## Кто ведёт

Одна сессия-субагент (`s6-assistant`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии.

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.4, 3.1–3.3, 4.1–4.4 закрыты. 4.5 — судья потока, вне сессии.

## Что сделано

- `web/src/reference/ReferencePage.tsx`: подпись фильтра «Источник» (`t.reference.sourceLabel`); группы названы по составу (`groupNames`) с подсказкой (`groupHints`); эпоха — одна ссылка справа, в мета-строке её нет; метка языка оригинала.
- `web/src/reference/types.ts`: подпись/язык названия в типе записи.
- `web/src/styles/reference.css`: ряд групп переносится на 1024, стрелки прокрутки удалены; описание всегда в одну строку; подпись «На карте» видна на 1024; стиль метки языка.
- `web/src/i18n/{ru,en}.ts`: аддитивные ключи `reference.sourceLabel`, `reference.groupNames`, `reference.groupHints`.

## Проверки (сырые результаты)

- `pytest -q tests/web/test_reference.py tests/web/test_reference_layout.py tests/web/test_reference_language.py` → `38 passed in 45.58s` (новые тесты раскладки — в `test_reference_layout.py`).
- `pytest -q tests/web/test_reference_layout.py tests/web/test_scope.py` → `10 passed in 9.36s` (после форматирования).
- `ruff check .` — All checks passed; `ruff format --check .` — 944 files already formatted.
- `lint-imports` — 3 kept, 0 broken; `python scripts/check_traceability.py` — 463 из 463; `cd web && npm run build` — собрано.
- API не менялся: параметр адреса `textbook` и счётчики прежние.

## Известные проблемы

- Остальные эпохи записи доступны только в подсказке и доступном имени ссылки, не отдельными ссылками: так строка остаётся одной (REF-05).
- На 1024 ряд групп занимает две строки; первая запись списка остаётся видимой (проверено `test_layout_fits_window`).

## Следующий шаг

Ревью, судья потока, PR draft.
