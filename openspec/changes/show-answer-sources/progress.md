# Progress

## Кто ведёт

Сессия-прораб S1 (субагент `s1-reading`), DSH. Разработчик и тестировщик совмещены; ревью и
судья — за ведущим.

## Статус

| Пункт | Статус | Что сделано |
|---|---|---|
| 1.1–1.2 | готово | `proposal.md`, `design.md`, дельты `assistant-dialog` и `answer-grounding`, `tasks.md` |
| 2.1–2.4 | готово | общая нумерация ссылок, список источников под ответом, счётчик, обрезка с «…», стили, ключи |
| 3.1–3.5 | готово | `tests/web/test_assistant_sources.py`, регресс панели ассистента |
| 4.1–4.4 | готово | ruff, pytest затронутых модулей, `npm run build`, lint-imports, traceability |
| 5.1–5.3 | ожидает ведущего | ревью, журнал проверки, вердикт судьи |

## Следующий шаг

Ревью диффа и вердикт судьи. PR остаётся draft до «принято».

## Как проверить

```powershell
$env:TMP = 'C:\Users\Ivano\Desktop\ai-philosophy-platform\.tmp\pwtmp'; $env:TEMP = $env:TMP
pytest -q tests/web/test_assistant_sources.py tests/web/test_assistant_panel.py
cd web; npm run build
```

## Известные проблемы

- Ключи «Источники ответа» и счётчик добавлены в `web/src/i18n/{ru,en}.ts` (файлы S0) — заявка
  владельцу S0 в отчёте ведущему.
- CLI `openspec` не установлен: артефакты заведены вручную.
