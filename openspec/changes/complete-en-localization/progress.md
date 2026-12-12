# Progress

## Кто ведёт

Одна сессия-субагент (`s6-assistant`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии.

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.2, 3.1–3.3, 4.1–4.2, 5.1–5.4 закрыты. 5.5 — судья потока, вне сессии. 5.6 — остаток вне S6.

## Что сделано

- `src/philograph/knowledge/catalog.py`: `CatalogIndex.label_langs(lang)` и поле `label_lang` в элементе — язык показанного названия (из снимка), без новых запросов и с кэшем по языку.
- `web/src/reference/types.ts`, `ReferencePage.tsx`: метка `[data-label-lang]` «оригинал: RU» там, где язык названия не совпадает с языком интерфейса; доступное имя — `originalOf(name, code)`.
- `web/src/styles/reference.css`: стиль метки языка.
- `sources/catalog.yaml`: у двух анонимных статей убран автор-заглушка «Без подписи» → `authors: []` (интерфейс показывает локализованное «не указано»).
- `web/src/i18n/{ru,en}.ts`: аддитивные ключи `reference.original`, `reference.originalOf`.

## Проверки (сырые результаты)

- `pytest -q tests/knowledge/test_catalog_lang.py` → `2 passed in 1.09s`.
- `pytest -q tests/web/test_reference.py tests/web/test_reference_layout.py tests/web/test_reference_language.py` → `38 passed in 45.58s`.
- `pytest -q tests/knowledge/test_catalog.py tests/library/catalog/test_catalog.py tests/library/catalog/test_catalog_adapters.py` → `165 passed in 65.81s`.
- `python -m philograph.library.catalog validate` → `записей: 318 {"approved": 304, "rejected": 10, "draft": 4}; ошибок: 0, предупреждений: 6`.
- `ruff check .` — All checks passed; `ruff format --check .` — 944 files already formatted.
- `lint-imports` — 3 kept, 0 broken; `python scripts/check_traceability.py` — 463 из 463; `cd web && npm run build` — собрано.

## Известные проблемы (остаток)

- **Название лицензии** приходит из `sources/licenses.yaml` → `src/philograph/library/reading.py` → `web/src/LibraryPage.tsx` (файлы S2, вне исключительных файлов S6). Локализация по коду лицензии требует правки библиотеки: добавить `lang`/локализованные названия и отображать их в `LibraryPage`. Это остаток для S2; в спеке C27 зафиксировано правило «служебные строки локализованы, сущности — на языке оригинала с меткой».
- Кнопка темы (`Sidebar.tsx`, S1) уже показывает текущее значение; C27 проверяет это тестом и не правит чужой файл.
- Названия сущностей, эпох и трудов не переводятся: это данные (аудит §8 п. 7).

## Следующий шаг

Ревью, судья потока, PR draft; остаток по лицензии — в S2.
