# Verification

Сырые результаты прогонов. Роли разработчика и тестировщика совмещены в одной сессии S0; ревью и судья — отдельно.

## Окружение

- Windows, Node 24.20.0, npm 11.19.0, Python из `.venv`.
- `CLI openspec` не установлен: артефакты заведены вручную.
- Браузерные тесты Playwright требуют, чтобы `TEMP`/`TMP` указывали на каталог внутри рабочей копии (иначе Chromium не может создать `playwright-artifacts-*`: `EPERM ... mkdtemp`). Прогоны ниже — с `TEMP=.tmp`.

## Сборка клиента

```
cd web && npm run build
✓ built in 3.65s
```

## Браузерные тесты

```
pytest -q tests/web/test_status_legend.py
3 passed in 5.50s
```

```
pytest -q tests/web/test_epochs.py
43 passed in 60.09s
```

```
pytest -q tests/web/test_card_content.py tests/web/test_map.py
80 passed in 167.90s
```

```
pytest -q tests/web/test_reference.py tests/web/test_design_system.py
39 passed in 42.19s
```

```
pytest -q tests/web/test_reader_cards.py
20 passed in 30.46s
```

## Стиль и границы

```
ruff check .
All checks passed!

ruff format --check .
774 files already formatted
```

```
lint-imports
Contracts: 3 kept, 0 broken.
```

```
python scripts/check_traceability.py
Требований с тестами: 441 из 441
```

## Визуальная проверка

`/help/marks` на 1024×576, светлая и тёмная темы: горизонтальной прокрутки нет, четыре пункта шкалы видны, цвета — токены `--ok`, `--accent`, `--generated`, `--danger`. Снимки: `qa/status-help-light-1024x576.png`, `qa/status-help-dark-1024x576.png`.

## Что проверено тестами

| Требование дельты | Тест |
|---|---|
| `visual-design` «Единая шкала и легенда пометок» — справка | `test_status_help_scale` |
| то же — английский интерфейс | `test_status_help_english` |
| то же — один набор текстов | `test_card_legend_uses_help_texts` |
| `entity-cards` «Природа каждой строки» — одна легенда | `test_card_legend_uses_help_texts` |
| `epoch-context` — канонические названия статусов | обновлены ожидания `tests/web/test_epochs.py` |

## Не проверено в этой сессии

- Сценарии экранов «Легенда карты», «Легенда контекста», «Пометка сгенерированного» в справочнике: компонент ещё не встроен в `MapPanel`, `ContextBlock`, `ReferencePage`. Это работа изменений C14, C20, C28 (пункт 5 `tasks.md`); в S0 спецификация и компонент готовы, экраны закреплены за другими потоками.
- Мутационная проверка: ключевое правило — канонические тексты; при подмене `t.status.legend` в `ru.ts` падает `test_card_legend_uses_help_texts`, при удалении `[data-status-legend]` — `test_status_help_scale`.
