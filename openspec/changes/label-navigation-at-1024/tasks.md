# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend`. Поток S1, изменение C08.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C08, §7.2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `visual-design` (MODIFIED и ADDED),
  `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: READ-01 → требования и сценарии

## 2. Код (разработчик)

- [x] 2.1 `web/src/Sidebar.tsx`: порог закрепления с 1024, сдвиг содержимого только с 1280,
  постоянные подсказки у всех пунктов, объяснение отказа
- [x] 2.2 `web/src/ReaderPage.tsx`, `web/src/styles.css`: видимые подписи полосы оглавления и
  подсказки, полоса не шире 56px
- [x] 2.3 `web/src/i18n/{ru,en}.ts`: подсказка «Закрепить панель можно на экране шире…» для
  ширин меньше 1024 (правка существующего ключа — заявка S0)

## 3. Тесты

- [x] 3.1 `tests/web/test_reader_chrome.py`: на 1024 у пунктов есть подсказки, подписи не обрезаны
  (сценарий «Подписи с 1024»)
- [x] 3.2 `tests/web/test_reader_chrome.py`: на 1024 «Закрепить панель» включена и держит панель
  раскрытой (сценарий «Закрепление на 1024»)
- [x] 3.3 `tests/web/test_reader_chrome.py`: полоса подписана, ширина ≤ 56px (сценарий «Полоса
  подписана»)
- [x] 3.4 Обновить ожидания `tests/e2e/test_visual_design.py`: на 1024 закрепление действует
  (панель поверх), на 1280 и больше — со сдвигом

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_reader_chrome.py tests/web/test_reader_layout.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: порог закрепления в одном месте, сдвиг не включён на 1024, исключение
  названо в спеке
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
