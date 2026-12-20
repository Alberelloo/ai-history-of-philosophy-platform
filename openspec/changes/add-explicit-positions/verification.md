# Verification

Роли совмещены в одной сессии (`synthesis-views`): разработчик, тестировщик, ревьювер проходятся по очереди с чистого чтения артефактов. Судья — отдельная сессия (не доступна здесь; вердикт до слияния PR).

## Прогоны

| Команда | Итог |
|---|---|
| `python -m pytest -q tests/assistant/test_explicit_positions.py tests/knowledge/test_card_positions.py` | 9 passed |
| `python -m pytest -q tests/assistant` | 57 passed |
| `python -m pytest -q tests/knowledge/test_cards_redesign.py test_cards_redesign_unit.py test_card_controls.py test_card_generation_off.py` | 206 passed |
| `python -m pytest -q tests/knowledge/test_service.py` | 3 passed |
| `ruff check` (изменённые файлы) | All checks passed |
| `ruff format --check` (изменённые файлы) | 8 files already formatted |
| `lint-imports` | 3 kept, 0 broken |
| `python scripts/check_traceability.py` | 473 из 481; 8 непокрытых — pre-existing (`evaluation-datasets`, `quality-evaluation`), не относятся к изменению |
| `cd web && npm run build` | built OK |

Запуск: `PYTHONPATH=src` (глобальная editable-установка указывает на другой worktree; локальный `src` — приоритетом).

## Сценарии (сырые результаты)

- `test_term_with_several_meanings_becomes_positions`: контекст отдаёт `positions=3`, блок `positions` в промпте содержит все три значения термина.
- `test_disputed_statement_keeps_sides`: блок содержит «так считает: Вольтер», «оспаривают: Эрн», «согласие: disputed».
- `test_model_not_separating_gets_fallback`: поток содержит `{"type": "positions", "covered": false}` с 3 позициями; журнал `assistant.positions.fallback` с `positions=3`.
- `test_model_separating_positions_no_fallback`: нет события `positions`; журнал `assistant.positions.covered` с `cited>=2`.
- `test_single_position_no_block_no_fabrication`: нет блока, нет fallback/covered.
- `test_each_position_has_own_authors`: у каждой позиции свой список авторов, атрибуция не смешана.
- Карточка: `test_term_with_several_meanings_shows_positions` (3 позиции, журнал `positions=3`), `test_no_positions_when_single` (`positions=[]`, журнал `positions=0`), `test_disputed_position_keeps_sides` (`authors=[Вольтер]`, `disputed_by=[Эрн]`, `consensus=disputed`).

## Мутационная проверка ключевых правил

- **Порог 2 позиции (fallback).** В `Assistant.ask` заменить `if len(positions) >= 2:` на `if len(positions) >= 999:` → `test_model_not_separating_gets_fallback` падает (блок не приходит), `test_model_separating_positions_no_fallback` падает (нет `assistant.positions.covered`). Вернул.
- **Ось dispute.** В `positions.py` убрать ветку `conflicting` (оставить только `consensus == "disputed"`) → `test_disputed_statement_keeps_sides` (карточка) падает на отсутствии спорной позиции. Вернул.
- **Пустой блок при <2 (карточка).** В `cards.py` вернуть `positions` без отсечения `len>=2` → `test_no_positions_when_single` падает (`positions==[]`). Вернул.

## Ограничения

- CLI `openspec` на машине нет: дельта проверена чтением по формату (описание — `docs/process/openspec-workflow.md`); перенос дельт и архив — отдельной сессией со скиллами `openspec-sync-specs`/`openspec-archive-change` или после установки CLI.
- Полный `pytest -q` (~25 мин, e2e поднимают продукт) не запускался; прогнаны затронутые пакеты `tests/assistant` и карточки/сервис знаний.
- UI-тесты (Playwright) не запускались: изменение не меняет вёрстку панели, только добавляет блок; TypeScript и сборка проверены `npm run build`.
- `check_traceability.py` падает на 8 требованиях `evaluation-datasets`/`quality-evaluation` — это pre-existing пробел ветки `claude/myth-cleanup`, не связан с данным изменением.

## Судья (первый вердикт) и исправления

Блокирующий дефект: `Cards._positions` гейтил `denotes`/`conception` по типам, но `dispute` и `contrast` шли для всех типов — у персоны/труда с двумя `criticizes` появлялся блок «Разные трактовки». Исправлено:

1. `Cards._positions` теперь возвращает пусто вне `POSITION_TYPES` (`term`, `concept`, `doctrine`, `problem`, `position`, `argument`, `conception`); ось `contrast` — только между идеями (`IDEA_TYPES`), критика персоны/группы/труда отбрасывается. Для ассистента `dispute` о персоне оставлен (легитимно).
2. Сценарные тесты: `test_person_with_criticizes_has_no_positions`, `test_work_with_criticizes_has_no_positions`; положительные — уже есть (термин с 3 `denotes`, понятие с 2 `conception_of`).
3. Мелкие замечания: `authors` в `position_of` — только `asserts` (пересказ `mentions` больше не «так считает»); `conflicting(..., closed=...)` фильтрует закрытые для региона источники так же, как `position_of`; убран мёртвый `"single"` в `_positions_block`.

Прогон после исправлений: 273 passed (`tests/assistant` + карточки + `test_service.py`), `ruff check` чисто, `lint-imports` 3 kept, 0 broken.

## Оценка `claude/eval-synthesis` (PR #69) и исправления (раунд 2)

Оценка выявила: фича работает частично — 2/10 синтез-кейсов, качество просело из-за шума и таймаутов. Исправлено:

1. **Таймаут.** Позиции получаются быстрым путём `POST /internal/assistant/positions` (без тяжёлой `verification` и `recipes`); `Ontology.prepare` зовёт его отдельно и при недоступности полного контекста возвращает частичный контекст с позициями (`assistant.ontology.partial`). Спорные кейсы не теряют позиции. Тест `test_positions_survive_context_timeout`.
2. **Узкие оси и объём.** Ось `contrast` — только между идеями (критика персоны/группы/труда отбрасывается); объём позиций ограничен `MAX_POSITIONS=8` в приоритете denotes → conception → dispute → contrast. Тесты `test_person_criticizes_is_not_a_position`, `test_contrast_between_ideas_is_a_position`, `test_positions_volume_capped`.
3. **Автор-философ.** Для атрибуции источника `authors` — философ-автор через «издание → труд → автор», иначе название источника; название сохраняется в `sources`. Тест `test_source_attribution_names_author_philosopher`. Пересказ (`mentions`) в `authors` не попадает.
4. **Нет шума.** Блок компактный, релевантный; при <2 позиций блока нет.

Прогон: `tests/assistant` (63) + `tests/knowledge/test_card_positions.py` (6) + `tests/knowledge/test_service.py` (3) = 72 passed; `ruff check` чисто, `lint-imports` 3 kept, web typecheck OK.

Осталось (не блокирует): реальный точечный прогон 10 синтез-кейсов на стенде — требует живых баз и платных вызовов, в этой сессии не выполнялся.

## Оценка (раунд 2) и исправления (раунд 3)

Раунд 2: позиции доезжают 9/10, coverage 0.583, attribution 1.0, preservation 1.0, но faithfulness на синтезе 0.0 (быстрый путь отдавал позиции без опоры). Исправлено:

1. **Опора позиций (блокирующее).** Быстрый путь `positions()` теперь тянет текст подтверждающих абзацев (`paragraph_text`) и отдаёт `paragraphs`; `Ontology.prepare` в частичном контексте кладёт их в `ctx.paragraphs`, `_gather` добавляет их в `passages`, `_positions_block` ссылается на номера абзацев (`[абзацы N]`). Fallback-событие отдаёт только позиции с опорой (`evidence`); позиция без абзаца не выдаётся как подтверждённая. Тесты: `test_position_without_evidence_not_shown`, `test_positions_survive_context_timeout` (проверяет `ctx.paragraphs`).
2. **Сужение dispute.** Ось dispute теперь только о спрошенном понятии/термине (`s.subject/s.object` ∈ idea/term-ids), а не все споры сущности. Тест q004-подобный: `test_person_criticizes_is_not_a_position`.
3. **Автор-философ.** `_source_author` резолвит и когда внешний id ведёт прямо на труд; `sources` показывается только когда автор известен (без дубля названия). Тест `test_source_attribution_names_author_philosopher` (через `context`).

Прогон: `tests/assistant` + `tests/knowledge/test_card_positions.py` + `tests/knowledge/test_service.py` = 73 passed; `ruff check`/`format` чисто, `lint-imports` 3 kept. Web не менялся (сборка из раунда 2 актуальна).

Остаточный риск: резолв автора источника зависит от связей `edition_of`/`author` в данных — где их нет, честно показывается название источника; реальный замер 10 кейсов/54 вопросов не выполнялся (живые базы и платные вызовы).

## Оценка (раунд 3) и исправления (раунд 4)

Раунд 3: dispute пересужен (s003/s004 «Спиноза — атеист» без позиций), contrast-блоки шумят (s006/s008), faithfulness всё ещё ниже baseline (судья не видит блок позиций). Исправлено:

1. **Dispute.** `_dispute_relevant` теперь по главной спрошенной сущности (`ids[0]`) или по идее/термину, названному в тексте вопроса; чужие тезисы со-упомянутой персоны не тянутся. «Спиноза — атеист» снова даёт позицию (Вольтер / Основные моменты…), «категорический императив» не тянет спор Канта об истине. Fallback срабатывает и для одного спорного утверждения (`required = 1`), сохраняя разногласие. Тесты `test_disputed_statement_keeps_sides` (только «Спиноза»), `test_single_disputed_position_shown`, `test_dispute_not_pulled_for_unrelated_concept`.
2. **Contrast.** Ось включается только для явно сравнительного вопроса (`_comparative`), не по умолчанию. Тесты `test_contrast_between_ideas_is_a_position` (сравнительный) и `test_contrast_not_included_for_non_comparative`.
3. **Faithfulness.** Fallback-позиции обогащаются подписями абзацев (`_positions_payload`), а `evaluation/components.py` включает блок позиций в `answer` и его абзацы в `passages` для судьи — метрика теперь видит трактовки и их опору.

Прогон: `tests/assistant` + карточки + `test_service.py` + `tests/evaluation` = 93 passed; `ruff check`/`format` чисто, `lint-imports` 3 kept. Web не менялся.

Остаточный риск: реальный замер 10 кейсов/54 вопросов не выполнялся (живые базы, платные вызовы); резолв автора источника ограничен связями `edition_of`/`author`.




