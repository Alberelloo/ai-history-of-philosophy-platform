# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend` (в ней S0). Поток S1,
изменение C02. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C02, §7.2.

Ограничения S1: правятся только файлы потока — `web/src/ReaderPage.tsx`, `ReaderToc.tsx`,
`ParagraphLink.tsx`, `Sidebar.tsx`, `AssistantPanel.tsx`, `SidePanel.tsx`,
`hooks/useTocLocation.ts`, `hooks/useReadingAnchor.ts`, `web/src/styles.css`,
`web/src/styles/notes.css`, `src/philograph/library/reading.py`. Чужие файлы не трогаются.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения» по трём критериям), дельта
  `specs/chapter-reading/spec.md` (ADDED), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый пункт LIB-01 — требование или сценарий; каждый THEN
  наблюдаем в DOM или помечен как интерфейсный результат без журнала

## 2. Код (разработчик)

- [x] 2.1 `web/src/ReaderPage.tsx`: помощник выбора главы обходом дерева в глубину; никакого
  запасного пути на `items[0].id`
- [x] 2.2 `web/src/ReaderPage.tsx`: признак автовыбора; при 404 автовыбора — ближайшее место без
  уведомления о переселении; книга без глав — честная ошибка «Глава не найдена»

## 3. Тесты

- [x] 3.1 `tests/web/test_reader_open.py`: книга с корневыми `chapter_id: null` открывается на
  первой вложенной главе, без уведомления «Главы по этой ссылке нет» (сценарий «Корневые пункты без
  главы»)
- [x] 3.2 `tests/web/test_reader_open.py`: автовыбор без сообщения о переселении (сценарий
  «Автовыбор без сообщения о переселении»)
- [x] 3.3 Регресс: `tests/web/test_reading_resilience.py` — сохранённое место по-прежнему с
  уведомлением

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_reader_open.py tests/web/test_reading_resilience.py` (TMP/TEMP —
  в рабочей папке)
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: правило выбора главы в одном месте, нет особых случаев по идентификатору
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
