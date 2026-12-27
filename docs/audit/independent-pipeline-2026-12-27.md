# Независимый аудит пайплайна — DeepSeek Flash, 27.12.2026

Только чтение, HEAD 40205a4. **Главный вывод: текущий слой упоминаний включать нельзя. Allowlist 135 id — не курирование качества, а частотная выборка 240 имён с неоценёнными алиасами.**

## Состояние на момент аудита
Основная stack.knowledge.db после отката:3819 mentions у16, common_word=0,no_mentions=0. Все четыре пересчёта — разные частичные/загрязнённые архивы. docs/current-state на момент проверки ещё отставал (писал211/328,allowlist действует); нужно исправить. Основные процессы остановлены.

## Архитектура и где не замкнуто
- Library publish → outbox source.published (328; 210 sent,118 не отправлены). dispatch_outbox ставит 2 jobs и только потом sent_at; нет per-consumer delivery/ack.
- Реальный GLM extract_glm.py — offline: читает Internal.version_paragraphs, пишет knowledge напрямую; не проходит outbox и не уведомляет Mentions. Поэтому после GLM остались старые3819.
- Search Indexer пишет docs/postings/vectors. Knowledge subscribe обновляет evidence/filling/mentions. Ручные reindex/rebuild/apply скрипты — прямые записи в БД; состояние определяется тем, какой backup/partial подставлен.
- В main Search::vectors_done 33385; оценить active jina-v3 отдельно (quantity:27750 docs). Семантика не завершена; eval использовал stub-embeddings dim8 vs jina1024 — semantic был отключён.
- names154 635 у активных: primary92 750, variant61 885, original0; names_for кладёт original в variant. lang_for определяет язык по письменности (латиница=en), т.е. немецкое/французское может стать en. Нет provenance/status/confidence/POS/частоты/смысла.

## Почему миллионы шума
1. GLM создал множество сущностей/алиасов без допуска; _build_index индексирует почти все активные имена.
2. **Морфологические ложные ключи**: forms('Иов')→('иов','и') — все союзы «и» матчатся; 'Ной'→stem'но' — все «но»; 'Темен' stem'тем'; 'Бытие'→'быт'/Being→'be'; «Начала» через алиас Elements→обычные «элемент». В polluted3: Ной39 823, Иов28 571 из29? почти всё союзы; Мальбранш25 603 и т.п. Нет ограничения stem>=?/стоп-ключей.
3. **Слияния**: 337 слияний,334 merge:model_pair без run_id; dedupe.same_person автосливает персон по модели. Мальбранш получил 12 слияний и алиасы Я/I/Дьюи/Сантаяна; в allowlist-run4 из15 134 его упоминаний ~14 030 — «я/I/Я/мне…». Допуск сущности автоматически допускает все чужие алиасы.
4. _common/common_word: изначально флаг0 у всех; после100 флагов слово выбрасывается только если во всём абзаце нет ни одного сильного совпадения → в плотном тексте все «В/что/А/есть» снова проходят. common_word — не семантический различитель.
5. allowlist взял top240 частотных primary загрязнённого partial, не все154 635 имён; одобрил135 id (130 названий) со всеми348 именами, из которых213 variant не оценены. У135 разрешённых top10 дали31,8% всех429k упоминаний; общие «человек/единое/Бытие/другое/Жизнь/природа/время» остались.
6. `mentions` не хранит name_id/surface/lang/confidence/build_id; method name = одна сущность, не надёжность. Пересчёт пишет по абзацам в main → при остановке смешанный срез (run4:244 done,256 sources). Resolver модельный в main не подключён; многозначные отбрасываются/контекст по загрязнённым связям.

## State и предыдущие изменения
- Batch гидратация + warm_index — хорошая производительность (context p95~1.86с, positions1.24с), оставить; кеш лишь ускоряет индекс, его нужно версионировать.
- common_word — только риск-сигнал, не gate.
- no_mentions — полезный аварийный kill-switch, но entity-level JSON без истории/name-level; merge переносит, новые сущности по умолчанию не исключены; ручной SQL мимо инвариантов.
- allowlist135 — прототип аварийного default-deny, не доказательство качества; main после отката его не содержит.
- Ontology default none — правильно.
- Evaluation runs34–39 использовала старый knowledge snapshot3819 mentions, не новые mentions; падение quality нельзя приписывать им. Semantic отсутствовал. Это не приёмка новых упоминаний.

## Рекомендуемая архитектура — три независимых gate
1. Сырой слой предложений/карантин GLM не влияет на карточки/упоминания/assistant.
2. Версионируемый **mention_lexicon** name-level default-deny, отдельный от онтологии. Допуск на (name_id,entity_id/sense), не наследуется при merge. Поля: provenance, kind/lang, match_mode exact/lemma/approved_forms/context_only, status candidate/auto_approved/reviewed/restricted/blocked, confidence, policy_version, decided_by, reason, decided_at, source/evidence.
3. Контекст assistant — отдельный gate: только verified/узко одобренные типы, не sourced по умолчанию.

- mentions хранить name_id,surface,mention_build_id,policy_version,score, confidence; пересчёт в staging → атомарный swap.
- Жёсткие отказы: одно/двухбуквенные, цифры/номера, роли/местоимения/союзы, source type, короткие стемы и коллизии стоп-слов; только полная лемма/одобренные формы, не произвольный Snowball stem. Регрессии: Иов≠и, Ной≠но, Темен≠тем, Бытие≠быт/be, Начала≠элемент; Мальбранш≠я/I/Дьюи.
- Tier A: полные редкие имена собственные/произведения (после правил+аудита, но GLM-метка proper_name лишь кандидат). Tier B: многословные философские термины после df/коллизий/проверки каждого написания. Tier C: однословные общие термины (человек, единое, другое, время, жизнь, мысль, опыт, бытие, сила) — НЕ bare auto mentions; context_only с отдельным sense-gate/abstain. Tier D вне допуска. Новые имена после extraction/merge — candidate, не auto-approved.
- GLM использовать как генератор кандидатов/triage/предложений по стратифицированной выборке, не как окончательный разрешитель. Проверять все алиасы, реальный язык, kind, POS, длину, коллизии, df/tf в нормальном корпусе, provenance.
- При слияниях approvals не наследовать; новые имена candidate/blocked;334 model_pair требуют ревью/откат.

## Метрики приёмки
- Целостность: один build_id,328/328,0 excluded/orphan/старых строк, атомарный swap.
- 100% индексируемых имён имеют policy-запись/версию/причину; 0 merge-унаследованных approvals;0 коротких стемов.
- Precision по вхождениям со стратифицированным span-контекстом и топ-100; цели: TierA≥0.99,TierB≥0.95,TierC≥0.90–0.95 при abstain; top100 function/pronoun=0.
- Регрессии морфологии/merge/новых имён.
- Search: baseline RAG-only vs mentions-only на одном снимке, nDCG/MRR/Recall,false-link<1%, latency.
- Assistant: calibrated human judge/κ≥0.7, n достаточный, noninferior quality/faithfulness/refusal; текущие +correctness −quality не приёмка.
- Statements: отдельный gate по типам, широкие типы без авто-допуска; sourced не Assistant default; minimum quote, second check.

## Этапы
0 Заморозка: default none, не перезапускать rebuild на current main; docs привести к фактическому3819/flags0.
1 Восстановить доверие: канонический снимок;334 merge:model_pair,93 duplicate, 118 outbox, единый batch build.
2 Ввести schema mention_lexicon, versioned decisions, code-level default-deny; убрать reliance на JSON primary; нормализация без Snowball stem; начать с малого Tier A (Кант/Локк/Лейбниц и их алиасы проверенно), не включать common concepts/variants.
3 GLM как кандидат: стратифицированно по типам/kind/lang/длине/частоте/коллизиям, все алиасы, deny/abstain при сомнении; решения в audit table.
4 Shadow rebuild всех328 в staging, регрессии, топ-100, precision; только потом swap. Загрязнённые сущности (Мальбранш в текущем виде, Иов, Ной, Темен и общие bare terms) не допускать до ремонта.
5 Search/assistant ablation только после. Сейчас safe state — lexical RAG-only,none ontology.
6 Statements separately reextract/verify; не блокировать этим честный RAG-only.

**Итог: до versioned name-level допуска и shadow-пересчёта говорить «упоминания вычищены» нельзя.**
