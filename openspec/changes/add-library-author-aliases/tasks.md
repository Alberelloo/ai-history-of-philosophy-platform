# Tasks

Ветка `claude/library-fixes` от `claude/reading-fixes`. Поток S2, изменение C10.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §3.1 (LIB-02), §6 C10, §7.2, §8 п. 2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `source-library` и
  `entity-naming`, `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: LIB-02 → требования и сценарии; выбранный вариант не нарушает границы
  сервисов

## 2. Код (разработчик)

- [x] 2.1 `web/src/sources.ts`: `authorAliases(query)` — вопросы к публичному API знаний,
  нормализация, кеш, деградация без исключений
- [x] 2.2 `web/src/LibraryPage.tsx`: повторный поиск по вариантам при пустом результате, слияние
  без повторов, подсказка оригинального написания, пояснение найденного варианта
- [x] 2.3 `web/src/i18n/{ru,en}.ts`: аддитивные ключи подсказки и пояснения (заявка S0, отмечено
  в `progress.md`)

## 3. Тесты

- [x] 3.1 `tests/web/test_library_aliases.py`: «Юм» находит книгу «David Hume»; запрос в поле не
  подменяется; пояснение варианта (сценарий «Юм находит книги David Hume»)
- [x] 3.2 `tests/web/test_library_aliases.py`: регистр и «е/ё» (сценарий «Регистр и ё»)
- [x] 3.3 `tests/web/test_library_aliases.py`: подстановка сохраняет вид и язык (сценарий
  «Подстановка сохраняет фильтры»)
- [x] 3.4 `tests/web/test_library_aliases.py`: онтология недоступна — подсказка, экран не падает
  (сценарий «Нет данных алиасов»)
- [x] 3.5 `tests/web/test_library_aliases.py`: варианты есть, книг нет — ложных результатов нет
  (сценарий «Ложных результатов нет»)
- [x] 3.6 Журнал: `library.sources.listed` с длиной запроса варианта (сценарий «Журнал»)
- [x] 3.7 `tests/web/test_library_reading.py`: пустой результат по-прежнему объясняется
  (сценарий «Пустой результат с подсказкой»)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_library_aliases.py tests/web/test_library_reading.py tests/library`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: библиотека не зависит от знаний, варианты не подменяют запрос, деградация
  видима читателю
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
