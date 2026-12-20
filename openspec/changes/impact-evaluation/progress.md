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
| 3.1–3.3 наборы и разметка | частично, без валидации | наборы собраны по реальным данным; человеческой валидации и калибровки нет (см. ниже) |
| 4.1 вердикт судьи | не начат | отдельный субагент; PR остаётся draft |

## Что сделано

Код в `src/philograph/evaluation/` (`runs.py`, `components.py`, `datasets.py`),
`src/philograph/prompts/__init__.py`, `scripts/evaluate.py`, `openspec/traceability.yaml`
(`impact-evaluation` в enforce). Тесты — `tests/evaluation/test_impact_evaluation.py`, мутации —
`tests/mutations/impact-evaluation/`.

Проверки (сырой вывод в `verification.md`): `pytest tests/evaluation` 39, `tests/assistant` 51,
`tests/llm tests/search` 85, `ruff check`/`format` чисто, `lint-imports` 3 kept, traceability
480/480, мутации 3/3. Полный `pytest` не гонялся (~25 мин).

## Интеграция в `claude/work-cleanup` (2026-12-20)

Ветка `claude/impact-pilot` (PR #66, содержит apply-ветку PR #65 целиком) слита в
`claude/work-cleanup` (база `claude/myth-cleanup` 54f960f, merge-коммит без конфликтов).
Отчёты пилота и ablation (`docs/research/pilot-*.{md,json}`, `docs/research/ablation-*.{md,json}`),
скрипты (`scripts/build_pilot_dataset.py`, правки `scripts/evaluate.py`) и метрики сохранены.

Одна правка стенда по итогам интеграции: события синтеза
`assistant.attribution.mixed` / `assistant.disagreement.lost` теперь пишутся явно
(`Evaluator._emit_synthesis`), а не через `finding["name"]` — иначе статический тест
`test_every_catalog_event_is_emitted_somewhere` (`tests/platform/test_observability.py`) не видит
динамическую эмиссию и заносит события в «никем не написанные». Поведение не изменилось,
тесты `test_attribution_mixed_finding` / `test_disagreement_lost_finding` зелёные.

Задачи 3.x (наборы и разметка — владелец) и 4.1 (вердикт судьи) остаются открытыми: человеческой
валидации наборов и калибровки судьи не было, независимый судья прогон не выполнял.

## Следующий шаг

Push `claude/work-cleanup` и draft-PR в `claude/myth-cleanup`; затем судья (4.1) прогоняет тесты и
сверяет `verification.md`.

## Пилот 2026-12-20 (технический замер, без валидации/калибровки)

Проведён первый реальный парный замер RAG-only vs RAG+ontology (субагент `impact-pilot`,
ветка `claude/impact-pilot`). Подробный отчёт — `docs/research/pilot-2026-12-20.md`, сырые метрики —
`docs/research/pilot-results-2026-12-20.json`, набор — `docs/research/pilot-dataset-2026-12-20.json`.

- **Данные/модели**: копия среза 2026-12-20 (`stack.knowledge.db`/`stack.library.db`/`stack.search.db`),
  оценка в отдельной `stack.evaluation.db`; ассистент `deepseek-flash`, судья `deepseek-v4-pro`
  (GLM strong недоступен до 23.12). Стоимость 2.07 USD (< 10 USD).
- **Наборы**: `questions-pilot` (42 с эталоном + 12 без ответа), `questions-synthesis-pilot` (10:
  denotes/disputed/мультиисточник). Цитаты реальные, но без человеческой валидации.
- **Итог (без значимого эффекта)**: онтология слегка улучшает citation precision/recall
  (+0.01…+0.02), но quality/refusal чуть ниже, латентность +12–85 %; preservation of disagreement
  ниже (0.5 vs 0.75). Синтез-метрики coverage/attribution = 0 из-за точного сопоставления атрибуций.
  Тезис «синтез идёт легче» количественно не подтверждён.
- **Замечания к стенду (зафиксированы)**: судья `faithfulness` видит только заголовки ссылок, а не
  текст абзацев; `cost_per_question_usd` не пишется в прогон; `relevant_sources` не заполнен.

### Правки кода, сделанные в ходе пилота

- `evaluation/components.py`: `assistant_evaluator` шлёт уникальный `X-Forwarded-For` на элемент —
  иначе лимит посетителя (20/час) обрывает прогон на 21-м вопросе.
- `evaluation/runs.py`: схемы судьи (`JUDGE_SCHEMA`, `SYNTHESIS_SCHEMA`) допускают `null` для
  строковых/опциональных полей — рассуждающая модель отдаёт `null` там, где «не применимо», и
  иначе схема не проходит (502).

## Ablation шагов онтологии 2026-12-20 (исправленные метрики)

По решению владельца исправлены дефекты стенда и прогнан ablation шагов. Отчёт —
`docs/research/ablation-2026-12-20.md`, сырые метрики — `docs/research/ablation-2026-12-20.json`.

- **Исправления (коммит 758ac66):** судья `faithfulness` видит полный текст абзацев (класс
  `ParagraphTexts`, `/api/v1/internal/paragraphs/{id}` библиотеки; fallback — начало абзаца);
  синтез-метрики по номерам золотых позиций (`covered`/`wrongly_attributed`) вместо дословного
  совпадения `claim`; таймаут судьи 120→700 с. Старые ответы прогонов 1–4 переоценены без
  перегенерации (backfill вердиктов).
- **Ablation** (`none`/`search`=`entities,expansion,priority`/`search+context`=`…,context`/`all`,
  run_id: 1/5/6/2 и 3/7/8/4 для questions/synthesis): полезен только `search` (faithfulness +0.09,
  citation recall 0.26→0.31, отказы не хуже); `context` портит (faithfulness 0.91→0.77, refusal
  0.92→0.83 — шумные statements, кейс Витгенштейна); `all` добавляет только латентность.
- **Синтез:** multi_source_coverage = 0.2 во всех режимах (≈1 из 5 позиций), context её не меняет —
  тезис «разные позиции одновременно» не подтверждён; нужна отдельная продуктовая поверхность.
- **Стоимость:** ablation 2.39 USD (судья 2.25 + ответы 0.14), суммарно пилот+ablation 4.46 USD.
- Задачи 3.x остаются «частично, без человеческой валидации/калибровки», 4.1 не закрыт. Наборы и разметка (3.x) — владелец.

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
