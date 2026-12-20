# Verification — impact-evaluation

> Роли совмещены в одной сессии (разработчик + тестировщик): субагенты недоступны. Тесты писал
> разработчик по спецификации дельт, прогоны и мутации — в этом журнале. Ветка
> `claude/impact-evaluation-apply`, база `claude/myth-cleanup` (7fef26f).
>
> Судья (4.1) — отдельный субагент; без его вердикта PR остаётся draft.

## Команды и сырой вывод

| Команда | Вывод |
|---|---|
| `pytest -q tests/evaluation/` | `45 passed` (17 прежних + 28 новых) |
| `pytest -q tests/evaluation/test_impact_evaluation.py` | `28 passed` |
| `pytest -q tests/assistant/ tests/llm/ tests/search/` | `137 passed` |
| `ruff check .` | `All checks passed!` |
| `ruff format --check .` | `984 files already formatted` |
| `lint-imports` | `Contracts: 3 kept, 0 broken.` |
| `python scripts/check_traceability.py` | `Требований с тестами: 480 из 480` |
| `python scripts/mutation_check.py --change impact-evaluation` | 3 мутации, все `да` (тест упал), код выхода 0 |
| `openspec validate impact-evaluation` | `Change 'impact-evaluation' is valid` |

Полный `pytest -q` не запускался: ~25 минут, ограничение машины. Затронутые пакеты
(`evaluation`, `assistant`, `llm`, `search`) прогнаны, всё зелёное.

## Сценарии и инварианты

Требования дельт покрыты тестами в `tests/evaluation/test_impact_evaluation.py`; маркеры
`@pytest.mark.req` сверяет `check_traceability.py` (480/480).

| Возможность | Требование | Тест |
|---|---|---|
| quality-evaluation | Режим онтологии в прогоне | `test_run_records_ontology_mode`, `test_compare_requires_single_variable_isolation` |
| quality-evaluation | Citation precision и recall | `test_citation_precision_recall_exact`, `test_citation_correctness_is_not_precision` |
| quality-evaluation | Correctness против эталона | `test_judge_correctness_against_reference`, `test_correctness_aggregated_in_metrics` |
| quality-evaluation | Метрики синтеза | `test_multi_source_coverage_missed_position`, `test_attribution_precision_drops_on_mixup` |
| quality-evaluation | Слепой судья | `test_blind_judge_hides_mode_and_shuffles`, `test_blinded_is_deterministic` |
| quality-evaluation | Калибровка судьи обязательна | `test_uncalibrated_judge_below_agreement`, `test_calibrated_judge_passes_threshold` |
| evaluation-datasets | Вид набора «вопросы синтеза» | `test_synthesis_dataset_kind`, `test_synthesis_draft_not_in_metrics` |
| evaluation-datasets | Золотые ссылки и атрибуции | `test_gold_citations_feed_precision_recall`, `test_gold_not_searchable` |
| impact-evaluation | Прогон недействителен при нарушении инварианта | `test_invariant_violation_marks_run_invalid`, `test_invalid_run_not_compared`, `test_violated_invariants_covers_refusal` |
| impact-evaluation | Атрибуция авторов не смешивается | `test_attribution_mixed_finding` |
| impact-evaluation | Разногласие сохраняется | `test_disagreement_lost_finding` |

Инварианты I-1…I-12: I-1, I-7 проверяются стендом (`violated_invariants`) и тестом
`test_invariant_violation_marks_run_invalid` / `test_violated_invariants_covers_refusal`;
I-3 и I-4 — синтез-метриками и событиями (`test_attribution_mixed_finding`,
`test_disagreement_lost_finding`); I-9 — `test_search_evaluator_queries_by_question_not_reference`
и прежним `test_reference_answers_not_searchable`; I-10 — калибровкой судьи; I-11 — правилом
изоляции сравнения. Остальные (I-2, I-5, I-6, I-8, I-12) уже покрыты прежними тестами
`tests/assistant/` (ссылки, «только по источникам», пометка сгенерированного, лицензии/регион,
повторимость поиска).

## События журнала

Каждый новый тест проверяет и вывод, и событие. События без PII и без текста вопросов —
только идентификаторы, имена авторов и агрегаты:

- `evaluation.invariant.violated` — `invariant`, `run_id` (тест `test_invariant_violation_marks_run_invalid`);
- `evaluation.compare.ontology_mode_mismatch` — `run_a`, `run_b` (тест `test_compare_requires_single_variable_isolation`);
- `evaluation.judge.uncalibrated` — `agreement`, `items` (тест `test_uncalibrated_judge_below_agreement`);
- `assistant.attribution.mixed` — `statement_id`, `attributed_to`, `correct_author` (тест `test_attribution_mixed_finding`);
- `assistant.disagreement.lost` — `statement_id`, `stance` (тест `test_disagreement_lost_finding`).

## Мутации

`python scripts/mutation_check.py --change impact-evaluation` — таблица:

| Требование | Мутация | Ожидаемый тест | Упал |
|---|---|---|---|
| Прогон недействителен при нарушении инварианта | citation-check-off | `test_invariant_violation_marks_run_invalid` | да |
| Золотые ссылки и атрибуции | reference-leak | `test_search_evaluator_queries_by_question_not_reference` | да |
| Калибровка судьи обязательна | judge-always-calibrated | `test_uncalibrated_judge_below_agreement` | да |

Мутации ломают код в `src/philograph/evaluation/runs.py` и `components.py` и падают на нужных
тестах; после прогона патчи откатываются (`git apply -R`), дерево чистое. Ключевые правила,
которые проверялись: отключение проверки ссылок (T-1 → I-1), подмена эталона в запрос поиска
(T-11 → I-9), «судья всегда калиброван» (T-18 → I-10).

## Снятие замечаний судьи (D1–D3)

- **D1** — `Evaluator.judge_pair(run_a, run_b, judge, ...)`: объединяет ответы обоих прогонов,
  детерминированно перемешивает (затравка `pair:<a>:<b>:<seed>`) и обезличивает, оценивает одним
  проходом; метрики и калибровка считаются раздельно по прогонам, порядок возвращается в
  `order`. Вызов — `python scripts/evaluate.py assistant <набор> --judge-pair RUN_A RUN_B`.
  Тест `test_judge_pair_blinds_and_separates_modes`: порядок детерминирован, режим не
  раскрывается, оба прогона оценены, вердикты не перепутаны.
- **D2** — тест `test_baseline_mode_skips_ontology_steps` (reason `steps_off` в базовом режиме) и
  `test_correctness_fragment_preserved` (фрагмент расхождения сохраняется в результате судьи).
- **D3** — калибровка расширена на `quality` (`judge_quality_agreement`, `judge_quality_items`,
  `judge_quality_kappa`), доля согласия по faithful осталась (`judge_agreement`); Cohen's κ —
  дополнительная метрика (`judge_kappa`, `judge_quality_kappa`). Тесты
  `test_calibration_covers_quality`, `test_calibration_reports_kappa`, `test_judge_kappa_in_metrics`.

## Открытые вопросы (владельцу)

- Пороги калибровки (`min_items=30`, `min_agreement=0.8`) и пороги прироста метрик — из
  design.md, сделаны настраиваемыми (`Evaluator.judge(..., min_items=, min_agreement=)`).
  Решение о пороге — по доле согласия; κ ≥ 0.6 теперь считается и показывается, но порог
  применяется к доле согласия.
- Синтез-метрики считаются по точному совпадению атрибуций судьи с золотом (после
  нормализации); вольный пересказ позиции моделью — задача реальной рубрики судьи, не кода.
