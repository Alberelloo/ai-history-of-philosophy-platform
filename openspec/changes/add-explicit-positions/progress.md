# Progress

Ведёт субагент `synthesis-views` (роль: разработчик+тестировщик+ревьювер совмещены — субагенты на глубине 1 недоступны, роли проходятся в одной сессии с чистого чтения артефактов).

## Статус

| Пункт | Статус |
|---|---|
| 1. Предложение | сделан |
| 2. Код — знания | сделан |
| 3. Код — ассистент | сделан |
| 4. Код — клиент | сделан |
| 5. Тесты | сделан (9 новых, регресс assistant 57 / карточки 206) |
| 6. Документация | сделан (vision.md, system-design.md — аддитивно) |
| 7. Проверки и приёмка | в работе: коммит, push, PR |

## Текущий шаг

Код, тесты, документация и проверки готовы. Следующий шаг — коммит, push ветки `claude/synthesis-views`, PR в `claude/myth-cleanup` (draft).

## Интеграция в `claude/work-cleanup` (2026-12-20)

Ветка `claude/synthesis-views` (PR #67) слита в `claude/work-cleanup` (merge без конфликтов,
`src/philograph/prompts/__init__.py` объединён автоматически). Отчёты, дельты спецификаций,
код сервисов и клиента, тесты сохранены целиком.

Проверки после интеграции (совместно с `impact-evaluation`):
`check_traceability.py` — 484 из 484; `ruff check`/`format --check` и `lint-imports` чисто;
`openspec validate --all` — 83 пройдено; `tsc --noEmit` (клиент) — 0 ошибок;
`pytest tests/assistant` — 59 passed; `pytest tests/knowledge/test_card_positions.py
tests/knowledge/test_cards_redesign_unit.py tests/knowledge/test_mentions_cards.py` — 59 passed.

## Известные проблемы

- `check_traceability.py` падал на 8 pre-existing требованиях `evaluation-datasets`/`quality-evaluation`
  (ветка `claude/myth-cleanup`): спеки `impact-evaluation` (PR #64) без тестов (PR #65). После слияния
  `claude/impact-pilot` в `work-cleanup` тесты пришли, проверка зелёная — к изменению не относится.
- CLI `openspec` отсутствует: дельта проверена чтением; архив/перенос дельт — отдельной сессией.

## Вердикт судьи и исправления (раунд 1)

Блокирующий дефект карточек устранён: `Cards._positions` теперь гейтит `dispute`/`contrast` тем же множеством типов (`POSITION_TYPES`) и отсекает контраст с персонами/группами/трудами (`IDEA_TYPES`); для ассистента dispute о персоне оставлен. Добавлены сценарные тесты персоны и труда с `criticizes`; `authors` — только `asserts`; `conflicting(..., closed=...)` фильтрует регион; убран мёртвый `"single"`. Спека `entity-cards` дополнена нормативным правилом и сценарием. Прогон: 273 passed, ruff/lint-imports чисто. PR #67 остаётся draft.
