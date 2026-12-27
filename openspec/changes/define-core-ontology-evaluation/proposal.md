# Замороженная оценка ядра онтологии

## Зачем

Прежние выводы об онтологии смешивали разные снимки корпуса, маленькие наборы (54+10), неполный semantic и меняющиеся условия. Для решения о ядре нужен замороженный набор вопросов, заранее объявленные метрики и одинаковый retrieval/answer baseline. Без этого нельзя отличить пользу ядра от дрейфа модели, корпуса или судьи.

## Что меняется

- Фиксируется `core-v1` golden suite: 241 answerable +13 comparison +20 negative controls; dev/heldout разделение зафиксировано, вопросы и gold-абзацы не меняются после просмотра результатов.
- Замораживаются H1–H5 и пороги: retrieval recall@5 (+0.05), факты Wikidata ≥95%, precision attributed positions ≥90% при agreement≥85%/abstain≤20%, coverage полемик ≥80%, answer-level noninferiority к RAG-only.
- Запрещено оценивать только успешные/не-отказанные ответы: coverage, refusal/negative controls и conditional judge metrics докладываются раздельно.
- Любое изменение набора/метрик — новая версия + отчёт, а не подгонка после результата.

## Capabilities

- `quality-evaluation` (новая версия протокола оценки ядра).
- Связано с `ontology-core` из `define-curated-ontology-core`.

## Impact

Добавляет reproducibility-контракт для будущих H1–H5 прогонов; не меняет production. Baseline W0.4 уже снят и является исходной точкой.
