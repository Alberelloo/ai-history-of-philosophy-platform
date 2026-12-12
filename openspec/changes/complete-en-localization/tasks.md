# Tasks

Ветка `claude/assistant-fixes` от `claude/cards-fixes`. Поток S6, изменение C27. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 SET-04, SET-05, §6 C27, §7.2 S6. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S6: правятся `src/philograph/knowledge/catalog.py`, `web/src/reference/**`, `sources/catalog.yaml`; `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Кнопка темы (`web/src/Sidebar.tsx`, S1) не правится: S1 уже вывел словесное значение, C27 это фиксирует и проверяет.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/visual-design/` (MODIFIED «Язык интерфейса»), `specs/entity-catalog/` (MODIFIED «Список справочника»), `specs/source-catalog/` (MODIFIED «Метаданные с сайта и правки человека»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: SET-04 — сценарии «Названия онтологии», «Полнота каталога», «Английский»; SET-05 — «Кнопка темы с текущим значением»

## 2. Сервер (разработчик)

- [x] 2.1 `src/philograph/knowledge/catalog.py`: `label_lang` в элементе справочника — язык показанного названия (кэш по `lang`, без новых запросов)
- [x] 2.2 Серверный тест `tests/knowledge/test_catalog_lang.py`: `label_lang=en` при английском названии, `label_lang=ru` без перевода

## 3. Данные и клиент (разработчик)

- [x] 3.1 `sources/catalog.yaml`: у анонимных статей пустой список авторов вместо «Без подписи»
- [x] 3.2 `web/src/reference/{types,ReferencePage}.tsx`, `web/src/styles/reference.css`: метка языка оригинала, когда `label_lang` не совпадает с языком интерфейса
- [x] 3.3 Тексты `web/src/i18n/ru.ts`, `en.ts` — аддитивные ключи языка оригинала

## 4. Тесты (тестировщик)

- [x] 4.1 `tests/web/test_reference_language.py`: на EN у записи без перевода видна метка «оригинал: RU», у переведённой — нет
- [x] 4.2 Проверка кнопки темы: доступное имя и подсказка называют текущую и следующую тему (тест в `tests/web/test_reference_language.py` или существующий тест навигации)

## 5. Проверки и приёмка

- [x] 5.1 Точечные прогоны `pytest -q tests/knowledge/test_catalog_lang.py tests/web/test_reference_language.py`
- [x] 5.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 5.3 `cd web && npm run build`
- [x] 5.4 Коммиты `wip(complete-en-localization): …`
- [ ] 5.5 Вердикт судьи потока — вне этой сессии
- [ ] 5.6 Остаток вне S6: локализация названия лицензии по коду в `sources/licenses.yaml` → `src/philograph/library/reading.py` → `web/src/LibraryPage.tsx` (файлы S2). Перенесено в `progress.md`.
