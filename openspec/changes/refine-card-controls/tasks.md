# Tasks

Ветка `claude/cards-fixes` от `claude/epochs-fixes`. Поток S3, изменение C13. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 CARD-03/CARD-04/CARD-05, §6 C13, §7.2 S3. Роли совмещены в одной сессии; отмечено в `progress.md`.

Ограничения S3: правятся только `web/src/FullCard.tsx`, `web/src/CardPopup.tsx`, `web/src/styles/card.css`, `src/philograph/knowledge/cards.py`. `web/src/i18n/{ru,en}.ts` — аддитивно (владелец S0). Чужие файлы не правятся. Компоненты S0 (`StatusLegend`/`StatusMark`) берутся как есть.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения», три варианта), дельта `specs/entity-cards/` (MODIFIED «Разделы карточки по типу», «Пустые разделы», «Карточка персоны»), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый пункт C13 — требование или сценарий; действия проверяемы по API и DOM; фильтр и заглушка — по DOM

## 2. Сервер (разработчик)

- [x] 2.1 `src/philograph/knowledge/cards.py`: таблица `ACTIONS` и поле `actions` в ответе; у места `map` и `residents` (при непустом разделе), рецепты графа у места не показываются; у остальных типов — действия из рецептов
- [x] 2.2 Серверные тесты `tests/knowledge/test_card_controls.py`: действия места и действия идеи, событие `knowledge.card.served`

## 3. Клиент (разработчик)

- [x] 3.1 `web/src/FullCard.tsx`: действия из `actions` (`graph` — переход на `/graph/<id>[?recipe=…]`, `section` — раскрыть и прокрутить раздел), без своих правил по типу
- [x] 3.2 `web/src/CardPopup.tsx`: первое действие вместо первого рецепта (у места — «На карте»)
- [x] 3.3 `web/src/FullCard.tsx`: фильтр «Показывать только то, чего нет в учебнике» с пояснением; `[data-card-filtered-empty]`, когда фильтр скрыл все строки
- [x] 3.4 `web/src/FullCard.tsx`: компактная заглушка портрета `[data-card-portrait=empty]` (монограмма + «Изображений нет», без кадра 4:5) при отсутствии портретов
- [x] 3.5 `web/src/styles/card.css`: стили действий, пояснения фильтра, `[data-card-filtered-empty]`, компактной заглушки (высота ≤ 3rem)
- [x] 3.6 `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи действий, фильтра и пояснений (владелец S0, отмечено)

## 4. Тесты (тестировщик)

- [x] 4.1 `tests/web/test_card_controls.py`: сценарии «Действия места», «Действия идеи», «Фильтр скрыл все строки», «Компактная заглушка портрета»; инвариант «нет `[data-card-action=polemic]` у места»
- [x] 4.2 Прогоны с TMP/TEMP в `.tmp/pwtmp`

## 5. Проверки и приёмка

- [x] 5.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 5.2 `cd web && npm run build`
- [ ] 5.3 Коммиты `wip(refine-card-controls): …`
- [ ] 5.4 Вердикт судьи потока — вне этой сессии
