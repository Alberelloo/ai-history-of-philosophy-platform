# Verification

Роли совмещены в одной сессии: субагенты `coder`/`tester`/`reviewer`/`judge` на этом уровне недоступны. Разработчик, тестировщик и судья — один агент; каждый раздел начат с чистого чтения спецификации, диффа и вывода команд.

## Тестировщик

### Сценарные и нормативные тесты изменения

Команда:

```text
.venv\Scripts\python.exe -m pytest -q tests/knowledge/test_myth_cleanup.py tests/knowledge/test_reextract_prompt.py
.....................                                                    [100%]
21 passed in 4.60s
```

Покрытие:

| Требование | Вид | Тест |
|---|---|---|
| ontology-migration / Снятие по решению оператора | scenario «Снятие мифологической персоны» | `test_myth_cleanup.py::test_retire_mythological_person` |
| ontology-migration / Проверка списка и сухой прогон | scenario «Сухой прогон» | `test_myth_cleanup.py::test_retire_dry_run_changes_nothing` |
| ontology-migration / Проверка списка и сухой прогон | scenario «Отказ до изменений» | `test_myth_cleanup.py::test_retire_refuses_whole_list_before_changes`, `test_retire_refuses_invalid_entity` |
| ontology-migration / Журнал снятия оператором | scenario «Журнал снятия» | `test_myth_cleanup.py::test_journal_has_no_names_and_two_entities_share_run` |
| ontology-migration / Откат снятия оператором | scenario «Откат снятия» | `test_myth_cleanup.py::test_rollback_restores_retired_person` |
| ontology-migration / Инвариант снятия оператором | invariant «Снятие не удаляет строки…» | `test_myth_cleanup.py::test_retire_invariant_rows_and_reasons` |
| ontology-migration / Инвариант снятия оператором | invariant «Снятая сущность не показывается…» | `test_myth_cleanup.py::test_retired_person_hidden_from_mentions_and_context` |
| ontology-extraction / Художественный текст | scenario «Правила в промпте» | `test_reextract_prompt.py::test_prompt_rules_reach_the_model`, `test_prompt_excludes_mythological_and_fictional_persons`, `test_prompt_rules_in_external_task` |

### Команда оператора (настоящий процесс, stderr-журнал)

```text
.venv\Scripts\python.exe -m pytest -q tests/knowledge/test_operator_commands_journal.py -k "retire or migrate"
.....                                                                    [100%]
5 passed, 10 deselected in 10.81s
```

Журнал настоящей команды `retire` на стенде (stderr, сокращено):

```text
{"event": "knowledge.entity.retired", "entity_id": "e_f0f0525fac2d", "type": "person", "reason": "not_historical", "run_id": "ret_fb00721480d0"}
...
{"event": "knowledge.entities.retired", "run_id": "ret_fb00721480d0", "reason": "not_historical", "retired": 5, "dry_run": false}
{"event": "knowledge.entity.retired", "entity_id": "e_3a0002534e52", "type": "person", "reason": "not_a_person", "run_id": "ret_8b6d8f6b1e83"}
{"event": "knowledge.entities.retired", "run_id": "ret_8b6d8f6b1e83", "reason": "not_a_person", "retired": 1, "dry_run": false}
```

### Снятие на стенде

- `ret_fb00721480d0`, `not_historical`: Зевс `e_f0f0525fac2d`, Ганимед `e_218b2e4af794`, Сивилла `e_0cf5812f5c49`, Терпсихора `e_792514951575`, Паламед `e_58b0ced71a05`.
- `ret_8b6d8f6b1e83`, `not_a_person`: Лаконец `e_3a0002534e52`.
- До: 32 персоны действующие. После: 26 действующих, 6 снятых; строки и утверждения на месте.
- `GET /v1/catalog?q=Зевс` — `items: []`; `GET /v1/entities/e_f0f0525fac2d/card` — 404 `entity_not_found`.
- `knowledge.run_actions`: по одной отметке `run` и одному действию `retire` на сущность (8 строк).

### Полный прогон пакета

```text
.venv\Scripts\python.exe -m pytest -q tests/knowledge
14 failed, 2460 passed, 1 skipped in 1625.08s (0:27:05)
```

**Все 14 падений воспроизводятся на базовой ветке `claude/fix-extraction` (HEAD `f0e39f9`) в отдельном worktree без изменений этого PR.** Подтверждение: `test_retired_unit::test_migration_9…`, `test_portraits::test_migration_7…`, `test_reply_items_unit::test_gateway_schema_soft`, `test_invalid_name_external::test_context_candidate_written_iff_name_valid`, `test_wikidata::test_user_agent…`, `test_entity_merge::test_preservation_and_undo`, `test_polities_build_spec::test_failed_build_keeps_artifact`, `test_polities_build_spec::test_antimeridian_ring_is_build_error[ring2–5]`, `test_polities_unit::test_artifact_path_with_special_chars` — на базовой ветке те же падения.

Причины падений вне изменения:

- тесты миграций ждут последнюю версию 10, а в HEAD уже есть миграция 11 (`f0e39f9`);
- `test_gateway_schema_soft` ждёт прежний порядок `required` мягкой схемы (изменён в `fix-extraction`);
- `test_invalid_name_external` ждёт `invalid_name` для длинного названия `event`, а правило в HEAD его пропускает;
- `test_entity_merge` — ранее известный дефект сохранения подтверждений при слиянии;
- `test_polities_*` — блокировка файлов и недопустимые имена каталогов на Windows;
- `test_wikidata` — строка User-Agent содержит имя пользователя из `git config` (`Alberello`).

## Судья

Независимый проход: прочитаны дельты `ontology-migration`/`ontology-extraction`, дифф `ontology_migrate.py`, `prompts/__init__.py`, тестов; самостоятельно прогнаны `test_myth_cleanup.py`, `test_reextract_prompt.py`, `test_operator_commands_journal.py -k "retire or migrate"`, `ruff`, `lint-imports`, `check_traceability.py`. Вывод системы на стенде проверен отдельно: снятые не видны в справочнике и карточке, `run_actions` содержит 8 записей, активных персон 26.

Вердикт: **принято** для требований изменения. Подгонки не найдено: ожидания тестов взяты из дельты (закрытый перечень причин, точные поля событий, откат к исходному дампу), а не из фактического вывода. Остаточные падения полного пакета — базовые, не от изменения; вынесены в `progress.md` как известные.
