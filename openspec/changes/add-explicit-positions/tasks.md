# Tasks

Ветка `claude/synthesis-views` от `claude/myth-cleanup` (54f960f). Роли совмещены в одной сессии (субагенты на глубине 1 недоступны); отмечено в `progress.md`. Не трогаем `.stack`, PR #65/#66, чужие ветки и worktrees; в `main` не пушим.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), дельты `specs/{ontology-retrieval,answer-grounding,entity-cards}/`, `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый THEN наблюдаем (API/поток/DOM) и назван журнал

## 2. Код — сервис знаний (разработчик)

- [x] 2.1 `knowledge/positions.py`: `position_of()` — позиция из утверждения (авторы/оспаривающие/статус/согласие/ссылки)
- [x] 2.2 `knowledge/assist.py`: `_positions()` по сущностям вопроса; `positions` в ответе `context()` и в событии `knowledge.assistant.context`
- [x] 2.3 `knowledge/cards.py`: `_positions()` по сущности карточки; поле `positions` в ответе и в событии `knowledge.card.served`

## 3. Код — ассистент (разработчик)

- [x] 3.1 `assistant/ontology.py`: поле `positions` в `OntologyContext`, подъём из ответа знаний
- [x] 3.2 `assistant/service.py`: передать позиции модели (блок `positions`), проверка покрытия, fallback-событие `positions`; события `assistant.positions.*`
- [x] 3.3 `prompts/__init__.py`: слот `positions` в шаблонах ответов, инструкция о явном показе и честном отказе

## 4. Код — клиент (разработчик)

- [x] 4.1 `web/src/storage.ts`: типы `OntologyPosition`, `Turn.positions`
- [x] 4.2 `web/src/AssistantPanel.tsx`: приём события `positions`, показ блока «Позиции из онтологии»
- [x] 4.3 `web/src/FullCard.tsx`: показ раздела `[data-section=positions]` «Разные трактовки»
- [x] 4.4 `web/src/i18n/{ru,en}.ts`: аддитивные ключи

## 5. Тесты (тестировщик)

- [x] 5.1 `tests/assistant/test_explicit_positions.py`: сценарные и нормативные, `@pytest.mark.req`, на fake-моделях
- [x] 5.2 `tests/knowledge/test_card_positions.py`: карточка показывает/не показывает блок
- [x] 5.3 Мутационная проверка ключевых правил (порог 2 позиции, fallback) — в `verification.md`

## 6. Документация (разработчик)

- [x] 6.1 `docs/product/vision.md`, `docs/product/system-design.md` — аддитивные примечания о явных позициях

## 7. Проверки и приёмка

- [x] 7.1 `pytest -q tests/assistant/test_explicit_positions.py tests/knowledge/test_card_positions.py` (9 passed) + регресс `tests/assistant` (57) и карточек (206)
- [x] 7.2 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py` (8 непокрытых требований — pre-existing, evaluation-datasets/quality-evaluation), `openspec validate` (CLI отсутствует — чтением)
- [x] 7.3 `cd web && npm run build`
- [x] 7.4 Коммит и push ветки `claude/synthesis-views`; ветка слита в `claude/work-cleanup` (merge)
- [x] 7.5 PR в `claude/myth-cleanup` (draft до вердикта) — PR #67; интегрируется в `work-cleanup`
