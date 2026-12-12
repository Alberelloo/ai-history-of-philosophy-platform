# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend`. Поток S1, изменение C05.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C05, §7.2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `chapter-reading` и
  `assistant-dialog` (MODIFIED), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: READ-04, READ-05, READ-07 → требования и сценарии

## 2. Код (разработчик)

- [x] 2.1 `web/src/ReaderPage.tsx`: положение тулбара над первой строкой выделения, иначе под
  последней; живая область подтверждения копирования; сброс отметки через 1,5 с
- [x] 2.2 `web/src/styles.css`: постоянная приглушённая видимость `.copy-link` и `.ask-paragraph` с
  усилением по наведению и фокусу; тулбар без фиксированного `left: 50%`
- [x] 2.3 `web/src/i18n/{ru,en}.ts`: подпись живой области (используется существующий ключ
  `reader.copied`; новых ключей не нужно)

## 3. Тесты

- [x] 3.1 `tests/web/test_reader_chrome.py`: действия у абзаца видны без наведения, с подписями и
  подсказками (сценарий «Действия у абзаца видны»)
- [x] 3.2 `tests/web/test_reader_chrome.py`: живая область сообщает «Скопировано» (сценарий
  «Подтверждение копирования»)
- [x] 3.3 `tests/web/test_reader_chrome.py`: тулбар над выделением не пересекается со следующим
  абзацем на 1024 (сценарий «Панель не перекрывает следующий абзац»)
- [x] 3.4 Регресс: `tests/web/test_assistant_panel.py` (выделение и тулбар)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_reader_chrome.py tests/web/test_assistant_panel.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: положение тулбара по `getClientRects`, нет таймеров вместо синхронизации
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
