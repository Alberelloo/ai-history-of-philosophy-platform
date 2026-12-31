# Контролируемое включение semantic-only retrieval

## Зачем

На frozen core-v1 semantic-only H1 дал recall@5 **0.3228** против lexical **0.1929** (+0.1299, p=0.00005), hybrid RRF слабее semantic-only (0.2874). H5 answer-level: semantic-only ответил на **156/254** answerable против77/254 у lexical, negative refusal20/20 у обоих; conditional judge quality немного ниже на большем наборе (correctness0.8609 vs0.9227), но coverage-weighted correctness0.5287 vs0.2797. Онтологические сигналы поверх semantic не дали прироста. Нужно перенести проверенную semantic-only модель в shadow/staging без онтологии.

## Что меняется

- Продуктовый поиск получает режим semantic-only как кандидат в default после shadow-gate; онтологические priority/expansion запрещены к включению этим изменением.
- Векторы jina-v3 (dim1024) загружаются в штатную Qdrant-коллекцию батчами из проверенного индекса; id/chunk/payload совместимы с `VectorStore`, active/region/scope фильтры сохраняются.
- Для документов без вектора (в research-покрытии19366 long docs,4.90%) действует явный fail-open fallback на lexical; поиск не должен возвращать пустой результат только из-за отсутствия вектора.
- DirectML больше не используется как in-process единственный runtime: embedding-вычисления выносятся в отдельный стабильный CPU/batch worker или шлюз с checkpoint/retry; ошибки GPU не валят поиск.
- До production — shadow-прогон, latency/error/coverage отчёты; OpenSpec/изменение остаётся draft до прохождения R3.

## Capabilities

- `paragraph-search` (semantic-only mode / fail-open fallback).
- `paragraph-indexing` (bulk vector import, coverage manifest).
- `service-runtime` (stable embed worker, health/degradation).

## Impact

Меняет search/indexing/runtime и конфигурацию. Production не меняется до shadow-gate. Онтология/карточки/ассистентский контекст не включаются; H5-замеры AI-only, не человеческая валидация.
