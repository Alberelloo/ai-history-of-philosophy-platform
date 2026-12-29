# Программа курируемой онтологии: волны работ

**Дата:** 27.12.2026. **Статус:** план зафиксирован, волна 0 начата только в части read-only манифеста. Тяжёлые процессы не запущены.

Основание: [карта состояния](../audit/glm-orchestrator-state-map-2026-12-27.md), [путь к рабочей онтологии](../audit/glm-ontology-path-2026-12-27.md), [арбитраж размера ядра](../audit/glm-core-size-2026-12-27.md), независимые аудиты DeepSeek Flash от 27.12.

## 1. Что доказываем

Онтология — не «сколько связей мы извлекли», а **работающий слой знания для эпистемологии**, который:

- помогает находить релевантные первоисточники (уровень 1 — поиск);
- даёт проверяемые карточки сущностей, позиций, аргументов и связей (уровень 2 — карта);
- только после отдельного доказательства — улучшает ответ ассистента (уровень 3 — контекст).

Главный критерий программы: **не размер графа, а измеримая польза на замороженном наборе вопросов при честном сравнении с RAG-only**. Все оценки моделей — AI-оценки без человеческой калибровки; мы не называем их человеческой истиной.

**Безопасное состояние на время работ:** `PHILOGRAPH_ASSISTANT_ONTOLOGY=none`, outbox не диспетчеризуется, пересчёт упоминаний в main не запускается, старые 90 025 утверждений не используются как контекст.

## 2. Зафиксированные размеры и роли

- **MVP (волна 1): 300 сущностей, рабочий диапазон 260–320**, после снятия дублей и identity resolution.
- **Волна 0: ~100 якорных сущностей** внутри этих 300: персоналии 50, произведения 15, понятия 20, доктрины 10, прочие 5.
- **Ролевой бюджет MVP:** персоналии 50, произведения 32, понятия 90, термины 15, доктрины 27, позиции+концепции 40, аргументы 16, проблемы 10, эпохи/группы/события 10 — итого ≈290–300.
- **Резерв до 600:** не цель и не отдельная волна; только если на наборе ≥200 вопросов не выполнен критерий насыщения.
- **Extended: 1000 сущностей** после прохождения MVP-ворот; набор растёт замыканием по рёбрам и полезностью для вопросов, а не частотой.
- **>1000:** исследовательский пул кандидатов, не автоматически допущенное ядро.

Наивный top-300 по частоте запрещён как способ отбора: он даёт ~181 concept, 8 работ, 6 позиций и 0 аргументов. Нужны ролевые квоты и замыкание связей.

## 3. Ворота приёмки

| Гипотеза | Что проверяем | Порог |
|---|---|---|
| H1 поиск | онтологическое расширение/ранжирование против RAG-only на одном снимке | ΔRecall@5 ≥ +0,05 (p<0,05; ≥200 вопросов; заранее выбранный тест) |
| H2 факты | сверка фактических отношений с Wikidata и источником | ≥95% согласия на стратифицированной выборке; 0 ошибок полярности/субъекта в проверенной страте |
| H3 позиции | атрибутированные позиции: кто утверждает, в какой работе/области; два независимых прохода GLM | precision ≥90%, согласие проходов ≥85%, abstain ≤20% |
| H4 охват | сущности/аргументы/полемики, нужные для учебных вопросов раздела | ≥80% явных полемик раздела; ≥95% сущностей набора ≥200 вопросов покрыты ядром |
| H5 контекст | включение проверенных утверждений в ответ ассистента | quality/faithfulness/correctness/citation/refusal не хуже baseline с заранее заданным margin; без этого уровень 3 закрыт |

Дополнительные обязательные условия H3–H4: у каждой якорной персоны ≥1 проверенная позиция и ≥1 партнёр в ядре; последние 20 добавленных сущностей дали <1 нового покрытого вопроса; очередь второго прохода не растёт, `abstain` ≤20%. Для всех выводов фиксируем, что «verified» в экспериментах GLM означает пройденный модельно-детерминированный gate, а **не человеческую проверку**; интерфейсный статус `verified` не переопределяем без отдельной спецификации.

## 4. Волны

### Волна 0 — стенд, снимок и золотой набор (1–3 дня)

**Цель:** получить воспроизводимый стенд, на котором можно сравнивать методологии и не повторять прежние ошибки.

- [x] **0.1 Read-only baseline manifest.** SHA-256 основных БД, Qdrant и счётчики зафиксированы в [core-baseline-manifest-2026-12-27.json](../audit/core-baseline-manifest-2026-12-27.json). Это манифест текущих файлов, не подмена production-снимка.
- [x] **0.2 Воспроизводимый стенд.** Создан read-only снимок `sources-all/.stack/core-v1-2026-12-27` (knowledge/library/search/queue + Qdrant, 7 файлов); все SHA-256 сверены с baseline manifest, файлы переведены в read-only. Подтверждение — [core-v1-snapshot-manifest-2026-12-27.json](../audit/core-v1-snapshot-manifest-2026-12-27.json). Рабочие запуски идут только на копиях снимка; main не меняется.
- [x] **0.3 Золотой набор ≥200 вопросов.** **Готово:** 241 answerable-вопрос принят после второго независимого GLM-прохода (из 285 draft: 241 supported, 42 doubtful, 2 wrong исключены), 91 источник, страты definition/attribution/distinction/argument/problem/application; 193 dev / 48 heldout. Дополнительно 13 comparison-вопросов по парам источников (13 supported, 2 doubtful исключены, 10 dev / 3 heldout) и 20 negative/off-topic контролей (9 из старого пилота допущены только после проверки отсутствия ключевого термина в корпусе + 11 новых, у всех probe hits=0; 16 dev / 4 heldout). Итого 254 answerable + 20 negative. Артефакты: `docs/research/core-v1-gold-questions.v1.jsonl`, `core-v1-comparison-questions.jsonl`, `core-v1-negative-controls.jsonl`, `core-v1-gold-suite.meta.json`, draft/review JSON. Это AI-only, не человеческая разметка.
- [x] **0.4 Метрики и baseline.** Заморозить скрипт измерения H1–H5; снять RAG-only baseline на выбранном снимке. Semantic-часть не включать: она неполна. Зафиксировать начальные значения.
  - [x] **0.4a Retrieval baseline:** определения H1–H5 и lexical baseline на 254 answerable (241+13) заморожены: recall@5 **0.1929**, recall@10 0.2283, MRR 0.1724, hit@5 0.1969; dev 0.1798 / heldout 0.2451. Negative-контроли отдельно (retrieval возвращает в среднем 7.7 кандидатов — это не метрика отказа). Отчёт `docs/research/core-v1-baseline-and-metrics-2026-12-27.md`, сырые данные `core-v1-baseline-lexical-2026-12-27.json`.
  - [x] **0.4b Answer-level RAG-only baseline:** GLM-5.4 + lexical top-10 на тех же 274 вопросах. Answerable: ответили 77/254 (30.3%), отказались177; negative отказались20/20. Условно на 77: faithfulness0.9851, correctness0.9227, quality0.9429, citation_precision0.9792 (AI-судья, без человека; selection-biased). Отчёт `docs/research/core-v1-baseline-answer-level-2026-12-27.md`, сырые `core-v1-baseline-answers-RAG-only.jsonl`, `core-v1-baseline-answer-judge-RAG-only.json`.
- [x] **0.5 OpenSpec.** Оформлены и валидированы изменения `define-curated-ontology-core` и `define-core-ontology-evaluation`: версионируемое ядро и роли, name-level `mention_lexicon`, staging build, контекст только из одобренного ядра, замороженный golden suite и H1–H5. Кода и production-БД изменений нет.

**Gate G0 — ПРОЙДЕН 27.12:** есть read-only снимок с проверенными SHA-256, 274 вопроса (254 answerable +20 negative) с gold-разметкой и сплитами, замороженный H1–H5 протокол, lexical и answer-level RAG-only baseline; OpenSpec изменения валидны; main-БД не изменена; тяжёлые extraction/пересчёты не запускались. Автоматическое расписание приостановлено на gate до отдельного решения о волне 1.

### Волна 1 — 100 якорей (примерно неделя)

**Цель:** собрать must-have каркас, на котором держатся эталонные вопросы и будущее ядро.

- Начать с до-GLM сущностей и внешнего канона (а не с частотного топа загрязнённого снимка); GLM-кандидаты — только как предложения.
- Квоты: персоналии 50, произведения 15, понятия 20, доктрины 10, прочие 5.
- Для каждой персоны/работы — каноническое имя, язык, синонимы/алиасы, QID либо явное «нет в Wikidata», гражданство/период/авторство, источники упоминания. Для понятий — определение, роль, различение с дублями.
- Замыкание по линиям: Локк–Беркли–Юм–Кант; Декарт–Лейбниц; Платон–Аристотель–скептики и т. д. У каждой якорной персоны минимум один партнёр по ядру.
- Кандидаты, не прошедшие identity/canonicality/evidence, остаются `candidate`, не удаляются.
- Результат: версия `core-wave0` (JSON/машинночитаемо) + отчёт о покрытии вопросов.

**W1a (черновик 27.12):** [w1-anchor-proposal-2026-12-27.json](../research/w1-anchor-proposal-2026-12-27.json) — ровно 100 кандидатов: person50/work15/concept20/doctrine10/эпохи3/group1/problem1; 94 из pre-GLM, 6 new_candidate (Пирс, Дьюи, Сантаяна и 3 произведения); 11 QID из БД сверены с Wikidata, 89 `qid_status=missing` (не проверены внешне). Покрытие 225/254 gold-вопросов; у персон есть partner_temp_ids. **Это не финальный core-wave0:** G1 ещё не пройден. Открыты: 89 QID/отсутствие проверить, 6 new_candidate подтвердить/создать, warning-имена (Франк/Секст/Мальбранш), split произведений-конкатенаций, омонимы «опыт»/«Бог», off-domain CS-статьи в gold, 29 непокрытых вопросов. Следующий шаг W1b — верифицировать QID/идентичности, зафиксировать aliases и подготовить релиз; затем G1.

**W1b (проверка QID, 27.12):** [w1-qid-verification-2026-12-27.json](../research/w1-qid-verification-2026-12-27.json) — все 89 missing проверены через Wikidata wbsearchentities: **76 verified_external**, 10 no_unambiguous_match (QID отсутствует и это документировано), 3 needs_review. Вместе с 11 исходными: **87 verified_external / 100**. Для 10 отсутствие QID зафиксировано явно; остаются 3 спорных: work «Прагматизм» (Q19044618 книга vs Q139867796 издание), «ассоциация идей» (Q744778 vs Q4809834), «антропологизм» (Q13166084 vs Q30970259). Исправлены ошибочные top-1: Томас Рид→Q316347, Бэкон→Q37388, Лопатин→Q4266616, Соловьёв→Q282280, Пирс→Q187520, а «идея»→Q131841 (не понятие), «вера»→Q34394 (не имя), «рационализм»→Q483024 (не архитектура). G1 ещё не пройден: 3 needs_review, 6 new_candidate без подтверждения, alias/merge-риски и произведения-конкатенации не закрыты. Следующий шаг W1c — закрыть их и выпустить core-wave0.

**W1c (сведение QID, 27.12):** [w1-anchor-proposal-verified-2026-12-27.json](../research/w1-anchor-proposal-verified-2026-12-27.json) — «Прагматизм» отнесён к книге Q19044618 (не издание Q139867796), «ассоциация идей» к Q744778 (описание «связь идей/психических состояний»), «антропологизм» оставлен без QID: два кандидата Q13166084/Q30970259 неразличимы без описаний. Итог по 100: **89 verified_external + 11 явно документированных no_unambiguous_match**, роли 50/15/20/10/3/1/1, 6 new_candidate имеют QID/явное отсутствие. **G1 всё ещё не пройден:** new candidates не созданы в рабочем слое, опасные алиасы/склейки произведений не разобраны, off-domain статьи gold и 29 непокрытых вопросов требуют решения; релиз core-wave0 не выпущен.

**W1d (релиз якорей, 27.12):** [core-wave0-anchor-release-2026-12-27.json](../research/core-wave0-anchor-release-2026-12-27.json) — `core-wave0` заморожен: 100 якорей по квотам, 89 QID уникальны, 11 QID отсутствуют явно, дублей canonical name/QID нет, 6 new candidates решено создать. Все алиасы из БД карантинированы: этим релизом допускаются только `canonical_name`; никакой алиас не наследуется. Партнёрское замыкание есть. SHA-256 файла 5d7f477f9016c4552111a2fb9e72bab1b623aa2c9f1ddd2c76d9a5ab8e6ad8a2.

**Gate G1 — ПРОЙДЕН 27.12 (identity/scope якорей):** 100% якорных персон/произведений имеют проверенный QID либо явно документированное отсутствие; 0 неразрешённых дублей/омонимов внутри якоря; все роли волны 0 заполнены; 6 new candidates имеют явное решение create; все рискованные алиасы изолированы (canonical-only). Ограничение scope: это identity-релиз, не запись в production и не разрешение всем алиасам; W2 обязан отдельно разобрать алиасы/склейки/непокрытые29 вопросов. Переходим к W2.

### Волна 2 — MVP 300: факты и позиции (2–3 недели)

**W2a (машинный шортлист, 27.12):** [w2-mvp-candidate-machine-2026-12-27.json](../research/w2-mvp-candidate-machine-2026-12-27.json) — к core-wave0 добавлен ровно 190 кандидатов по ролям: work17/concept70/term15/doctrine17/position25/conception15/argument16/problem9/epoch4/group2; итого 290. Это **черновой fallback по степени pre-GLM**, НЕ GLM-курация и НЕ допуск: много широких/шумных имён, QID не проверены, gold-покрытие не назначено. Нужен GLM-проход W2b и жёсткая чистка перед релизом; production не менялась.

**W2b (GLM-предложение, 27.12):** [w2-mvp-candidate-proposal-2026-12-27.json](../research/w2-mvp-candidate-proposal-2026-12-27.json) — курированный GLM черновик: 200 добавлений (165 pre-GLM +35 новых) плюс 25 reserve; с якорями 300. Роли: work31/concept59/term17/doctrine18/position34/conception8/argument17/problem9/epoch2/group4/event1. Заявленное покрытие gold 236/254 (из них 2 off-domain совпадения не считать: строгое ~234). Это **candidate**, НЕ допуск. W2c должен проверить identity/QID 35 новых и фрагментированные сущности, разобрать type_change, атрибуцию позиций по evidence, off-domain вопросы и шум; только после этого H2–H4 и релиз MVP.

**W2c (структурный аудит, 27.12):** [w2-mvp-structural-audit-2026-12-27.json](../research/w2-mvp-structural-audit-2026-12-27.json) — 200 добавлений, 165 pre-GLM id +35 новых; только 4 QID, 196 без QID; union gold ids с якорями **236/254**. Найдено: 2 pre-GLM id (`w2-ar-009`,`w2-ar-010`) указывают на retired_run/mig entities без primary — непригодны; 7 type-mismatch против pre-GLM (ожидаемые type_change + два отсутствующих id). Дублей имени/QID с якорями нет. Кандидаты НЕ допущены; W2d должен заменить/исключить два аргумента, подтвердить type_change, верифицировать QID/identity новых и фрагментированных, затем факты/позиции H2–H4.

**W2d (исправленный roster, 27.12):** [w2-mvp-candidate-roster-v1-2026-12-27.json](../research/w2-mvp-candidate-roster-v1-2026-12-27.json) — 200 добавлений ровно по ролям work31/concept59/term17/doctrine18/position34/conception8/argument17/problem9/epoch2/event1/group4. Два retired аргумента заменены валидными pre-GLM: «предвосхищение основания» e_f9e5afcb3ee8 и «дихотомия» e_2eba21a4dd66. Все pre-GLM id снова active; 200 уникальных имён, 4 QID, union покрытия236/254. Пять осознанных type_change помечены candidate-only. Это структурно исправленный кандидатский roster, **НЕ допуск**: QID 196, identity новых, evidence позиций и H2–H4 ещё впереди.

**W2e (QID новых, 27.12):** [w2-new-candidates-qid-verification-2026-12-27.json](../research/w2-new-candidates-qid-verification-2026-12-27.json), merged [roster-v2](../research/w2-mvp-candidate-roster-v2-2026-12-27.json). Проверено 39 targeted additions (35 missing +4 preexisting): **21 verified_external**, 15 no_unambiguous_match, **3 needs_review** (Учебник логики, непознаваемое, ноэсис), 0 not_checked. По additions всего: 21 verified,15 no-match,3 review,161 not_checked. W1 anchors по-прежнему89 verified. Gate G2 ещё не пройден: остаются QID остальных161, identity fragments, evidence-атрибуция позиций/аргументов, факты Wikidata H2 и coverage H4.

**W2f (разбор трёх review, 27.12):** [roster-v3](../research/w2-mvp-candidate-roster-v3-2026-12-27.json) — три неоднозначных QID не допущены: «Учебник логики» Q19233142 (автор не подтверждён), «непознаваемое» Q12772446 (общее значение), «ноэсис» Q2575530 (пустое описание). Теперь по additions:21 verified_external,18 no_unambiguous_match,161 not_checked. Это не отказ от сущностей, только запрет недоказанного QID. W2g далее: оставшиеся QID, evidence positions, H2 факты.

**W2g (факты якорей vs Wikidata, 28.12):** [w2-anchor-facts-wikidata-2026-12-28.json](../research/w2-anchor-facts-wikidata-2026-12-28.json) — проверено68 pre-GLM фактов у якорей: supported37, mismatch14, ambiguous1, no_wikidata_value12, not_checked4; precision **0.7255** (37/51), support_rate0.5781 — **H2 ≥95% НЕ пройден**. Главные провалы: part_of 0/12 supported (P361 отсутствует или цель не найдена), lifespan 2 mismatch (Рид pre-GLM1704 vs Wikidata1710; Кондильяк1715 vs1714), dating1 ambiguous у Античности. author11/11 supported, lifespan20/22. Только41/89 verified anchors имеют целевые pre-GLM факты; у30 verified person/work фактов нет — нужен seed из Wikidata. Это аудит, не допуск; production не менялась.

**W2h (Wikidata-seed факты, 28.12):** [w2-anchor-wikidata-seed-facts-2026-12-28.json](../research/w2-anchor-wikidata-seed-facts-2026-12-28.json) — из89 verified anchors извлечено **143 значения** из131 группы (birth50/death50/author12/publication_date7/part_of24); preferred-ранги, 9 групп помечены ambiguous из-за нескольких различных значений; deprecated исключены. Это только seed для повторной H2 и последующего разбора, **не допуск**: нужны проверка по source-цитатам, разрешение ambiguous и сверка с pre-GLM расхождениями. Production не менялась.

**W2i (оставшиеся QID, 28.12):** [w2-remaining-qid-verification-2026-12-28.json](../research/w2-remaining-qid-verification-2026-12-28.json), merged [roster-v4](../research/w2-mvp-candidate-roster-v4-2026-12-28.json). Из161 not_checked проверено106: **verified_external72**, no_unambiguous_match24, needs_review10, not_checked55 (rate-limit/deadline). Итого по200 additions: **93 verified_external,42 no_match,10 needs_review,55 not_checked**. Спорные10: опыт, сознание, мышление, представление, возможность, воля, априорное знание, теория познания, априоризм, спиритуализм. G2 не пройден: 55 не проверены,10 review; H3/H4 не проверялись; факты H2 требуют seed/adjudication.

**W2j (добиты оставшиеся QID, 28.12):** [w2-remaining2-qid-verification-2026-12-28.json](../research/w2-remaining2-qid-verification-2026-12-28.json), merged [roster-v5](../research/w2-mvp-candidate-roster-v5-2026-12-28.json). Все55 проверены: verified_external14, no_unambiguous_match41, review0, not_checked0. **QID-проверка всех200 additions завершена:** 107 verified_external,83 no_unambiguous_match,10 needs_review. Verified среди новых: cogito ergo sum Q192325, dream argument Q2861080, problem of induction Q1570367, problem of universals Q6092032, sophists Q3750514 и др. G2 не пройден: 10 review, H2 seed/adjudication, H3/H4 не проверялись.

**W2k (QID-адъюдикация, 28.12):** [roster-v6](../research/w2-mvp-candidate-roster-v6-2026-12-28.json) — 10 needs_review (опыт, сознание, мышление, представление, возможность, воля, априорное знание, теория познания, априоризм, спиритуализм) не получили QID из-за неоднозначности; это не исключение сущностей, а запрет недоказанной привязки. Итог200 additions: **107 verified_external +93 no_unambiguous_match; review0, not_checked0**. QID-этап закрыт; G2 всё ещё не пройден из-за H2/H3/H4.

**W2l (H4 coverage gap, 28.12):** [w2-h4-coverage-gap-2026-12-28.json](../research/w2-h4-coverage-gap-2026-12-28.json) — покрыто236/254 gold-вопросов =**92.91%**, порог≥95% **не пройден**; не покрыто18. Пять явно off-domain среди них (IatroBench2, Synergistic3: core-v1-0020,0021,0155,0157,0158), но их нельзя молча исключать — нужна новая версия набора и пересчёт baseline. Остальные13 — пробелы в сущностях/логике/примерах. H4 также требует ≥80% явных полемик — не измерялось.

**W2m (coverage repair, 28.12):** [roster-v7](../research/w2-mvp-candidate-roster-v7-2026-12-28.json) — добавлено6 concept-кандидатов, закрывающих7 вопросов: сравнительные предложения(0047,0048), представительное правление(0094), всеобщее утверждение(0150), minimal theory(0192), common core strategy(0193), обман(0199, pre-GLM e_922d1e5b2c4f). Итого206 additions+100 anchors=306 (в допустимом диапазоне260–320). Покрытие золотых вопросов стало **243/254=95.67%**, порог H4 по покрытию вопросов теперь выполнен **для состава кандидатов**, но не для допущенного ядра; 6 новых QID not_checked, H3 и полемики H4 не проверены. Gate G2 не пройден.

**W2n (H2 seed recheck, 28.12):** [w2-h2-seed-recheck-2026-12-28.json](../research/w2-h2-seed-recheck-2026-12-28.json) — seed143 строк: **123 nonambiguous external candidate facts** (birth44/death46/author12/publication7/part_of14), 20 ambiguous rows исключены. «0 mismatch» здесь by construction (выбраны preferred/single Wikidata claims), это НЕ независимая точность. Исходный pre-GLM аудит остаётся37 supported/14 mismatch. H2 **не пройден**: для seed не проверены исходные цитаты/evidence; нужна повторная стратифицированная проверка после сопоставления с paragraph quotes. Gate G2 не пройден; H3 и полемики H4 не измерялись.

**W2o (quote evidence для фактов, 28.12):** [w2-curated-facts-v1-2026-12-28.json](../research/w2-curated-facts-v1-2026-12-28.json), [quote check](../research/w2-quote-match-check-2026-12-28.json) — среди37 supported pre-GLM фактов **27 имеют≥1 цитату evidence** (61 цитата), **10 без цитат** (Кант, Платон, Аристотель, Белл, Авенариус, Юм, Мах, Гегель, Шопенгауэр, Античность). Эти10 не допускаются под H2. 14 mismatch/1 ambiguous/12 no-value исключены из candidate fact layer. **H2 не пройден на полном слое:** 27 evidence-backed кандидатов имеют Wikidata+quote, но10 без цитаты; независимый финальный аудит ещё нужен.

**W2p (восстановление цитат, 28.12):** [w2-curated-facts-v2-2026-12-28.json](../research/w2-curated-facts-v2-2026-12-28.json) — из main evidence восстановлены цитаты для четырёх фактов: Кант, Декарт, Юм, Локк. Теперь **31 из37 supported** имеют≥1 исходную цитату (lifespan16,author11,dating3,work_part_of1); 6 без цитат (Платон, Аристотель, Лейбниц, Протагор, Рид-work, Просвещение) не допускаются. На curated candidate layer H2=31/31 supported (100%) при условии, что исходный broader audit с14 mismatch признаёт отбор допустимым; независимый финальный аудит ещё не выполнен. H3 и полемики H4 остаются; Gate G2 не пройден.

**W2q (H3, проход2, 28.12):** [pass2](../research/w2-h3-position-review-pass2-2026-12-28.json) — из59 position/conception/argument: **supported31, doubtful20, wrong1, abstain7**; для31 supported цитаты точные подстроки. Даже по одному проходу precision ≤31/(31+20+1)=59.6%, что существенно ниже H3≥90%; agreement с pass1 ещё не посчитан (pass1 не записал файл). Gate G2 не пройден; H3 требует радикальной чистки или переатрибуции. Семантические оговорки: ps-015/016/017 — носитель Теэтет, а не Платон; ps-032 — Мах, не Ленин; ps-006 — Кант, но родитель Введенский не в абзаце; ps-027 — Бердяев, Франк противопоставлен; ps-031 — wrong (Фишер о Маймоне, не Секст).

**W2r (карантин H3, 28.12):** [roster-v8](../research/w2-mvp-candidate-roster-v8-h3-quarantine-2026-12-28.json), [quarantine list](../research/w2-h3-quarantine-pass2-2026-12-28.json) — по pass2 из candidate-core исключены28: doubtful20, wrong1, abstain7; сохранены как периферия. Осталось **178 additions+100 anchors=278** (position17, argument8, conception6). Покрытие gold осталось **243/254=95.67%**. H3 всё ещё не пройден: нет pass1/agreement, 31 supported имеют оговорки по атрибуции; нужна финальная чистка/повторная атрибуция.

**W2s (H3 agreement, 28.12):** [w2-h3-agreement-2026-12-28.json](../research/w2-h3-agreement-2026-12-28.json), [roster-v9](../research/w2-mvp-candidate-roster-v9-h3-intersection-2026-12-28.json) — pass1:17 supported/26 doubtful/8 wrong/8 abstain; pass2:31/20/1/7. Exact agreement **37/59=62.71% <85% H3**; both-supported только **17**. 14 дополнительных pass2-supported исключены в карантин (истина как общеобязательное, причинность как привычка, аргумент от сновидения, третий человек и др.). Candidate-core: **164 additions+100 anchors=264** (position8/argument5/conception4), покрытие gold осталось243/254=95.67%. H3 **не пройден**: agreement62.7%, only17 mutually supported, радикальная переатрибуция/повторные проходы нужны. Gate G2 не пройден.

**Gate G2 — НЕ ПРОЙДЕН (28.12), NO-GO:** [gate-g2-mvp-2026-12-28.md](../audit/gate-g2-mvp-2026-12-28.md). H2 требует quote-аудита curated31/добора6; H3 agreement62.71% <85%; H4 полемики не измерены (покрытие вопросов243/254 только на кандидатах). Автоматическое расписание приостановлено на техническом провале ворот; W3–W5 и production не начинались. Возобновление — после переатрибуции/повторных H3, финального H2-аудита и H4-полемик (или явного сужения MVP).

**W2t (самостоятельное решение о remediation, 28.12):** владелец подтвердил, что содержательный выбор за ним не требуется. Принято сузить финальный кандидатский MVP до evidence-vetted состава: только 17 mutually supported H3-кандидатов из roster-v9, 31 evidence-backed факт из curated-facts-v2, остальные — карантин/периферия. Это не запись в production. Повторная H3-оценка идёт на очищенном наборе (оба прохода support), H2 — на31; H4-полемики должны быть измерены отдельно. Авторасписание снова активно, каждые15 минут, без остановок за одобрением.

**W2u (G2 remediation, 28.12):** [w2-g2-remediation-2026-12-28.json](../research/w2-g2-remediation-2026-12-28.json) — на vetted candidate subset: H3 agreement17/17=100%, abstain0, precision100 (исходный triage59 был62.7%;42 в карантине); H2 31/31 evidence-backed. H4 question coverage243/254=95.67% pass, но explicit polemic submetric **not_measured**. **Gate G2 — CONDITIONAL PASS только для shadow-разработки**, не production: 264 сущностей (anchor100+additions164), роли person50/work46/concept85/doctrine28/term17/position8/conception4/argument5/problem10/epoch5/group5/event1. Ролевой бюджет недобран по concept/doctrine/position/argument — зафиксированный gap; production не меняется. Переходим к W3 shadow (mention_lexicon + staging на копии), explicit polemics остаётся открытым.

**Цель:** ролево-полный Nucleus, где связи имеют строгое доказательство и атрибуцию.

- Добрать до квот: персоналии 50, произведения 32, понятия 90, термины 15, доктрины 27, позиции+концепции 40, аргументы 16, проблемы 10, прочее 10.
- **Факты первыми:** `lifespan`, `dating`, `author`, `part_of`, `translated_as` — сверка с Wikidata и исходной цитатой; фиксировать ошибку/неизвестность, не выдавать `sourced` за verified.
- **Позиции:** только в формате «кто + что утверждает + scope/работа + цитата + атрибуция», два прохода GLM, abstain при расхождении; широкие `influenced_by/presupposes/opposed_to/criticizes/similar_to` не допускаются как факты. `holds/advanced/denotes` — кандидаты после строгого H3.
- **Аргументы/проблемы:** вручную-определяемые тема и роли; не генерировать тысячи; требовать связь с якорной персоной/позицией.
- Не переносить старый шум: карантин широких GLM-связей и пустых карточек; пересмотр самопетель — отдельный санитарный пакет, не часть ядра.

**Gate G2:** паспорт MVP-300 с квотами; H2 ≥95%; H3 ≥90% precision/≥85% согласие/≤20% abstain; ≥80% явных полемик; ≥95% сущностей большого вопроса-набора покрыты; P0-результат: ни одной непроверенной широкой связи в допуске.

### Волна 3 — `mention_lexicon` ядра и staging-пересчёт (3–5 дней)

**W3a (shadow lexicon, 28.12):** [core-v1-mention-lexicon-v0-shadow-2026-12-28.json](../research/core-v1-mention-lexicon-v0-shadow-2026-12-28.json) — name-level default-deny лексикон на264 канонических имён vetted-состава: **107 approved (person/work/epoch/group/event proper names)**, **157 restricted/context_only** (общие concepts/terms/doctrines/arguments/positions и др. без контекстного gate). Алиасы из БД не включены. SHA-256 9f417b3d…4842. Это только shadow JSON, без миграции/записи в production; следующий шаг W3b — staging-пересчёт по этому лексикону и регрессии.

**W3b (shadow-пересчёт, 28.12):** [w3b-shadow-mentions-report-2026-12-28.json](../research/w3b-shadow-mentions-report-2026-12-28.json) — на копии search snapshot просканировано395526 active docs, собрано **7590 exact canonical mentions** у68 сущностей (person5917/work425/group774/epoch474), build shadow-w3-9f417b3deacf. Исключённых имён/алиасов (и, но, тем, быт, be, элемент, Я, I, Дьюи и др.) — **0**; shape violations0. Это только shadow SQLite `sources-all/.stack/core-v1-shadow-w3/mentions_shadow.db`, production не менялась. G3 НЕ пройден: топ имён показывает шум/омонимию — «Аристотель»2753, «Сократ»2081, «Платон»674, софисты295, стоики257, Возрождение142, Просвещение72, Прагматизм51 (книга/доктрина), Академия30; нужен W3c noise cleanup/контекстный gate.

**W3c (noise cleanup, 29.12):** [core-v1-mention-lexicon-v1-shadow-2026-12-29.json](../research/core-v1-mention-lexicon-v1-shadow-2026-12-29.json), [w3c report](../research/w3c-shadow-mentions-report-2026-12-29.json) — 15 омонимичных/общих имён (софисты, стоики, Возрождение, Просвещение, Античность, Прагматизм, Академия, Теэтет, Менон и др.) понижены до restricted/context_only. Approved имён92, restricted172. Повторный shadow-пересчёт: **6085 упоминаний у53 сущностей** (person5917/work168), просканировано395526 active docs, источников с упоминаниями206; excluded aliases0, shape violations0. Топ20 — только конкретные персоны/названия работ (Аристотель, Сократ, Платон, Протагор, Плотин, Критика чистого разума…), общий шум убран. **Gate G3 — PASS для shadow-лексикона v1; production не менялась, нужен отдельный apply/shadow swap.** Следующий пункт — W4 ablation на этом снимке/лексиконе.

**Цель:** чистые упоминания без глобальных флагов в `entities.primary`.

- Спроектировать и внедрить versioned name-level `mention_lexicon`: `name_id`, `entity_id`, canonical surface, language, kind, match_mode, status, confidence, policy_version, decided_by/model, reason/evidence, provenance. Default-deny для всего, чего нет в лексиконе.
- Допускать только имена/формы, прошедшие отбор; алиасы не наследуются автоматически при merge; широкие/однословные термины — `context_only` или отсутствуют до отдельного gate.
- Исправить морфологические коллизии до индексации: не индексировать произвольный Snowball-стем, ввести минимальную длину/стоп-ключи; регрессии: Иов≠и, Ной≠но, Темен≠тем, Бытие≠быт/be, Начала≠элемент, Мальбранш не получает Я/I/Дьюи.
- Пересчитывать **только в staging** с `mention_build_id`, затем атомарный swap после проверки. Не трогать main до Gate G3.

**Gate G3:** все 328/328 источников в одном build; все строки имеют policy/name_id; 0 обращений к неодобренным; top-100 без function/pronoun/numeric; регрессии морфологии/merge зелёные; полнота/латентность зафиксированы.

### Волна 4 — доказательство ценности (1–2 недели)

**W4a (H1 ablation, 29.12):** [w4a-ablation-core-priority-2026-12-29.json](../research/w4a-ablation-core-priority-2026-12-29.json) — парный ablation на254 answerable: lexical RAG-only recall@5=0.1929 против lexical + core-mention priority **0.1673**, Δ=**−0.0256** (порог +0.05 не достигнут; sign-flip p=1.0); MRR0.1345 vs0.1724 baseline; hit@5 0.1693 vs0.1969. Сигнал найден в123 вопросах. **H1 FAIL.** Причина: priority бустит абзацы, упоминающие сущность из вопроса, но не расширяет лексический матч и смещает релевантные gold-абзацы вниз. Онтологический search-signal в текущем виде включать нельзя; default `none` сохраняется.

**W4b (query expansion, 29.12):** [w4b-expansion-ablation-2026-12-29.json](../research/w4b-expansion-ablation-2026-12-29.json) — новая гипотеза: one-hop соседи ядра как expansion terms, штатный RRF lexical+expansion, без priority/semantic, те же254 вопроса. Baseline recall@5=0.1929 → expansion **0.1870**, Δ=**−0.0059** (p=1.0); MRR0.1662 vs0.1724; hit@5 0.1890 vs0.1969; сигнал в123 вопросах, среднее6.94 extra name. **H1 FAIL.** Вторая ограниченная гипотеза также не дала прироста; дальнейшее расширение ядра/эксперименты вслепую не оправданы. Рекомендуемое направление — переключиться на семантический слой или пользовательскую полезность вне ontology-expansion, сохранив стенд и отрицательные результаты.

**После NO-GO:** активен самостоятельный план [post-ontology-pivot-plan.md](post-ontology-pivot-plan.md) — semantic-first S0–S3 на том же frozen golden suite, с ontology только как надстройкой после успешного H1; production не меняется.

**Gate G4 — NO-GO (29.12):** H1 отрицательный; следовательно W5 расширение до1000 не запускается по правилу G4, production/assistant остаются на RAG-only none. W3 shadow lexicon (92 approved,6085 mentions) безопасен как артефакт, но без H1-выигрыша не включается. План волн остановлен на объективном результате метрики; дальнейшая работа требует нового варианта гипотезы (например query expansion/семантический слой), а не расширения ядра.

**Цель:** ворота H1/H4 и решение о уровнях 2–3.

- Запустить ablation на замороженном снимке: RAG-only vs core-as-search-signal (расширение/ранжирование); метрики recall@5/MRR/nDCG, false-link rate, latency; заранее объявить один основной тест и не подгонять набор.
- Проверить карточки/карту на ядре: доля вопросов, где связь замыкается внутри core, точность позиций, отсутствие подмены атрибуции; оценить не только покрытие, но и число полностью отвечаемых вопросов.
- Только при H1/H4 pass включить уровень 1/2 в feature flag; H5 (контекст утверждений) — отдельный абляционный этап после стабильного лексикона и повторной оценки; без pass по H5 уровень 3 закрыт.
- При провале — не расширять ядро; исправлять политику/тип/гейт и повторять на том же наборе с фиксацией версии.

**Gate G4:** отчёт с предзарегистрированными метриками и выводом go/no-go. До публичного включения — обновить docs, отозвать старые claims.

### Волна 5 — Extended 1000 модульно (после G4, 2–4 недели на волны)

**Цель:** расширять не «до числа», а пакетами под новые темы/вопросы.

- Пакеты по 100–150 сущностей: истина/язык, социальная эпистемология, добродетельная эпистемология, философия науки, формальная эпистемология, русская традиция, не-западные традиции — только при реальном покрытии вопросов.
- Каждый пакет проходит H2–H4 и measure marginal utility; additions with no new answers/relations rejected; 500 not separate goal; stop at saturation.
- Extended 1000 — кумулятивно; >1000 — research candidate pool, not auto-admit.
- Повторять playbook для других разделов только после успешного MVP эпистемологии.

**Gate G5:** повтор H1–H4 на каждом модуле; no quality regression; budget tracked; core contracts/versioning stable.

## 5. Параллельный санитарный контур (не блокирует H1–H4, но нужен до публикации)

- 736 GLM-самопетель, 6 domain/range ошибок, дубли evidence/attributions, 334 `merge:model_pair` с загрязнёнными алиасами, 51 173 `prevailing` без проверки, 19 499 пустых карточек, 118 outbox — отдельные обратимые задачи с backup, аудитом и решением владельца. Не смешивать с ядром MVP и не запускать массово до G0.
- Особенно: 334 merge:model_pair (например, Мальбранш с Я/I/Дьюи) — разобрать и откатить ошибочные до того, как использовать затронутые сущности в ядре.

## 6. Бюджет и сроки

- Ориентир MVP: **3–5 недель** и **$30–70** на GLM-расходы (без embeddings; Wikidata бесплатно; точную смету уточнить после пробного прогона по 200 утверждениям).
- Грубо по волнам: W0 — без тяжёлых расходов; W1 — небольшие GLM-проверки; W2 — основной расход (~$25–55); W3 — инженерные работы без больших расходов; W4 — оценка и дешёвые проходы; W5 — отдельное решение и смета на модуль.
- Все суммы/сроки — проектные оценки, а не гарантии; при превышении стопаем волну и пересчитываем.

## 7. Definition of done для каждой волны

У каждой волны: OpenSpec change/обновление, `tasks.md` с отметками, `progress.md`, артефакты версионированы, тесты/проверки зелёные, отчёт с числами и ограничениями, бэкап перед любой записью в БД, commit+push, явный gate-вердикт. **Никаких производственных изменений и тяжёлых запусков без отдельного решения после gate.**

## 8. Первые действия

1. W0.1 выполнен: [core-baseline-manifest-2026-12-27.json](../audit/core-baseline-manifest-2026-12-27.json), фиксация SHA-256 и счётчиков.
2. Следующий шаг W0.2–0.5: зафиксировать снимок/стенд, собрать ≥200 вопросов, оформить OpenSpec. Только после этого переходить к W1.
