# Verification

## Тестировщик (совмещён с разработчиком)

Ветка `claude/fix-extraction`. Роли тестировщика и разработчика совмещены: субагенты
недоступны. Тесты написаны по дельтам `openspec/changes/fix-extraction/specs`, не по коду;
вывод проверяется по базе и перехваченному запросу к шлюзу, журнал — по событиям.

### Сырые прогоны

Команда:

```bash
.venv/Scripts/python -m pytest -q tests/knowledge/test_extraction_pipeline.py
.venv/Scripts/python -m pytest -q tests/knowledge/test_filling.py tests/knowledge/test_reextract_fragments.py tests/knowledge/test_reextract_external.py tests/knowledge/test_external_extraction_unit.py tests/knowledge/test_reextract_prompt.py
.venv/Scripts/python -m pytest -q tests/knowledge/test_naming_unit.py tests/knowledge/test_entity_naming.py tests/knowledge/test_strategies_cover_spec_sets.py tests/knowledge/test_extraction_entities.py tests/knowledge/test_registry_entities.py tests/knowledge/test_statements.py
```

Итоги:

| Прогон | Строка итога |
|---|---|
| Новые тесты изменения (15) | `15 passed in 8.26s` |
| Извлечение: filling, фрагменты, внешний извлекатель, промпт (116) | `116 passed in 93.70s (0:01:33)` |
| Названия, реестр, утверждения, стратегии (319 + 1 skipped) | `319 passed, 1 skipped in 256.52s (0:04:16)` |
| Ответы внешнего извлекателя: items, review, runs, quotes (321) | `321 passed in 201.56s (0:03:21)` |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `960 files already formatted` |
| `python scripts/check_traceability.py` | `Требований с тестами: 464 из 464` |
| `lint-imports` | `Contracts: 3 kept, 0 broken` |
| `openspec validate fix-extraction` | `Change 'fix-extraction' is valid` (одно предупреждение о длине текста ADDED-требования) |

### Требование → тест → событие

| Требование (дельта) | Тест | Что проверено | Журнал |
|---|---|---|---|
| ontology-extraction «Фрагменты из нескольких абзацев», сценарий «Сноска не становится абзацем» | `test_extraction_pipeline.py::test_paragraph_marker_differs_from_footnote` | `passages` начинается `[P1] …[1]`, `[P3]` на месте; цитата со сноской привязана к абзацу 1 | нет `knowledge.extraction.dropped` |
| ontology-extraction «Структурированный вывод по реестру», «Новый тип без ложного enum» | `test_registry_schema_allows_proposed_type`, `test_soft_schema_does_not_require_type` | `required` без `type`; `anyOf`; `proposed_type` в свойствах; в мягкой схеме нет `enum` | — |
| то же | `test_proposed_type_without_type_is_stored` | утверждение записано с `influenced_by`, предложение `sibling_of` в `type_proposals` | `knowledge.registry.proposal` c `kind="relation"`, `code="sibling_of"` |
| то же | `test_proposed_type_keeps_fitting_general_type` | `studied_with` сохранён, `mentor_of` предложен | `knowledge.registry.proposal` |
| ontology-extraction «Проверка ответа по утверждениям», «Элемент без типа, но с предложением» | `test_element_without_type_and_without_proposal_is_dropped` | без `type` и `proposed_type` — отказ | `knowledge.extraction.dropped` `code="schema_item"` |
| ontology-registry «Типы связей в реестре», «Связи в схеме извлечения» | `test_new_relations_registered` | концы, семейства и `x-relations` для 7 связей | — |
| ontology-registry «Родство» | `test_kinship_statement_is_stored` | утверждение `child_of` записано между персонами | `knowledge.statement.created` с `type="child_of"` |
| entity-naming «Валидность названий сущностей», «Рамочная сущность» | `test_frame_entity_descriptive_name`, `test_frame_entity_over_limit_is_rejected` | 13 слов у `work` и 8 слов у `group` созданы; 17 слов — `sentence` | `knowledge.entity.created`; `knowledge.entity.rejected` `reason="sentence"` |
| ontology-extraction «Художественный текст», «Правила в промпте» | `test_prompt_allows_dialogue_persons_and_frame_entities` | в инструкции модели есть «историческими лицами», «рамочные сущности», прежнее правило о персонажах | — |
| ontology-statements «Объединение повторов», «Повтор из перекрытия» | `test_overlap_does_not_duplicate_evidence` | одно утверждение, одно подтверждение, одна атрибуция | одно `knowledge.statement.created`, одно `knowledge.statement.merged` |
| service-runtime «Фоновая обработка очереди в сервисе знаний», «Задача извлечения из очереди» | `test_background_worker_executes_knowledge_job` | задача взята фоновым потоком и `done` | `queue.job.started`, `queue.job.done`, `knowledge.queue.started` |
| service-runtime, «Сбой цикла не останавливает опрос» + инвариант | `test_worker_continues_after_failure`, `test_worker_loop_is_resilient` | после `RuntimeError` цикл берёт следующую задачу | `knowledge.queue.failed` с `reason="RuntimeError: db down"` |

### Мутационная проверка

Не выполнялась: в этой сессии роли совмещены, отдельного прогона мутаций не было. Пункт
остаётся за независимым тестировщиком/судьёй (4.1–4.2 `tasks.md`).

### Полный `tests/knowledge`

Полный прогон запускался, шёл больше 32 минут и был остановлен ведущим; результат обрыва не
считается итогом. В кэше упавших остались 7 тестов, все — вне затронутых файлов и с
окруженческими причинами (проверены точечно):

- `test_polities_build_spec.py` (5) и `test_polities_unit.py::test_artifact_path_with_special_chars` — `PermissionError: [WinError 32]` на временном SQLite-файле и `OSError: [WinError 123]` на имени с `?` (Windows не допускает такие имена);
- `test_wikidata.py::test_user_agent_without_operator_data_and_timeout` — локальный `git config user.name` (`Alberello`) входит в URL репозитория в User-Agent.

Эти тесты не касаются изменённых файлов и падают одинаково без правок `fix-extraction`.

### Непроверяемое и его проверяемая часть

- **Качество извлечения на живой модели** (сколько утверждений даёт фрагмент) — тестом не
  проверяется: тесты идут с фейковым провайдером. Проверяемая часть — формат запроса, схема,
  серверная проверка и запись. Замер на стенде — пункт 5.1 `tasks.md`.
- **`anyOf` во внешнем извлекателе** — поведение LLM вне нашего кода; проверяется только то,
  что схема задания содержит `proposed_type` и не требует `type` при нём.
