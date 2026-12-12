# Tasks

Ветка `claude/unify-knowledge-status-legend` от свежего `main` + коммит аудита (источник изменения). Поток S0, изменение C01. Аудит: `docs/audit/product-audit-2026-12-12.md`, §6 C01, §7.2–7.3.

Ограничения S0: правятся только `web/src/ui.tsx`, `web/src/api.ts`, `web/src/App.tsx`, `web/src/layout.ts`, `web/src/i18n/ru.ts`, `web/src/i18n/en.ts`, `web/src/styles/components.css`, `web/src/styles/tokens.css`, `src/philograph/knowledge/statements.py`. Экраны S1–S6 не трогаются: они встраивают компонент в своих изменениях. `layout.ts` и `statements.py` в этом изменении не меняются (шкала сервера уже едина).

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения» по трём критериям, 3 варианта), дельты `specs/` для `visual-design` (ADDED), `entity-cards`, `entity-catalog`, `knowledge-graph`, `epoch-context` (MODIFIED), `tasks.md`, `progress.md`
- [x] 1.2 Самопроверка дельты: каждый пункт C01 — требование или сценарий; каждый THEN наблюдаем (DOM) или помечен как интерфейсный результат без журнала; нет требования, которое нельзя проверить

## 2. Контракт и компонент (разработчик)

- [ ] 2.1 `web/src/api.ts`: `KNOWLEDGE_MARKS`, `KnowledgeMark` — единый порядок `verified, sourced, generated, disputed`
- [ ] 2.2 `web/src/ui.tsx`: `StatusLegend` (`[data-status-legend]`, пункты `[data-mark]`, ссылка `[data-status-help-link]`), `StatusHelp` (`[data-status-help]`, правило, фильтр), `StatusMark` — каноническое название статуса без локальных подписей
- [ ] 2.3 `web/src/App.tsx`: маршрут `/help/marks` — одна справка
- [ ] 2.4 `web/src/i18n/ru.ts`, `en.ts`: один объект описаний; `card.legend` и `status.legend` — один объект; «Только проверенные» и подпись фильтра одинаковы в карте и контексте; контекст показывает канонические названия
- [ ] 2.5 `web/src/styles/components.css`: классы `pg-status-legend*`, `pg-status-help*`; цвета — только токены. `tokens.css` не меняется (новых токенов нет)
- [ ] 2.6 `cd web && npm run build`

## 3. Тесты (разработчик/тестировщик)

- [ ] 3.1 `tests/web/test_status_legend.py`: справка `/help/marks` — один `[data-status-help]`, одна `[data-status-legend]`, ровно 4 пункта в порядке шкалы, канонические названия и описания; правило «модель предлагает — код проверяет»; подпись фильтра «Только проверенные»; нет второй легенды
- [ ] 3.2 Инвариант «один набор текстов»: описания пометок в легенде карточки совпадают с описаниями в справке (карточка на стенде знаний, все четыре отметки)
- [ ] 3.3 EN: та же справка на английском без русских подписей
- [ ] 3.4 Обновить ожидания `tests/web/test_epochs.py`, где статус контекста стал каноническим («По источникам», «Сгенерировано»); логику фильтра не менять
- [ ] 3.5 `pytest -q tests/web/test_status_legend.py tests/web/test_epochs.py tests/web/test_card_content.py tests/web/test_map.py`

## 4. Проверки (разработчик)

- [ ] 4.1 `ruff check .`, `ruff format --check .`
- [ ] 4.2 `lint-imports`
- [ ] 4.3 `python scripts/check_traceability.py` (новое требование `visual-design` покрыто маркером)
- [ ] 4.4 `cd web && npm run build`
- [ ] 4.5 `python scripts/visual_check.py` для `/help/marks` (1024×576, обе темы) — если стенд доступен; иначе отметить в `progress.md`

## 5. Потребители (вне S0)

- [ ] 5.1 C13 (`entity-cards`): `FullCard` использует `StatusLegend` вместо локальной
- [ ] 5.2 C28 (`entity-catalog`): на странице справочника одна общая легенда и ссылка на справку
- [ ] 5.3 C14 (`knowledge-graph`): легенда карты — общая шкала, фильтр «Только проверенные» с подписью
- [ ] 5.4 C20 (`epoch-context`): статус меткой, атрибуция отдельно (без «по источникам распространённое мнение»), общая легенда

## 6. Ревью, тесты, судья

- [ ] 6.1 Ревью диффа: нет копий текстов, нет локальных легенд в S0-файлах, нет новых токенов, `StatusMark` не принимает локальный текст
- [ ] 6.2 `verification.md` с сырыми результатами прогонов
- [ ] 6.3 Вердикт судьи; PR остаётся draft до «принято»
