# Задачи

## Код и спецификация

- [x] 1. Дельта `entity-dating`: требование «Снятие отклонённого QID».
- [x] 2. `Statements.remove_imported` — удаление импортированных утверждений по атрибуции с пересчётом основных значений.
- [x] 3. `LifeDates.apply` — обработка `rejected`, `_unlink`, событие `knowledge.life_dates.unlinked`.
- [x] 4. Тесты `tests/knowledge/test_life_dates.py`: сценарии снятия, замены, проверенного, чужого QID и инвариант.
- [x] 5. `sources/person_qids.yaml` — шапка описывает `rejected`, записи трёх персон.
- [x] 6. Дельта `text-quality-check`: «Повторная оценка отложенной версии»; `Pipeline.recheck`, команда `catalog recheck`.
- [x] 7. Дельта `source-catalog`: «Публикация проверенной версии оператором»; `CatalogService.publish`, команда `catalog publish`.

## Данные стенда

- [x] 8. Сняты ошибочные QID и записаны корректные: Федр → Q554535, Феодор → Q712328, Эпикрат → снят (Q990056 неверен).
- [x] 9. Четыре `deferred`-источника вышли из отложенных и опубликованы (`catalog recheck`/`catalog decide`).
- [x] 10. Установлена причина двух `page_order`: дефект источника (сканы), не парсера.
- [x] 11. DOAJ (`introduction-to-philosophyweb-pdf`) опубликован штатной командой `catalog publish`.

## Проверки

- [x] 12. `pytest -q tests/knowledge/test_life_dates.py tests/knowledge/test_statements.py tests/library/test_quality.py tests/library/catalog/test_catalog.py` (119 passed), `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`, `catalog validate`, `openspec validate` (valid).
- [x] 13. `progress.md` с сырыми результатами и коммиты `wip(fix-data-defects): …`.

## Осталось (не в этом изменении)

- [ ] Пересобрать образы `library`, `worker`, `knowledge` из ветки: исправления проверки качества и команды `recheck`/`publish`/снятия QID развёрнуты на стенде копированием файлов в контейнеры.
- [ ] Независимый судья (субагенты на этой глубине делегирования недоступны).
