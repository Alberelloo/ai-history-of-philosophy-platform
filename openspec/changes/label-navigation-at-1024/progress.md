# Progress

## Кто ведёт

Сессия-прораб S1 (субагент `s1-reading`), DSH. Разработчик и тестировщик совмещены; ревью и
судья — за ведущим.

## Статус

| Пункт | Статус | Что сделано |
|---|---|---|
| 1.1–1.2 | готово | `proposal.md`, `design.md`, дельта `visual-design` (MODIFIED + ADDED), `tasks.md` |
| 2.1–2.3 | готово | закрепление с 1024 (поверх), подсказки всех пунктов, подписи полосы, правка подсказки |
| 3.1–3.4 | готово | `tests/web/test_reader_chrome.py`; обновлены ожидания `tests/e2e/test_visual_design.py` |
| 4.1–4.4 | готово | ruff, pytest затронутых модулей, `npm run build`, lint-imports, traceability |
| 5.1–5.3 | ожидает ведущего | ревью, журнал проверки, вердикт судьи |

## Следующий шаг

Ревью диффа и вердикт судьи. PR остаётся draft до «принято».

## Как проверить

```powershell
$env:TMP = 'C:\Users\Ivano\Desktop\ai-philosophy-platform\.tmp\pwtmp'; $env:TEMP = $env:TMP
pytest -q tests/web/test_reader_chrome.py tests/web/test_reader_layout.py
cd web; npm run build
```

## Известные проблемы

- Закрепление на 1024–1279 держит панель раскрытой поверх содержимого: сдвиг невозможен без
  нарушения меры колонки 62ch. Это названо в спеке и требует подтверждения владельца UX.
- Правка подсказки в `web/src/i18n/{ru,en}.ts` (файл S0) — заявка владельцу S0.
- CLI `openspec` не установлен: артефакты заведены вручную.
