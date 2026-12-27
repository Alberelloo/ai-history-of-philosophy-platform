# Независимая количественная инвентаризация — DeepSeek Flash, 27.12.2026

Только чтение основных БД. Главное: **основная stack.knowledge.db — состояние после GLM без экспериментов**: common_word=0, no_mentions=0, mentions=3819 у16 сущностей. Experiments are archives only.

## Библиотека и поиск
- 337 активных источников, 328 published_version; 355 версий: 328 published,20 structured,7 deferred; 4 published версии без абзацев.
- blocks 509 393; paragraph 504 391 (393 844 в опубликованных версиях); прочие: list2325, verse1574, unrendered1042, quote61.
- search.docs 395 526 (все active/public/quoting), postings 10 751 187, 455 936 терминов. 372 435 docs (94,16%) с postings; 23 091 без.
- docs и paragraph-блоки расходятся по 108/328 версий, docs больше на1682 — не доказанный дефект (list/verse/quote), но требует сверки.
- **embedded=1: 34 758**; но active jina-v3 всего **27 750 (7,02%)** документов. 7 920 hash имеют demo-embeddings; vectors_done 33 385 строк. 1 925 docs embedded=0, но вектор есть (исторические demo). 360 768 embedded=0. `embedded=1` нельзя считать покрытием активной моделью.

## Очередь/outbox
- library.outbox 328 source.published: отправлено210, **не отправлено118**.
- queue.jobs 421: done51, failed370, running0; knowledge done1/failed209, search done49/failed161. Причины — устаревшие задачи после ручных пересборок.

## Утверждения
- 90 025: sourced90 015, verified6 (все ручные), generated4.
- Модели: glm-5.4 **60 135**, claude-opus-5-5 26 118, deepseek-v4-pro2 428, main1 237, null107.
- GLM все sourced. 5 широких типов =40 059 (66,62%); influenced_by всего15 560/GLM12 772; presupposes10618/7343; opposed_to9900/7311; criticizes9870/6969; similar_to6786/5664.
- filling_runs: done401, failed645, rolled_back7, running0. GLM77=73done+2failed+2rolledback. 73 done: created68 064, dropped80 335, fragments18 930, cost $97.102912, tokens in81 764091/out21 838388.
- **Сверка:** 68 064 created −7 929 слияний =60 135 строк GLM. Чистый прирост60 125 =60 135−10 исчезнувших старых sourced (9 deepseek-v4-pro +1 claude). Причину исчезновения 10 не установили. 7 929 — вливания при дедупликации, могут быть в старые строки.
- Evidence104 955; 103 утверждения без evidence — не GLM; GLM все ≥1 (среднее1,0807). Attributions105 000, все утверждения ≥1. Сирот ссылок нет. Остаточные дубли:12 групп evidence (+12),5 групп attributions (+5). supports=1 у всех, lost=0. attributions: asserts84 882, mentions19 458, disputes660.

## Сущности и имена
- 93 429 всего: активные92 727, retired365, redirect337 (все person). Причины retired: sentence334, not_a_name19, number7, not_historical4, stopword1. 8 redirect ведут на редирект (не терминально).
- Типы: concept41450, position13837, doctrine5307, work4951, conception4658, person4244, argument4243, term3527, group2514, phenomenon2137, problem2120, idea_event1402, event1234, source511, place334, epoch258.
- names155 005: primary93 115, variant61 890; active154 635. Языки: en76346, ru73437, de1694, grc1135, fr860, la858, el306, und278, it91. У49 462 активных сущностей >1 имени (53,3%); variant+en52 226 у47 828 сущностей.
- У активных92 750 primary на92 727 сущностей: 23 place имеют по2 primary.
- Длины активных:1-56,2-91,3-5 3564,6-10 16192,11-20 51311,21-50 79268,51-100 4126,>100 27; max115.
- **Активных primary с повтором normalized: 9008 групп, 13 454 сущности.** Внутри одной сущности дублей нет — это межсущностные омонимы. 23 имени имеют2 primary.
- Авто-классы: односимвольные56 имён у49 сущностей (часть — осмысленные CJK 道/仁/德); чисто числовых активных primary0; содержат цифру711 у467; только латиница79 214 у71 452; variant+en52 226. Эвристика pymorphy дала37 сущностей/110 строк служебных, но шумный фильтр. Английский stoplist —72 сущности/184 строки, включает being/will/part/whole — нельзя удалять вслепую.

## Почему allowlist всего 135 id
Разметка была только **240 частотных primary-строк из частичного загрязнённого снимка**, не генеральная выборка: philo104, generic63, function29, proper26, unknown10, noise8. keep=philo+proper=130 названий; они совпали с **135 активными entity id**, потому что «опыт» concept→2 id, «знание» concept→3 id, «ум» concept→3 id:130+1+2+2=135. Все130 названий нашли носителей; unmatched5 — неверная трактовка, это пять дополнительных id от дублей.
- Выборка затронула245 активных сущностей (0,264%) / 579 строк их имён. **92 482 активных сущности и 154 056 их имён вообще не проверялись.**
- 92 592 исключённых = результат default-deny, а не доказанной ненужности. Нужна разметка/выделение по всему населению 92 727 сущностей/154 635 имён, с разумной стратификацией и name-level политикой.

## Упоминания (main и архивы)
- main:3819,16 сущностей,153 источника,3258 targets; paragraph3661,footnote119,heading39; только name; сирот нет.
- Архив polluted3:1 999 902 mentions, no_mentions110, common100.
- Архив allowlist-run4:429 122 mentions,256 sources,134 сущности, no_mentions92592,common100; 0 hits excluded. State done244/328, attempted245; это остановленный partial, не результат.
- backup before allowlist:3819,no_mentions110. Текущая main — БЕЗ флагов.

## Открытые проверки
- review_items12 359: open12 357 (ambiguous_link12 264, duplicate93).
- type_proposals16 765 все pending relation,5845 разных кодов; до GLM было883 предложения/1689 review.
- Итог: числа68 064/60 135 корректны, но main не имеет allowlist; сохраняются дефекты 12/5 дублей,8 redirect-на-redirect,23 double primary,10 исчезнувших старых утверждений,118 outbox,370 failed,расхождение docs/paragraph по108 версиям.
