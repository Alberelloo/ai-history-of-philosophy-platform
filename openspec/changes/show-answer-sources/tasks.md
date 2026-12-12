# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend`. Поток S1, изменение C06.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C06, §7.2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `assistant-dialog` (ADDED и
  MODIFIED) и `answer-grounding` (MODIFIED), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: ASST-02, ASST-03, READ-08 → требования и сценарии

## 2. Код (разработчик)

- [x] 2.1 `web/src/AssistantPanel.tsx`: индекс `paragraph_id → номер`, список источников под
  завершённым ответом (книга, глава, фрагмент, ссылка), счётчик «найдено / использовано»
- [x] 2.2 `web/src/AssistantPanel.tsx`: обрезка фрагмента по границе слова с «…», полный фрагмент
  в подсказке; строка итога без двусмысленного счётчика
- [x] 2.3 `web/src/styles.css`: оформление списка источников
- [x] 2.4 `web/src/i18n/{ru,en}.ts`: «Источники ответа» и счётчик (заявка на ключи S0)

## 3. Тесты

- [x] 3.1 `tests/web/test_assistant_sources.py`: список под ответом — книга, глава, фрагмент,
  ссылка (сценарий «Список под ответом»)
- [x] 3.2 `tests/web/test_assistant_sources.py`: один абзац — одна строка и один номер
- [x] 3.3 `tests/web/test_assistant_sources.py`: обрезка с «…» и полный фрагмент в подсказке
- [x] 3.4 `tests/web/test_assistant_sources.py`: счётчик «найдено / использовано»
- [x] 3.5 Регресс: `tests/web/test_assistant_panel.py`, `tests/web/test_assistant_dialogs.py`

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_assistant_sources.py tests/web/test_assistant_panel.py
  tests/web/test_assistant_dialogs.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: список и нумерация из одного индекса, счётчик не подменяет найденное
  использованным
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
