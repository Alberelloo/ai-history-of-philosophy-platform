# Progress

## Кто ведёт

Сессия-прораб S1 (субагент `s1-reading`), DSH. Разработчик и тестировщик совмещены; ревью и
судья — за ведущим.

## Статус

| Пункт | Статус | Что сделано |
|---|---|---|
| 1.1–1.2 | готово | `proposal.md`, `design.md`, дельта `visual-design`, `tasks.md` |
| 2.1–2.2 | готово | потолок 440px в `SidePanel` на экране чтения, `--panel` = фактическая ширина; закрытие кнопкой |
| 3.1–3.3 | готово | обновлены `test_reader_layout.py` и `test_card_layout.py`, регресс полоски |
| 4.1–4.4 | готово | ruff, pytest затронутых модулей, `npm run build`, lint-imports, traceability |
| 5.1–5.3 | ожидает ведущего | ревью, журнал проверки, вердикт судьи |

## Следующий шаг

Ревью диффа и вердикт судьи. PR остаётся draft до «принято».

## Как проверить

```powershell
$env:TMP = 'C:\Users\Ivano\Desktop\ai-philosophy-platform\.tmp\pwtmp'; $env:TEMP = $env:TMP
pytest -q tests/web/test_reader_layout.py tests/web/test_card_layout.py
cd web; npm run build
```

## Известные проблемы

- Документ `docs/design/features/reader-panels.md` (раздел 3, «Ширина панели») называет 576px на
  1024. Он не входит в файлы потока S1 и требует правки владельцем дизайна; в отчёте ведущему —
  заявка на обновление.
- CLI `openspec` не установлен: артефакты заведены вручную.
