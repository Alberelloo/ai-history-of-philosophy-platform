# Tasks

Ветка `claude/reading-fixes` от `claude/unify-knowledge-status-legend`. Поток S1, изменение C03.
Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C03, §7.2.

Ограничения S1: только файлы потока (см. `progress.md`). Чужие файлы не трогаются.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `chapter-reading` и
  `visual-design` (MODIFIED), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка: каждый пункт READ-02/READ-06 — требование или сценарий; THEN наблюдаем в DOM

## 2. Код (разработчик)

- [x] 2.1 `web/src/ReaderPage.tsx`: слой у прямоугольника триггера, шапка с кнопкой закрытия,
  закрытие по Esc и щелчку вне, повторное нажатие, возврат фокуса, фокус на текущем пункте
- [x] 2.2 `web/src/styles.css`: положение и `max-height` слоя, шапка, пункты без маркеров списка и
  без синих подчёркнутых ссылок
- [x] 2.3 `web/src/i18n/ru.ts`, `en.ts`: подпись кнопки закрытия слоя (заявка на ключ S0)

## 3. Тесты

- [x] 3.1 `tests/web/test_reader_chrome.py`: закрытие по Esc, щелчку вне и повторному нажатию
  (сценарии «Закрытие слоя», «Повторное нажатие»)
- [x] 3.2 `tests/web/test_reader_chrome.py`: кнопка закрытия и возврат фокуса на триггер
- [x] 3.3 `tests/web/test_reader_chrome.py`: слой не пересекается с триггером (сценарий «Слой не
  перекрывает триггер») и оформлен без маркеров и подчёркивания (сценарий «Слой оглавления»)
- [x] 3.4 Регресс: `tests/e2e/test_reader_layout.py::test_toc_layer_marks_section` (если гоняется)

## 4. Проверки (разработчик)

- [x] 4.1 `ruff check .`, `ruff format --check .`
- [x] 4.2 `pytest -q tests/web/test_reader_chrome.py tests/web/test_reader_layout.py`
- [x] 4.3 `cd web && npm run build`
- [x] 4.4 `lint-imports`, `python scripts/check_traceability.py`

## 5. Ревью, тесты тестировщика, судья

- [ ] 5.1 Ревью диффа: закрытие и фокус без особых случаев по размеру окна, слой немодальный
- [ ] 5.2 `verification.md` с сырыми результатами прогонов
- [ ] 5.3 Вердикт судьи; PR остаётся draft до «принято»
