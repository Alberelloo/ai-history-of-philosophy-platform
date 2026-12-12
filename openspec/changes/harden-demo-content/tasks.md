# Tasks

Ветка `claude/assistant-fixes` от `claude/cards-fixes`. Поток S6, изменение C29. Аудит: `docs/audit/product-audit-2026-12-12.md`, §3 X-01, §6 C29, §7.2 S6, §8 п. 8. `skip_specs: true`: это данные и демо-промпты, не поведение продукта. Роли совмещены в одной сессии; отмечено в `progress.md`.

## 1. Предложение (разработчик)

- [x] 1.1 `proposal.md`, `design.md` («Выбор решения»), `tasks.md`, `progress.md`; `.openspec.yaml` с `skip_specs: true`; дельт `specs/` нет
- [x] 1.2 Самопроверка: ни один пункт X-01 не требует дельты поведения

## 2. Данные и демо-тексты (разработчик)

- [x] 2.1 `config/llm.demo.yaml`: нейтральный `fake_reply` без пути к конфигу
- [x] 2.2 `config/llm.demo.yaml`: `fake_rules` для `card.description` — разные описания Канта, Юма, Локка, Лейбница; нейтральное — остальным (`fake_replies`)
- [x] 2.3 `demo/textbook.html`: сноска без `example.org` — живая ссылка на статью о «чистой доске»
- [x] 2.4 `sources/catalog.yaml`: у анонимных статей пустой список авторов (без «Без подписи»); см. C27

## 3. Тесты (тестировщик)

- [x] 3.1 `tests/e2e/test_site.py`: ожидание ссылки сноски обновлено под живую ссылку (e2e не запускается точечно; правка согласована со спекой C29)
- [x] 3.2 Проверка отсутствия `config/llm.yaml` и `example.org` в демо-текстах — `Select-String` по `config/llm.demo.yaml`, `demo/`, `sources/catalog.yaml` (сырой вывод в `progress.md`)

## 4. Проверки и приёмка

- [x] 4.1 `ruff check .`, `ruff format --check .`, `lint-imports`, `python scripts/check_traceability.py`
- [x] 4.2 `cd web && npm run build` — демо-тексты клиент не меняют, но сборка общая
- [x] 4.3 Коммиты `wip(harden-demo-content): …`
- [ ] 4.4 Вердикт судьи потока — вне этой сессии
