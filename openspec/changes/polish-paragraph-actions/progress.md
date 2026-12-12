# Progress

## Кто ведёт

Сессия-прораб S1 (субагент `s1-reading`), DSH. Разработчик и тестировщик совмещены; ревью и
судья — за ведущим.

## Статус

| Пункт | Статус | Что сделано |
|---|---|---|
| 1.1–1.2 | готово | `proposal.md`, `design.md`, дельты `chapter-reading` и `assistant-dialog`, `tasks.md` |
| 2.1–2.3 | готово | тулбар над выделением, живая область копирования, постоянные приглушённые действия, стили |
| 3.1–3.4 | готово | `tests/web/test_reader_chrome.py`, регресс тулбара |
| 4.1–4.4 | готово | ruff, pytest затронутых модулей, `npm run build`, lint-imports, traceability |
| 5.1–5.3 | ожидает ведущего | ревью, журнал проверки, вердикт судьи |

## Следующий шаг

Ревью диффа и вердикт судьи. PR остаётся draft до «принято».

## Как проверить

```powershell
$env:TMP = 'C:\Users\Ivano\Desktop\ai-philosophy-platform\.tmp\pwtmp'; $env:TEMP = $env:TMP
pytest -q tests/web/test_reader_chrome.py tests/web/test_assistant_panel.py
cd web; npm run build
```

## Известные проблемы

- CLI `openspec` не установлен: артефакты заведены вручную.
