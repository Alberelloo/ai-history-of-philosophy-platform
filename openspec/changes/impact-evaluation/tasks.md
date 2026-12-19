# Tasks

Фаза apply (реализация). Это изменение — планирование: спецификация и проектирование готовы,
код — в задачах ниже. Протокол исследования и метрики описаны в
`docs/research/evaluation-program.md`.

## 1. Оценочный стенд

- [ ] 1.1 `runs.settings` получает `ontology_mode`; `scripts/evaluate.py` читает режим из
  окружения и пишет его; сравнение прогонов с несовпадающими условиями — предупреждение
  `ontology_mode_mismatch` (вместе с `evaluation.compare.version_mismatch`).
- [ ] 1.2 Метрики citation precision/recall против `gold_citations`; correctness судьи против
  эталона; шаблоны `evaluation.judge.correctness` и `evaluation.judge.synthesis`.
- [ ] 1.3 Слепой судья: перемешивание и обезличивание ответов перед оценкой, детерминированный
  порядок.
- [ ] 1.4 Калибровка: подключить `agreement()` к прогону/отчёту; метрики судьи показываются с
  долей согласия; ниже порога — событие `evaluation.judge.uncalibrated`.
- [ ] 1.5 Синтез-метрики (multi-source coverage, attribution precision, preservation of
  disagreement, genesis correctness) в `assistant_metrics`.
- [ ] 1.6 `search_evaluator` принимает `extra_terms` и `priority`, чтобы мерить «поиск с
  онтологическим расширением».
- [ ] 1.7 Вид набора `questions_synthesis` и поля `gold_citations`/`gold_attributions` в
  `evaluation.datasets`.
- [ ] 1.8 События журнала: `evaluation.invariant.violated`, `assistant.attribution.mixed`,
  `assistant.disagreement.lost`, `evaluation.judge.uncalibrated`.

## 2. Тесты (тестировщик)

- [ ] 2.1 Сценарные тесты каждого нового требования (quality-evaluation, evaluation-datasets,
  impact-evaluation) с маркером `@pytest.mark.req`: проверка вывода и события журнала.
- [ ] 2.2 Нормативные (инвариант) тесты I-1…I-12 (таблица T-1…T-11 в
  `docs/research/evaluation-program.md`): ссылка была в контексте; нет ответа без опоры в
  «только по источникам»; атрибуция не смешивается; разногласие сохраняется; сгенерированное
  помечено; лицензии/регион; честный отказ; детерминизм; эталон не в поиске.
- [ ] 2.3 Мутационные проверки ключевых правил: отключить проверку ссылок (должно падать T-1),
  подменить эталон в индексе (должно падать T-11), некалиброванный судья (должно падать T-18).
- [ ] 2.4 `verification.md` с сырыми результатами прогонов и мутаций.

## 3. Наборы и разметка (владелец)

- [ ] 3.1 Первый набор вопросов ассистента с эталонами и вопросы-без-ответа (совпадает с
  `pilot-evaluation` 1.1).
- [ ] 3.2 Синтез-набор из онтологии по `docs/research/ontology-evidence.md`, разметка человеком
  (золотые позиции, атрибуции, разногласия, путь генезиса).
- [ ] 3.3 Калибровочная выборка ≥ 30 ответов с независимой ручной разметкой судьи и эксперта.

## 4. Вердикт (судья)

- [ ] 4.1 Независимый судья прогоняет тесты 2.1–2.3, сверяет `verification.md` и ставит вердикт;
  без вердикта PR остаётся в draft.
