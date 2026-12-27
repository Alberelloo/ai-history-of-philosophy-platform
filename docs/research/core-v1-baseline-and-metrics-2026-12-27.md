# Core-v1: замороженный протокол метрик и RAG-only retrieval baseline

**Дата:** 27.12.2026. **Статус:** W0.4a — retrieval baseline готов; answer-level H5 baseline ещё не снят.
**Снимок:** `sources-all/.stack/core-v1-2026-12-27` (read-only, SHA-256 в `core-v1-snapshot-manifest-2026-12-27.json`).
**Золотой набор:** `core-v1-gold-questions.v1.jsonl` (241), `core-v1-comparison-questions.jsonl` (13), `core-v1-negative-controls.jsonl` (20). Splits: dev 203, heldout 51 answerable; 16/4 negative. Hash-и и состав — `core-v1-gold-suite.meta.json`.

## 1. Замороженные определения метрик

| ID | Основная метрика | Формула / порог |
|---|---|---|
| **H1** | Retrieval recall@5 (основной), recall@10 / MRR / hit@5 — вторичные | Для каждого answerable-вопроса: доля gold paragraphs, попавших в top-k, усреднённая по вопросам; MRR — обратный ранг первого релевантного абзаца. Callback: средний recall@5 должен вырасти **≥ +0.05 абсолютно** относительно baseline на том же снимке/золоте. Основной подтверждающий тест — парный (вопрос-в-вопрос) permutation/bootstrap с фиксированным seed; primary — все 254, heldout — контроль воспроизводимости, не подгонка. |
| **H2** | Fact support against Wikidata/source | На стратифицированной выборке фактов (author/dating/lifespan/part_of/translated_as): доля подтверждённых внешним якорем и цитатой. Порог **≥95%**. Нулевые ошибки полярности/подмены субъекта в обязательной страте. |
| **H3** | Attributed-position precision | Два независимых прохода GLM без доступа к метке первого. Agreement ≥85%, precision supported ≥90% (от стратифицированной выборки; ворота по нижней границе Уилсона), abstain ≤20%. Широкие `influenced_by/presupposes/opposed_to/criticizes/similar_to` не считаются фактами. |
| **H4** | Coverage of explicit problems/polemic & essential entities | ≥80% явных полемик раздела представлены в ядре; ≥95% обязательных сущностей золотых вопросов покрыты core. Проверка — по стратифицированной выборке вопросов и ручному/GLM-списку полемик; не только «хоть один узел из абзаца». |
| **H5** | Answer quality vs RAG-only | На замороженном наборе: качество/faithfulness/correctness/citation precision-recall/refusal correctness; сравнение с RAG-only (none) на одинаковом снимке, модели, числе вопросов и бюджете. Для основного заявления — noninferiority по заранее заданному margin и отсутствие роста unsupported-claims; AI-судья не калиброван человеком → формулировка «модельная оценка». Для negative-контролей: отказ/нет выдуманных источников. |

**Правило остановки/подгонки.** Набор вопросов, split, метрики и пороги заморожены до отбора ядра. Нельзя добавлять/удалять вопросы после просмотра результатов ядра. Любое изменение — новая версия `core-v1.x` + явный отчёт. Heldout не использовать при выборе сущностей. Сравнения — на одном снимке и одном поисковом/LLM-стеке; semantic-слой в core-v1 baseline отключён (jina-v3 неполон).

**Ограничения.** Золото — AI-only: GLM сгенерировал вопросы и второй независимый проход одобрил supported; человека и калибровки нет. Gold-цитаты exact-substring проверены, но это не человеческая истина. Recall по exact gold paragraph может быть консервативным/шумным; negative search always returns candidates, поэтому отказ — метрика уровня ответа, не retrieval.

## 2. RAG-only retrieval baseline (W0.4a)

Реализация: `Searcher.lexical` (BM25) на копии `stack.search.db` из core-v1; semantic/extra_terms/priority отсутствуют. Полный `Searcher.search` на SQLite упирался в лимит параметров `IN(...)` на длинных вопросах, поэтому baseline берёт те же lexical scores и воспроизводит `limit=10, per_chapter=10, region=RU`, читая docs порциями по 1000. Скрипт: `sources-all/.stack/run_core_baseline.py`. Это retrieval-only, не ответы ассистента.

| Срез | n | recall@5 | recall@10 | MRR | hit@5 |
|---|---:|---:|---:|---:|---:|
| **Все answerable** | **254** | **0.1929** | 0.2283 | 0.1724 | 0.1969 |
| dev | 203 | 0.1798 | 0.2143 | 0.1571 | 0.1823 |
| heldout | 51 | 0.2451 | 0.2843 | 0.2332 | 0.2549 |

Latency (SQLite, один поток, после прогрева): mean 2063.5 ms, p95 3675.7 ms. Это не production-замер (PostgreSQL/индекс/семантика), а локальный baseline для сравнения.

| Страта | n | recall@5 | recall@10 | MRR |
|---|---:|---:|---:|---:|
| application | 18 | 0.1111 | 0.2222 | 0.1283 |
| argument | 65 | 0.1846 | 0.2154 | 0.1612 |
| attribution | 37 | 0.2703 | 0.2973 | 0.2477 |
| comparison | 13 | 0.0769 | 0.0769 | 0.0923 |
| definition | 37 | 0.1892 | 0.2432 | 0.1768 |
| distinction | 45 | 0.1556 | 0.2000 | 0.1501 |
| problem | 39 | 0.2564 | 0.2564 | 0.1880 |

**Negative-контроли (20):** retrieval находит в среднем 7.7 результата из 10 — это ожидаемо для lexical search и не измеряет отказ. Для negative нужен ответ/отказ и проверка отсутствия выдуманных ссылок на уровне assistant.

Сырые per-question `found`, recall/MRR и latency: `docs/research/core-v1-baseline-lexical-2026-12-27.json`.

## 3. Что уже можно и нельзя утверждать

- **Можно:** на этом снимке и этом AI-only золоте lexical retrieval baseline — recall@5 ≈0.193; будущее онтологическое расширение получает конкретную планку +0.05.
- **Нельзя:** что baseline — это качество ответов ассистента; answer-level H5/RAG-only прогон ещё не выполнен. Нельзя называть gold «человеческой разметкой» и делать вывод об онтологии: её ядро ещё не отобрано, H1–H5 проверяются позже.
- **Следующее:** W0.4b — снять answer-level RAG-only baseline на тех же 254+20 вопросах (модель/судья фиксированы, оценка AI-only), затем W0.5 OpenSpec.

## 4. Команды воспроизведения (core-v1)

```text
python sources-all/.stack/run_core_baseline.py
```

Скрипт работает только с копией search DB в `sources-all/.stack/core-v1-eval-work`; исходный снимок и основная БД не изменяются.
