# Progress

Сессия: субагент `source-quality` (роль — разработчик, роли тестировщика/ревьювера/судьи
совмещены: глубина делегирования субагентов исчерпана, субагенты недоступны).

## Статус пунктов tasks.md

| Пункт | Статус | Примечание |
|---|---|---|
| 1.1–1.2 | сделан | proposal, design, дельты |
| 2.1–2.5 | сделан | код и тесты; 175 passed; ruff/lint-imports/traceability чисто |
| 3.1–3.3 | сделан | сценарные/нормативные тесты + мутации; verification.md |
| 4.1–4.3 | сделан | резервная копия; 23 из 23 опубликовано |
| 5.1 | сделан | отчёт `docs/audit/sources-quality-fix-2026-12-21.md` |
| 5.2 | в работе | коммит, push, PR |
| 6.1–6.2 | сделан (совмещены) | вердикт в verification.md |

## Итог по данным

published 304 → 327 (+23); structured 20 → 0; deferred 10 → 7; checked 1; без версии 2.
Остались: 7 deferred (плохой OCR), 1 checked (OpenStax, лицензия), 2 без версии (DOAJ).

## Известные проблемы

- `make_engine` (SQLite ATTACH) в пакетных скриптах иногда даёт «unable to open database file»
  на повторных открытиях — чтение данных шло прямым подключением к `stack.library.db` без
  ATTACH; штатный CLI (`catalog`) и скрипты `process_23.py`/`sync_inproc.py` используют
  `make_engine` и работают.
- Консоль Windows (cp1251) искажает кириллицу в выводе; данные в БД и файлах — в UTF-8, читаются
  корректно.

## Следующий шаг

Коммит, push ветки `claude/source-quality`, PR в `claude/myth-cleanup` (draft).
