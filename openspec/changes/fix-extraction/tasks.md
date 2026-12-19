# Tasks

Ветка `claude/fix-extraction` от `claude/assistant-fixes`. Роли: разработчик и тестировщик
совмещены в одной сессии (субагенты недоступны), независимые ревью и судья не выполнялись —
записано в `progress.md`.

## 1. План

- [x] 1.1 `proposal.md`, `design.md` с разделом «Выбор решения», `tasks.md`, `progress.md`
- [x] 1.2 Дельты `ontology-extraction`, `ontology-registry`, `entity-naming`,
      `ontology-statements` (MODIFIED) и `service-runtime` (ADDED)

## 2. Разработчик

- [x] 2.1 Маркер абзаца `[P<n>]`: `Filling.prompt_data`, текст `ontology.extract`; тесты-парсеры
      маркера
- [x] 2.2 `proposed_type`: `OntologyRegistry.output_schema`, `Filling._schema`,
      `Filling._gateway_schema`, `Filling._item`, `Filling._store`; `type` опционален при
      `proposed_type`; подходящий тип не подменяется; предложение — в `type_proposals`
- [x] 2.3 Связи `child_of`, `parent_of`, `praised`, `predicted`, `conversed_with`, `recorded`,
      `practices` в `registry_data.RELATIONS`
- [x] 2.4 Рамочные имена: раздел `descriptive` в `naming_rules.yaml`, `naming.Rules`,
      `limits_for`; промпт про рамочные сущности и исторических лиц диалога
- [x] 2.5 Идемпотентность перекрытия: `Statements._attach` не дублирует подтверждение и
      атрибуцию
- [x] 2.6 `knowledge/worker.py` (фоновый цикл), `knowledge/main.py`; событие
      `knowledge.queue.failed`
- [x] 2.7 `ruff check .`, `ruff format --check .`, `lint-imports`,
      `python scripts/check_traceability.py`; `pytest -q tests/knowledge`

## 3. Тестировщик (совмещён с разработчиком)

- [x] 3.1 Сценарии дельт: сноска в абзаце, `proposed_type` без `type`, исторические лица
      диалога, рамочное имя, фоновый исполнитель, повтор перекрытия
- [x] 3.2 Нормативные тесты: схема реестра допускает `proposed_type`; связи с правильными
      концами; одинаковое подтверждение не дублируется; цикл исполнителя продолжается после
      сбоя
- [x] 3.3 `verification.md`: сырые прогоны и события

## 4. Независимые роли

- [ ] 4.1 Ревьювер: дифф против спецификации, архитектура, костыли, безопасность
- [ ] 4.2 Судья: независимый прогон и вердикт; PR остаётся draft

## 5. Требует владельца

- [ ] 5.1 Повторный прогон извлечения на стенде после правок и замер доли отбраковки. На 2026-12-20 не выполнено: последние успешные прогоны в живой базе датированы 2026-11-27, до правок 2026-12-12.
- [ ] 5.2 Чистка дублей подтверждений в уже записанной онтологии (отдельное изменение). На 2026-12-20 не выполнено: в базе 12 287 повторяющихся подтверждений и 13 941 повторяющаяся атрибуция.
