# Progress — impact-evaluation (фаза apply)

Ведёт: субагент `impact-evaluation-apply` (разработчик, роли совмещены — субагенты недоступны).
Ветка `claude/impact-evaluation-apply`, база `claude/myth-cleanup` (7fef26f).

## Статус задач

| Пункт | Статус | Примечание |
|---|---|---|
| 1.1 режим онтологии в прогоне и сравнение | готово | `ontology_mode` в settings, предупреждение `ontology_mode_mismatch` при нарушенной изоляции |
| 1.2 citation precision/recall, correctness, шаблоны судьи | готово | `evaluation.judge.correctness`, `evaluation.judge.synthesis` |
| 1.3 слепой судья | готово | `blinded()` + `Evaluator.judge`, без метки режима |
| 1.4 калибровка | готово | `agreement()` в `Evaluator.judge`, событие `evaluation.judge.uncalibrated` |
| 1.5 синтез-метрики | готово | в `assistant_metrics` через `synthesis_metrics()` |
| 1.6 `search_evaluator(extra_terms, priority)` | готово | |
| 1.7 вид `questions_synthesis` + золотые поля | готово | |
| 1.8 события журнала | готово | 4 события определены и пишутся |
| 2.1 сценарные тесты | готово | 23 теста в `tests/evaluation/test_impact_evaluation.py` |
| 2.2 нормативные тесты инвариантов | готово | I-1, I-3, I-4, I-7, I-9, I-10, I-11 новыми; остальные прежними |
| 2.3 мутации | готово | 3 мутации, `mutation_check.py --change impact-evaluation` → 0 |
| 2.4 verification.md | готово | сырые результаты прогонов и мутаций |
| 3.1–3.3 наборы и разметка | не начат | задачи владельца |
| 4.1 вердикт судьи | не начат | отдельный субагент; PR остаётся draft |

## Что сделано

Код в `src/philograph/evaluation/` (`runs.py`, `components.py`, `datasets.py`),
`src/philograph/prompts/__init__.py`, `scripts/evaluate.py`, `openspec/traceability.yaml`
(`impact-evaluation` в enforce). Тесты — `tests/evaluation/test_impact_evaluation.py`, мутации —
`tests/mutations/impact-evaluation/`.

Проверки (сырой вывод в `verification.md`): `pytest tests/evaluation` 39, `tests/assistant` 51,
`tests/llm tests/search` 85, `ruff check`/`format` чисто, `lint-imports` 3 kept, traceability
480/480, мутации 3/3. Полный `pytest` не гонялся (~25 мин).

## Следующий шаг

Push и draft-PR в `claude/myth-cleanup`; затем судья (4.1) прогоняет тесты и сверяет
`verification.md`. Наборы и разметка (3.x) — владелец.

## Известные проблемы и открытые вопросы

- Пороги калибровки (`min_items=30`, `min_agreement=0.8`) — из design.md, настраиваемые; решение
  о пороге — по доле согласия, Cohen's κ показывается как дополнительная метрика.
- Синтез-метрики сравнивают атрибуции судьи с золотом по точному совпадению (после
  нормализации); вольный пересказ — задача рубрики судьи.
- События `assistant.attribution.mixed` / `assistant.disagreement.lost` пишутся в фазе судьи
  (`Evaluator.judge`/`judge_pair`), а не в `Evaluator.run`, поскольку атрибуции появляются только
  после оценки судьёй.

## Замечания судьи (сняты до парного замера)

- D1 — парная оценка: `Evaluator.judge_pair` + `scripts/evaluate.py --judge-pair RUN_A RUN_B`;
  порядок детерминирован и возвращается, режим оценщику не раскрывается, метрики/калибровка
  раздельно по прогонам. Снято.
- D2 — тест `steps_off` базового режима и сохранение `correctness_fragment`. Снято.
- D3 — калибровка по `faithful` и `quality`, Cohen's κ дополнительно. Снято.

## Как проверить

```bash
pytest -q tests/evaluation/ tests/assistant/
python scripts/mutation_check.py --change impact-evaluation
python scripts/check_traceability.py
ruff check . && ruff format --check . && lint-imports
```
