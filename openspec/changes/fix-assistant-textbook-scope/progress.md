# Progress

## Кто ведёт

Одна сессия-субагент (`s6-assistant`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии. Совмещение отмечено здесь по `docs/process/working-principles.md` (раздел 1).

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.3, 3.1–3.2, 4.1–4.4 закрыты. 4.5 — судья потока, вне сессии.

## Что сделано

- `web/src/scope.tsx`: область переключателя — `textbook`, иначе `currentSource`; `checked` показывает сохранённое значение; `disabled` только без книги и с подсказкой «Сначала выберите учебник в библиотеке»; подсказка «Область: открытая книга / все источники. Влияет на карточки, граф и ответы ассистента»; доступная подпись `[data-scope-area]`, маркер `[data-scope-book]`.
- `web/src/AssistantPage.tsx`: строка `[data-assistant-scope]` объясняет область; панель получает `sourceId` текущей книги только при включённом режиме (выключенный режим не меняет запрос).
- `web/src/i18n/{ru,en}.ts`: аддитивные ключи `scope.areaAll/areaOpenBook/affects`, `assistantPage.scope*`.
- Почему без названия книги: название — данные на языке оригинала; в EN-интерфейсе оно нарушило бы инвариант `tests/web/test_assistant_page.py::test_t36…` (нет кириллицы в интерфейсе). Подпись области обобщённая, название книги видно в чтении.

## Проверки (сырые результаты)

- `pytest -q tests/web/test_scope.py tests/web/test_settings_modes.py` → `8 passed in 5.31s`.
- `pytest -q tests/web/test_scope.py tests/web/test_assistant_page.py` → `13 passed in 15.23s` (включая EN-инвариант T36).
- `pytest -q tests/web/test_assistant_page.py tests/web/test_assistant_panel.py tests/web/test_assistant_layout.py tests/web/test_assistant_dialogs.py tests/web/test_reference_paging.py` → `54 passed` после правки подписи области (первый прогон: 1 failed — кириллица в подсказке; исправлено).
- `ruff check .` — All checks passed; `ruff format --check .` — 944 files already formatted.
- `lint-imports` — 3 kept, 0 broken.
- `python scripts/check_traceability.py` — 463 из 463.
- `cd web && npm run build` — собрано.

## Известные проблемы

- На `/assistant` в режиме «только учебник» серверная цепочка `other_authors` исключает `source_id` из поиска: на странице раздела это может отсечь открытую книгу. Файл `src/philograph/assistant/` вне исключительных файлов S6; остаток для потока, владеющего ассистентом.
- Язык оригинала названия книги в подписи не выводится (см. выше) — это осознанно.

## Следующий шаг

Ревью, судья потока, PR draft.
