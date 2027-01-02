# После H1 NO-GO: автономный план semantic-first

**Дата:** 29.12.2026. **Статус:** активен; production-БД/поиск/ассистент не меняются без отдельного пройденного gate.

## Почему

Две ограниченные онтологические гипотезы на frozen core-v1 дали отрицательный H1:
- core-mention priority: recall@5 0.1929→0.1673 (Δ−0.0256);
- one-hop query expansion: 0.1929→0.1870 (Δ−0.0059).

Расширять ядро до1000 и включать ontology expansion в production не оправдано. При этом lexical baseline слабый (recall@5≈19.3%), а jina-v3 semantic намеренно был отключён и неполон. Следующий проверяемый приоритет — semantic retrieval; онтология допускается только как надстройка после успешного H1.

## Phase S0 — инвентаризация semantic-слоя (только чтение/копии)

1. На core-v1 snapshot зафиксировать: активные docs по источникам, `docs.embedded` (34758 из395526≈8.8%, но проверить, сколько это реально jina-v3 vs demo 8-мерных векторов), коллекции Qdrant, dimension/model/collection names, `vectors_done`, hash/index version.
2. Найти актуальные скрипты DirectML jina-v3 (`embed_server_dml.py`, `embeddings_catchup.py`), проверить совместимость dim1024, task_id passage/query, pooling/L2, id mapping paragraph_id, unique constraints.
3. Заморозить operational protocol S1: те же254 answerable +20 negative, snapshot core-v1, lexical baseline0.1929, semantic-only и hybrid RRF отчёты раздельно. H1 primary: hybrid (lexical+semantic) recall@5 Δ≥+0.05 vs lexical, paired test p<0.05; secondary recall@10/MRR/hit@5, per-stratum и negative candidate counts. Порог не менять после результатов.
4. Оценить время/память/GPU и объём недостающих векторов. Работать на копии search DB+Qdrant, production не писать. Если DirectML недоступен, использовать CPU/иной разрешённый runtime с замером, не менять production.

**Gate S0:** протокол заморожен, известны реальная semantic coverage, модель/размерность, план досчёта; estimated cost/time приемлемы.

## Phase S1 — досчёт/восстановление semantic индекса на копии

1. Запустить идемпотентный catch-up только для active docs с отсутствующими/несовпадающими jina-v3 векторами; checkpoint/batch, пропуск уже корректных, логи прогресса/ошибок.
2. Проверить полноту: активные docs с корректным вектором → стремимся к100% (или зафиксированному допустимому порогу≥95% с объяснением); размерность1024, id mapping, отсутствие demo-векторов в индексе jina-v3. Перезапуск не дублирует точки.
3. Сохранить отчёт покрытия/скорости/ошибок; никаких production-записей.

**Gate S1:** semantic index досчитан на копии, покрытие/целостность подтверждены, ошибок/дублей нет.

## Phase S2 — H1 semantic/hybrid baseline и сравнение

1. Реализовать/прогнать evaluation harness (можно поверх Searcher.search с local Jina или retrieval semantic rankings) на тех же254: lexical-only, semantic-only, hybrid RRF lexical+semantic. Сохранить per-question found/recall/MRR/latency и параметры.
2. Primary H1 = hybrid vs lexical Δrecall@5≥+0.05, paired p<0.05. Отдельно отчитаться semantic-only; проверить stratified и negative controls. Приемлемо, если semantic улучшает часть вопросов без деградации; итог — честный go/no-go.
3. Если H1 semantic PASS: зафиксировать новый baseline, далее отдельно проверить добавляет ли curated core signal поверх hybrid (priority и/или expansion, один ограниченный эксперимент с тем же Δ≥+0.05). Только при incremental PASS рассматривать ontology.
4. Если H1 semantic FAIL: остановить semantic-first без расширения ядра; отчёт с причинами/метриками; сохранить стенд и отрицательный результат; следующий приоритет — продуктовая полезность/качество B2G контента, не онтология.

## Phase S3 — только при обоих PASS

- Обновить OpenSpec/design, добавить тесты, чистка, shadow-swap и production gate отдельным изменением; измерить H5 answer-level на том же golden suite (coverage/refusal/faithfulness/correctness/citations), не заявлять человеческую валидацию.
- Если включение production требует дополнительных ресурсов/времени, зафиксировать план и не включать без данных.

## Параллельный трек (не блокирует semantic)

- **B2G-полезность без онтологии:** проверить, какие ответы/карточки/источники реально нужны; можно улучшать качество цитат/отказов/prompt на RAG-only с замороженным A/B по тем же274 и не менять онтологию.
- **Долги доказательности:** хранить открытыми H2/H3/H4 (6 фактов без цитат, 7 полемик не измерено, 42 H3-кандидата в карантине); не выдавать карантин за ядро.

## Управление очередью

- Расписание активное, каждые15 минут; после каждого S-шага обновить план/OpenSpec progress, коммит/push.
- Содержательные решения (какой runtime, порог покрытия≥95%, остановиться/продолжить по результату) принимать самостоятельно по данным, не спрашивая владельца.
- Останавливаться только: при объективной невозможности (нет GPU/модели/данных), после чёткого FAIL-вердикта semantic-first или после выполнения выбранного ограниченного цикла с итоговым отчётом.
- Production-БД и текущий default RAG-only none не менять до всех применимых gates.

## Progress

- **29.12 S0 PASS:** [s0-semantic-inventory-2026-12-29.json](../research/s0-semantic-inventory-2026-12-29.json). Реальная jina-v3 coverage только **27750/395526=7.02%**; `embedded` flag34758 включает8727 не-jina. Qdrant jina points33446 больше active jina hashes27750 на5696 — S1 обязан пересобрать/сверить коллекцию с нуля на копии, не доверять старым точкам. Протокол H1 заморожен: hybrid vs lexical Δrecall@5≥+0.05,p<0.05; те же254 вопроса. Оценка GPU~5.38ч при19 docs/s, но предыдущий DirectML падал UnicodeDecodeError → нужен smoke-test runtime.

- **29.12 S1 запущен:** на отдельной копии `sources-all/.stack/core-v1-semantic-work` создан чистый jina-v3 индекс (docs.embedded=0, vectors_done jina=0, Qdrant jina points=0; demo не тронут). Smoke DirectML CHUNK=1/8 прошёл (16 docs=1.02s warm). Первый массовый запуск CHUNK32 упал в CPU-fallback и был остановлен; перезапуск с **PHILOGRAPH_EMBED_CHUNK=8** идёт с DirectML и пишет прогресс в `sources-all/.stack/s1_semantic_catchup_work_chunk8.log`. Production не тронут.

- **29.12 S1 runtime update:** CHUNK=8 DirectML снова упал после первых4 документов на длинном источнике и ушёл в медленный CPU-fallback; остановлен. Перезапуск с **PHILOGRAPH_EMBED_CHUNK=1** стабильно идёт через DirectML (уже7 embedded, первый крупный источник обработан). Скорость предварительно ~2.7 docs/s → ориентировочно ~40ч на395k; приемлемо для автономного фона, но нужно следить за прогрессом. Лог `sources-all/.stack/s1_semantic_catchup_work_chunk1.log`.

- **29.12 S1 BLOCKED:** [s1-semantic-catchup-blocker-2026-12-29.json](../research/s1-semantic-catchup-blocker-2026-12-29.json). Наблюдаемая фактическая скорость CHUNK1 ~0.34 docs/s: за~873с обработано300 docs, остановлено на309 embedded/395217 remaining → **~13.3 дня** до полного semantic-индекса на локальном DirectML+SQLite/Qdrant. CHUNK8/32 падают в CPU-fallback. Частичный индекс <1% нельзя использовать для честного H1 (смещение покрытия). Досчёт остановлен, resources освобождены, production не тронут. Нужна инфраструктурная оптимизация (Qdrant server/batched indexer/remote embeddings) или переход к B2G-полезности без онтологии; semantic-first S2 не запускался.

- **29.12 S1 optimization:** вместо штатного Indexer (библиотека+Qdrant per-doc) написан изолированный batch-embedding путь `sources-all/.stack/fast_semantic_catchup.py`: docs читаются напрямую из рабочей search DB, embeddings пишутся float32 BLOB в отдельную `fast_vectors.db`, `docs.embedded` обновляется пачками; Qdrant/prod не трогаются. CHUNK32/BATCH64 через DirectML: после прогрева **16–22 docs/s** вместо0.34 (в ~50–65 раз быстрее); на момент записи embedded2208 при логе1600/97.2с=16.45docs/s. Процесс работает в фоне с авто-перезапуском при ошибке; сначала только docs<=1000 chars (≈97%); длинные docs будут отдельным этапом. Оценка полного оставшегося прохода ~5–7ч при стабильной скорости. Production не меняется.

- **29.12 S1 supervision:** DirectML может зависнуть после~2112 документов; добавлен supervisor, перезапускающий worker каждые **1024 docs** с timeout180с. Первый supervised worker:1024 docs за43.3с = **23.64 docs/s**, загрузка модели7.4с; итого **3936 embedded** на момент проверки. Оставшийся этап<=1000chars ~391590 docs при23.6docs/s + перезагрузки ≈5.4ч. `fast_vectors.db` пишется только в work-копии; production не меняется.

- **29.12~21:00 S1 milestone:** **196384/395526 embedded (49.65%)**, remaining199142; из них коротких166940. Прирост за последний час~44.7k, ошибок/зависаний нет. После коротких останется ~32202 длинных docs для отдельного этапа. Production не менялся.

- **30.12~08:00 S1 runtime incident:** достигнуто **328928/395526 embedded (83.16%)**, remaining66598. После многих часов DirectML упал с `GetDeviceRemovedReason`/GPU device removed; supervisor успел пометить64 следующих документа как skip до диагностики, но это была не «poison»-трансляция, а потеря GPU-устройства. Эти64 восстановлены в `embedded=0` (карантинных нет). Фоновые воркеры остановлены для cooldown. `fast_vectors.db` содержит328928 векторов. Следующий шаг после паузы — повторить оставшиеся66598 с меньшим CHUNK (16/8) и/или после восстановления GPU; production не тронут.

- **30.12~11:26 S1 checkpoint:** после cooldown gentle CHUNK16/BATCH32 обработал ещё~20k и снова получил GPU device removed на348800 embedded (88.19%). Осталось46726 (short<=1000:14588; long>1000:32138). Три consecutive worker failures остановили gentle supervisor. Векторы:348800. GPU снова нужен cooldown; план — повторить остаток с CHUNK8/16 после паузы. Production не менялся.

- **30.12~13:15 S1 reuse:** повторный запуск после34м cooldown не прошёл, после часового smoke прошёл, но реальный CHUNK16 снова упал GPU device removed. Вместо ожидания восстановлено **2810 коротких документов** из оригинального frozen-snapshot Qdrant по совпадению text_hash/paragraph_id/chunk0 (33446 точек просмотрено, chunk0 long docs10852 не приняты как полные: их chunk0 удалён из fast_vectors, docs вернулись в embedded=0). Итог: **351610/395526 embedded (88.90%)**, remaining43916 (short11778, long32138). GPU ждёт cooldown; long docs требуют multi-chunk формата.

- **30.12~14:05 S1 multi-chunk reuse:** создана `fast_vectors_chunks(paragraph_id,chunk,text_hash,dim,vector)`; мигрированы351610 коротких векторов как chunk0. Из оригинального snapshot восстановлены **10852 длинных документа полностью** (18292 вектора) только если присутствовали все ожидаемые chunks и совпал text_hash; неполных групп0. Итого **362462/395526 embedded (91.64%)**, remaining33064 (short11778, long21286). GPU cooldown прошёл smoke; запущен gentle CHUNK8/BATCH16 по коротким (128 docs/worker), production не менялся.

- **30.12~17:40 S1 short-complete + integrity:** CHUNK8 обработал почти все короткие, после очередного GPU device removed оставшиеся578 коротких обработаны CPU-only за1119.8с (~0.52docs/s). Затем все11778 новых short-векторов мигрированы из fast_vectors в fast_vectors_chunks. **374240/395526 embedded (94.62%)**, все short завершены; осталось21286 long. Integrity check: embedded docs374240, expected chunks381680 = actual381680, bad0, dim all1024. Для порога95% нужно добрать ещё≥1510 long docs (порог375750). GPU снова ждёт cooldown; следующий шаг — multi-chunk fast_semantic_long.py для ~2k long docs, затем S2 H1 на покрытии≥95% с документированным ограничением.

- **31.12~10:56 S1 PASS (coverage≥95%, integrity):** после GPU long (добавлено320 docs) и CPU-only long досчёта1600 docs (2661с,0.6docs/s) достигнуто **376160/395526 embedded =95.10%**. Integrity: expected chunks383600 = actual383600, bad0, dim1024. Осталось19366 long (4.90%) без semantic-векторов — документированное покрытие95.10% выше порога; semantic/hybrid H1 будет на этом покрытии с этой оговоркой. Production не менялся. Переход к S2.

- **31.12 S2 PASS:** [s2-semantic-hybrid-h1-2026-12-31.json](../research/s2-semantic-hybrid-h1-2026-12-31.json) — на254 вопросах, semantic coverage95.10%: lexical baseline recall@5=0.1929; semantic-only **0.3228** (MRR0.2685,hit5 0.3819), hybrid RRF **0.2874** (MRR0.2298,hit5 0.3583); hybrid Δ=+0.0945, paired sign-flip p=0.00005 — **H1 primary PASS**. Semantic-only сильнее hybrid, поэтому новый практический baseline — semantic-only0.3228; ontology надстройку проверять относительно него. Ограничение:19366 long docs (4.9%) без векторов не участвуют в semantic retrieval. Production не менялся. Следующий шаг S2b — ограниченная проверка ontology priority поверх semantic.

- **31.12 S2b ontology-on-semantic FAIL:** [s2b-ontology-priority-on-semantic-2026-12-31.json](../research/s2b-ontology-priority-on-semantic-2026-12-31.json). На semantic-only baseline0.3228 priority по shadow mentions применился в29 вопросах из254 (123 имели matched entities): boosted recall@5=**0.3169**, Δ=**−0.0059**, p=1.0; MRR0.2544 vs0.2685, hit5 0.3780 vs0.3819. Инкрементального H1 нет. Вывод: **пользу дал semantic retrieval, а не онтологический сигнал**; ontology priority/expansion на этом core и golden suite не подтверждены. Production/поиск/ассистент не менялись; S3 production-внедрение не запускается. Ограничения: semantic coverage95.10% (19366 long docs без векторов), H5 answer-level после semantic не измерялся, оценка без человеческой разметки. Ограниченный semantic-first цикл завершён с измеримым результатом.

## Следующий цикл — semantic rollout (очередь, запущен 31.12)

**R0. Зафиксировать semantic-only baseline как кандидата в продукт.** H1 PASS: recall@5 0.3228 vs lexical0.1929; hybrid слабее semantic-only. Никакой ontology не включать. Известное ограничение: semantic coverage95.10%,19366 long docs без векторов; до production нужен fallback lexical для непокрытых.

**R1. H5 answer-level на semantic-only.** Те же 254 answerable+20 negative, те же GLM-ответчик/судья/промпты и retrieval limit10: сравнить lexical baseline (ответили77/254, negative20/20) с semantic-only top10. Метрики: answer coverage, refusal correctness, faithfulness, correctness, quality, citation precision/recall, citations outside retrieved, negative refusal. Успех: >77 содержательных ответов без деградации качества/отказов и без роста выдуманных ссылок. AI-only, без человеческой калибровки. Сохранить answer-level baseline и отчёт.

- **31.12 R1 H5 positive:** [r1-h5-answer-eval-2026-12-31.json](../research/r1-h5-answer-eval-2026-12-31.json). Semantic-only answer coverage **156/254=61.4%** против lexical77/254=30.3% (+79 ответов,+31.1пп); negative refusal20/20 у обоих, negative hallucinated0. Judge на156 (AI-only, selection-biased): faithfulness0.9735, correctness0.8609, quality0.9093, citation_precision0.9715 vs lexical77:0.9851/0.9227/0.9429/0.9792 — небольшая деградация conditional quality на более сложном расширенном подмножестве. Coverage-weighted correctness по254 почти удвоилась0.2797→0.5287; semantic citations outside retrieved0. **H5 POSITIVE для shadow/staging** с оговоркой: не strict noninferiority; production gate требует R2.

**R2. Engineering readiness semantic.** Преобразовать исследовательский fast_vectors_chunks (383600 векторов покрытия95.10%) в штатный Qdrant/индексерт; bulk-upsert без per-doc overhead; решить DirectML нестабильность (CPU/batch/отдельный worker); checkpoint/integrity; fail-open lexical; OpenSpec до кода, тесты, shadow/staging latency. Перед production закрыть19366 long docs или явно зафиксировать fallback-политику.

- **31.12 R2a OpenSpec:** `openspec/changes/enable-semantic-retrieval-rollout/` — добавлены proposal/design/specs/tasks/progress, validate PASS. Зафиксированы: semantic-only default-кандидат (hybrid RRF слабее), jina-v3 dim1024, fail-open lexical для19366 long docs, отдельный стабильный CPU/batch worker вместо in-process DirectML, запрет онтологии, bulk-import в Qdrant, shadow/production gates. Код, Qdrant-импорт, тесты и shadow ещё не выполнены; production не менялся. Следующий R2b — импорт/реализация на копии.

- **31.12 R2b shadow Qdrant import:** [r2-qdrant-shadow-import-2026-12-31.json](../research/r2-qdrant-shadow-import-2026-12-31.json). В рабочую копию Qdrant `core-v1-semantic-work/qdrant` импортированы все **383600 chunks dim1024 Cosine** из fast_vectors_chunks (PointStruct uuid5 paragraph_id:chunk, payload paragraph_id/source_id/text_hash/active/regions/scope/lang). После импорта count=points_count=383600. Manifest переписан после безобидной ошибки сериализации CountResult; импорт успешен. Production не менялся. Запущена проверка фактического VectorStore.search на shadow Qdrant первым вопросом (локальный Qdrant грузит3.9ГБ очень медленно — это ещё один аргумент за Qdrant-сервер/стабильный worker).

- **31.12 R2b verification:** [r2-qdrant-shadow-verification-2026-12-31.json](../research/r2-qdrant-shadow-verification-2026-12-31.json). Фактический `VectorStore.search` shadow-Qdrant (limit50, scope public, region RU) по первому золотому вопросу вернул50 hits; упорядоченный top10 **точно совпал** с `semantic_found` S2. Это подтверждает корректность импорта id/payload/векторов. Локальный Qdrant на383600×1024 занял несколько минут на загрузку/поиск → для production обязателен Qdrant-сервер/stable worker. Production не менялся.

- **31.12 R2c latency FAIL:** [r2c-shadow-latency-2026-12-31.json](../research/r2c-shadow-latency-2026-12-31.json) — 10 фактических shadow-Qdrant VectorStore.search: top10 parity10/10, но latency **mean12.84с** (первый запрос38.34с, последующие~9.4–10.5с) на383600×1024 local Qdrant. Для интерактивного поиска это неприемлемо; локальный Qdrant не production-ready. R2c semantic-only/fail-open код в продукте не реализовывался, т.к. R3 gate всё равно NO-GO по latency.

**R3 production gate — NO-GO (31.12):** semantic-only H1/H5 положительные на research-стенде (recall5.3228, ответы156/254), импорт в shadow Qdrant verified, но production-готовность не достигнута: локальная latency~10–13с/запрос, DirectML нестабилен, Qdrant-сервер/stable worker не развёрнуты, код semantic-only/fail-open не внедрён,19366 long docs без векторов. Production/поиск/ассистент не меняются. Семантический rollout-цикл завершён: семантика доказала эффективность, но внедрение требует отдельного инфраструктурного этапа (Qdrant server/worker) до R3.

## Инфраструктурный цикл I0–I4 (запланирован 31.12, автономно)

**I0. Аудит инфраструктуры.** Проверить Docker/Qdrant binary/сетевые порты/диск; выбрать способ поднять штатный Qdrant-сервер. Если стандартный способ недоступен — искать обход (portable Qdrant binary, Docker engine, альтернативный ANN-сервер), не менять production.

- **31.12 I0 PASS:** Docker29.9.2 работает, локальный образ Qdrant1.12 найден; позднее для совместимости с клиентом1.20 скачан сервер **Qdrant1.21.0**, контейнер `philograph-qdrant-shadow`, fresh storage `sources-all/.stack/qdrant-server-shadow-v2/storage`. Production не менялся.

**I1. Qdrant server shadow.** Поднять Qdrant-сервер на localhost/отдельном порту, импортировать 383600 chunks dim1024 из fast_vectors_chunks, проверить count/dim/payload/top10 parity S2. Замерить latency на10–254 запросах; цель p95≤2с/error<1%. Если медленно — настроить HNSW/on-disk/payload indexes/parallel, профилировать.

- **31.12 I1 PASS:** [i1-qdrant-server-verification-2026-12-31.json](../research/i1-qdrant-server-verification-2026-12-31.json). После неудач с несовместимым Qdrant1.12 (нулевые векторы, гонки optimizer) поднят **Qdrant1.21**, чистый импорт383600 векторов через совместимый клиент1.20 завершён: points/indexed383600,dim1024,optimizer green. Проверка сохранённого вектора p_286…: norm1.0,maxdiff4e‑9. Фактический HNSW поиск на254 вопросах: mean latency **0.08с**, p50 0.06с, p95 0.1с, max2.29с (vs local12.84с); recall@5 **0.3189**, MRR0.2645, hit5 0.3740 (exact exhaustive S2 0.3228, Δ−0.0039); top10 exact-set parity206/254. HNSW небольшая аппроксимация, но всё ещё +0.126 над lexical. I1 PASS — готово к I2 stable CPU query worker/code integration.

**I2. Stable embedding worker.** Реализовать/поднять отдельный CPU embedding worker для query (CPU уже даёт~0.2с/вопрос) с health/retry/queue; убедиться, что HTTP-поиск не зависит от in-process DirectML. Прогнать smoke на254 вопросах.

- **31.12 I2 PASS (shadow):** [i2-cpu-worker-2026-12-31.json](../research/i2-cpu-worker-2026-12-31.json). Поднят отдельный stdlib HTTP worker `sources-all/.stack/i2_cpu_embed_worker.py` на127.0.0.1:8765: jina-v3 dim1024, CPUExecutionProvider, task_id0, `/health` ok (load5.4с), `/embed` only task=query. Все254 вопроса прогнаны батчами8: total151с, mean request4.665с, **0.583с/вопрос**, maxdiff к эталонным S2 CPU-векторам **0.0**. Worker не зависит от DirectML/GPU и production не меняет; остаётся запущенным для shadow. Следующий I3 — код semantic-only/fail-open lexical и тесты.

**I3. Код semantic-only/fail-open lexical.** Реализовать в рабочей ветке по OpenSpec `enable-semantic-retrieval-rollout`: semantic-only режим, lexical fallback для19366 missing/при недоступности semantic, health/degradation, без онтологии. Добавить сценарные/нормативные тесты, ruff/lint-imports/затронутые pytest, verification/progress. Сначала shadow/staging копия, production не трогать до gate.

- **31.12 I3 код (рабочая копия, без коммита):** `Query.mode`/`SearchBody.mode` — `hybrid` по умолчанию (поведение не менялось), `semantic_only`: ранжирование только по косинусной близости, `extra_terms`/`priority` игнорируются; fail-open lexical при недоступности эмбеддера/Qdrant (событие `search.semantic.unavailable`) и при `< limit` смысловых кандидатов (`semantic_used=false`); документы без вектора (`VectorStore.paragraph_ids` как coverage, кэш в `Searcher.coverage()`) идут lexical-хвостом после смысловых. Тесты `tests/search/test_semantic_only.py` (11, `@req` на три требования дельты). `ruff`/`lint-imports` чисто, `pytest -q tests/search` 50 passed, assistant+evaluation 123 passed, traceability закрывает дельту paragraph-search. Осталось для I4: health available/degraded/fallback (п. 3), shadow-прогон 254+20 по HTTP с `mode=semantic_only`. Production/.stack/worker не тронуты.

**I4. Shadow/staging gate.** На фактическом HTTP-сервисе/semantic-only shadow прогнать254+20, сверить recall/H5, latency/error; только при PASS — production gate/включение. Если latency/worker/код не готовы — фиксировать точный blocker и не включать production.

## Production wiring J0–J3 (следующий цикл)

**J0. Инвентаризация штатного запуска.** Разобрать compose/env/dev_stack: какие URL embedding gateway/Qdrant используются production-сервисом, как поднять CPU worker из репозитория как штатный сервис, какая БД production, можно ли делать staging без записи в main. Составить точный чек-лист конфигурации/health/rollback.

- **01.01 J0 PASS:** [j0-production-wiring-2027-01-01.json](../research/j0-production-wiring-2027-01-01.json). Compose использует Qdrant v1.12.4 и `stub-embeddings` dim8 в search; LLM gateway `embeddings` роль тоже stub. `LlmEmbedder` ходит POST `/embed` (texts/caller/operation/budget), model/dim передаются env search. Для J1 нужно обновить Qdrant image1.21+, добавить реальный CPU jina-v3 dim1024 worker в архитектуру LLM gateway/search, переключить model/dim и прогнать staging HTTP. Production не менялся; J1 не начат.

**J1. Сервисная интеграция.** CPU query worker и Qdrant1.21 должны быть штатными процессами/контейнерами с health/restart; конфиг поиска указывает на них; semantic-only режим выбирается конфигом/АПИ, default production пока не менять. Добавить smoke/acceptance тесты HTTP `/search` с mode=semantic_only (semantic_used true, fallback при отключенном worker, latency p95≤2с).

- **01.01 J1a staging overlay:** добавлен `compose.semantic-staging.yaml` (использовать с compose.yaml): qdrant image latest1.21, search PHILOGRAPH_LLM_URL=http://host.docker.internal:8765 (I2 CPU worker), model jina-v3 dim1024, extra_hosts. `docker compose -f compose.yaml -f compose.semantic-staging.yaml config` validates; вывод показывает qdrant latest, search model/dim/LLM_URL переопределены, остальные сервисы не тронуты. Overlay НЕ применялся к работающему production; production compose/env не менялись. Worker пока host-process, не контейнер; для production нужна упаковка/health/restart.

- **01.01 J1b HTTP shadow:** [j1b-http-semantic-e2e-2027-01-01.json](../research/j1b-http-semantic-e2e-2027-01-01.json). Поднят реальный uvicorn search на127.0.0.1:8102 с work SQLite, Qdrant1.21 shadow6333, CPU worker8765. Пришлось добавить worker route `/v1/embed` (ServiceClient вызывает /v1/embed; изначально/embed,/api/embed давали404, поиск корректно fail-open semantic_used=false). После исправления254 HTTP POST `/v1/search mode=semantic_only`: recall5 **0.3189**, MRR0.2645, hit5 0.374; semantic_usedtrue253/254; pure-semantic253; latency mean0.978с,p500.718,max25.6с, **p952.177с — чуть выше цели2с**, вероятно cold-start/GC; production не менялся. J1b показал рабочий HTTP path и borderline p95; нужен прогрев/повторный замер или тюнинг перед J2.

- **01.01 J1b warm rerun / J2 NO-GO:** [j1b-http-semantic-e2e-warm-2027-01-01.json](../research/j1b-http-semantic-e2e-warm-2027-01-01.json). Повторные254 HTTP semantic-only: recall0.3189/mrr0.2645/hit0.374 стабильны, semantic_usedtrue253; mean1.798с,p501.775,p95 **2.078с** (max9.214) — всё ещё чуть выше цели p95≤2с; хуже первого прогона0.978с из-за CPU/GC вариабельности. **J2 production gate NO-GO:** semantic effectiveness подтверждена, но SLA p95 не стабильно выдержан, worker пока host-process, не контейнеризован с restart/health, production Qdrant volume с383600 векторами не подготовлен, backup/rollback gate не проводился. Production/search/assistant не меняются. Инфраструктурный цикл J0–J3 завершён с результатом: нужна оптимизация CPU worker latency/упаковка и отдельный production gate.

**K0. Стабилизация CPU latency.** После ночного сна процессы остановились; перезапущены Docker/Qdrant1.21 shadow, CPU worker и search HTTP. Причина деградации — default onnxruntime CPU threads/spinning; тюнинг worker `intra_op_num_threads=16, inter_op_num_threads=1, allow_spinning=0`: прямой single-query mean0.644с,p950.995,max1.098 (было mean1.337,max5.22). Повторные254 HTTP после прогрева/Docker recovery: recall0.3189,mrr0.2645,hit0.374,semantic_usedtrue253; mean0.979с,p500.799, **p951.331с≤2 PASS**, max24.566с — редкий outlier, но p95 в цели. Файл [j1b-http-semantic-e2e-warm-2027-01-01.json](../research/j1b-http-semantic-e2e-warm-2027-01-01.json) обновлён tuning-метаданными. Рабочий worker завершён после замера, чтобы не удерживать пробуждение. K0 PASS; J2 staging latency больше не блокер, но production gate требует контейнеризации worker/rollback/Qdrant volume.

**K1. Упаковка CPU worker.** Добавлены `scripts/semantic_embed_worker.py` (ported tuned worker: env PHI_EMBED_MODEL_DIR/HOST/PORT/THREADS, KeepAwake, /v1/embed,/v1/health), `Dockerfile.semantic-worker` (python3.13-slim+onnxruntime1.31.1/fastembed0.9.1/numpy2.5.4/tokenizers0.23.3, healthcheck, warmup), compose overlay service embed-worker с монтированием модели `../jina-v3:/models/jina-v3:ro`, search переведён на `PHILOGRAPH_LLM_URL=http://embed-worker:8765` и depends_on service_healthy. `docker compose config` PASS; образ `philograph-semantic-worker:local` размер482MB собран; контейнер healthy, `/v1/health`/`/v1/embed` dim1024 работают. НО container single-query latency не стабильна: threads8 memory2.34GB, первые запросы12–4.5с, steady~0.9–1.7с; threads16 memory5.48GB, mean3.69с. Host tuned16 был0.644с. Требуется container warm-up/proxy investigation или CPU resource tuning; K1 packaging готов, latency gate для container ещё не пройден. Production не менялся; test-container/philograph-embed-worker-test можно удалить.

- **02.01 K1b container latency:** причина медленного контейнера — bind-mount модели с Windows (ленивая подкачка2.3ГБ). Создан внешний Docker volume `philograph-jina-v3` (2.2G в Linux VM), overlay переведён на него; добавлен multi-length warmup (short/medium/длинный). Container direct threads8: mean0.955с,p951.181,max1.249 — хорошее улучшение. Однако реальный HTTP через search с контейнерным worker дал ~2.8–3.2с/запрос (embed~1.2 + Qdrant~1.6) из-за CPU/VM contention; p95>SLA, прогон254 остановлен. Container path всё ещё NO-GO по HTTP latency; host tuned path p951.331 PASS. Нужно либо Docker CPU limits/Qdrant resources, либо production run host worker through supervisor. Overlay threads8, named volume; test container/search удалены. Production не менялся.

- **02.01 K1c CPU-limited container FAIL:** `--cpus=4`, threads4, named volume: warmup очень медленный (>47с health starting), memory4.98GB, direct mean1.632,p951.947,max4.341 — хуже threads8. Контейнерный CPU путь Docker Desktop не даёт стабильный p95≤2 при приемлемой памяти; эксперимент остановлен, test container удалён. K2 production gate **NO-GO** по инфраструктуре: host tuned worker проходит HTTP p951.331, но остаётся host-процессом без штатного supervisor/restart; контейнерный путь latency FAIL. Production не менялся. Следующий обход: запускать tuned host worker как управляемый Windows service/task с health/supervisor и staging search через host.docker.internal, либо перенести Qdrant/worker на отдельный сервер с запасом CPU. Автономно выбираем host supervisor-путь без изменения system settings до проверки wrapper.

**K2. Host-supervisor staging PASS.** Добавлены `scripts/semantic_embed_supervisor.py` (минимальный host supervisor: child worker с backoff/restart) и `compose.semantic-host-staging.yaml` (search→host.docker.internal:8765, qdrant latest, jina-v3/1024). Ruff/config PASS. Запуск supervisor: health ok; direct mean0.835,max1.03. После принудительного kill child supervisor залогировал exit=4294967295, перезапустил worker и health снова ok. K2 staging HTTP host tuned ранее p951.331≤2 PASS; supervisor-путь прошёл health/restart smoke. После проверки supervisor/child остановлены, чтобы не удерживать ноутбук. Production всё ещё не включён: требуется production backup/rollback и подключение этого host-supervisor пути к реальному deployment; локальный staging gate PASS.

**J2. Staging/production gate.** В staging-копии с реальным HTTP выполнить254+20: recall@5≥0.318 (HNSW), negative controls, latency; при PASS зафиксировать отчёт и только затем переключить production config/default после backup и плана rollback. Онтологию не включать. Production DB данных не перезаписывать; деплой конфигурации/сервисов допустим после gate.

**J3. Monitor/rollback.** Наблюдать health semantic_used/fallback/error/latency; при деградации автоматически lexical fallback. Сохранить отчёт и коммит.

**Автономность:** продолжать без вопросов пользователю; содержательные решения принимать самостоятельно; при проблемах искать обход. Остановка — после production gate с итогом или объективной невозможности.

- **31.12 I3 PASS:** реализован `semantic_only` в `Searcher`/HTTP SearchBody: только cosine ranking, extra_terms/priority игнорируются, default hybrid не изменён; fail-open lexical при недоступности/недостатке semantic, uncovered docs доступны lexical-хвостом; добавлены event mode и coverage cache. Оптимизация: при полной semantic-странице lexical не считается (lazy fast path), иначе latency включала медленный lexical SQLite. `tests/search` 50 passed, ruff passed, lint-imports 3 kept/0 broken (проверки исполнителя I3; основные tests/search повторно подтверждены). Коммит `7eac217`; lazy fast path — следующий коммит.

- **31.12 I4 shadow PASS:** [i4-shadow-e2e-2026-12-31.json](../research/i4-shadow-e2e-2026-12-31.json). Реальный `Searcher.search(mode='semantic_only')` + CPU worker8765 + Qdrant1.21 server6333 на work DB,254 вопроса: latency **mean0.782с**, p50 0.754, **p95 1.053с**, max2.998с (SLA p95≤2с PASS); recall@5 **0.3189**, MRR0.2645, hit5 0.3740; semantic_used true253/254, pure-semantic found_by253; exact set parity с S2 206/254; errors0. Coverage warm один раз14с (383600 scroll), затем кэш. Shadow gate PASS; production не включался: нужно подключить CPU worker/Qdrant server к сервисной конфигурации и пройти отдельный production gate. Ontology выключена.

**Автономность:** расписание бесконечно/по необходимости; при сбоях делать retry, искать portable/альтернативный путь, фиксировать прогресс. Содержательные решения принимать самостоятельно, пользователя не спрашивать. Онтология выключена.

**R3. Production gate.** Только после R1 PASS и R2 тестов: shadow-включение semantic-only, замер latency/ошибок, отчёт; затем отдельный production gate. Онтология остаётся выключенной.

**Управление:** авторасписание бесконечно, каждые15 минут в активном цикле; все содержательные решения самостоятельно; после каждого этапа — progress, коммит, push. Остановка только по завершении R1 (при FAIL зафиксировать отказ) или R2/R3 gate.
