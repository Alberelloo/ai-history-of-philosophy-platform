# Progress

## Кто ведёт

Одна сессия-субагент (`s6-assistant`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии.

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.4, 3.1–3.2, 4.1–4.3 закрыты. 4.4 — судья потока, вне сессии. `skip_specs: true`: дельт `specs/` нет.

## Что сделано

- `config/llm.demo.yaml`:
  - `fake_reply` демо-ответа — без пути к конфигу: «Демонстрационный ответ: он опирается на первый найденный абзац [1].»;
  - `fake_rules` для `card.description` по блоку `name`: отдельные описания Канта, Юма, Локка, Лейбница; остальным — общее нейтральное описание из `fake_replies`.
- `demo/textbook.html`: сноска вместо `https://example.org/tabula-rasa` ведёт на `https://ru.wikipedia.org/wiki/Tabula_rasa`.
- `tests/e2e/test_site.py`: ожидание ссылки сноски обновлено (e2e не запускался точечно: нужен поднятый продукт).
- `sources/catalog.yaml`: у анонимных статей пустой список авторов (см. C27).

## Проверки (сырые результаты)

- `Select-String -Path config/llm.demo.yaml -Pattern 'config/llm|example\.org|Настоящая модель'` → пусто.
- `Select-String -Path demo/* -Pattern 'config/llm|example\.org|Настоящая модель'` → пусто.
- `Select-String -Path sources/catalog.yaml -Pattern 'example\.org|Без подписи'` → только прозаическое «статья без подписи» в `evidence`/`note` отклонённых записей; как имени автора нет.
- Проверка фальшивого провайдера (временный скрипт, `.tmp/check_demo.py`): `card.description` для Канта, Локка, Лейбница, Юма и Платона даёт четыре разных описания и одно общее — правила `fake_rules` работают.
- `python -m philograph.library.catalog validate` → `ошибок: 0, предупреждений: 6`.
- `ruff check .` — All checks passed; `ruff format --check .` — 944 files already formatted; `lint-imports` — 3 kept, 0 broken; `python scripts/check_traceability.py` — 463 из 463; `cd web && npm run build` — собрано.

## Известные проблемы

- `demo/textbook.html` не входит в §7.2, но не закреплён ни за одним потоком; правка нужна C29 и отмечена в `tasks.md`.
- `tests/e2e/test_site.py` не прогнан: e2e требует поднятого продукта; правка — только ожидаемый адрес ссылки.
- Изменение не поведенческое, спек нет (`skip_specs`).

## Следующий шаг

Ревью, судья потока, PR draft; e2e — на общем прогоне.
