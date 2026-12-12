# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend`. Поток S1, изменение C04.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C04, §7.2.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельта `visual-design` (MODIFIED),
  `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: READ-03 → требование и сценарии; каждый THEN наблюдаем (DOM/размеры)

## 2. Код (разработчик)

- [x] 2.1 `web/src/SidePanel.tsx`: на экране чтения в компактном режиме ширина
  `min(27.5rem, panelWidth)`, `--panel` равен фактической ширине
- [x] 2.2 Проверить явное закрытие полоски (кнопка «Свернуть») и неизменность колонки текста
  на 1024

## 3. Тесты

- [x] 3.1 `tests/web/test_reader_layout.py`: на 1024 развёрнутая панель ≤ 440px, закрытие кнопкой,
  колонка текста 62–68ch, горизонтальной прокрутки нет
- [x] 3.2 `tests/web/test_card_layout.py`: таблица ширин (1024 → 440), инвариант `> 448` для 1366 и
  1920, карточка на карте сохраняет ширину
- [x] 3.3 Регресс: `tests/web/test_assistant_layout.py` (полоска и панель)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_reader_layout.py tests/web/test_card_layout.py
  tests/web/test_assistant_layout.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: правило ширины не продублировано, `layout.ts` не изменён
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
