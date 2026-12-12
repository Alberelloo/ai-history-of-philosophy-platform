# Progress

## Кто ведёт

Одна сессия-субагент (`s6-assistant`): роли разработчика, тестировщика и ревьювера совмещены. Судья — отдельный субагент вне сессии.

## Статус

Пункты `tasks.md` 1.1–1.2, 2.1–2.3, 3.1, 4.1–4.4 закрыты. 4.5 — судья потока, вне сессии.

## Что сделано

- `web/src/SettingsPage.tsx`: в разделе «Ответы ассистента» — пояснение `[data-settings-modes]`, что генерация и «только по источникам» независимы и что делает каждая; строка `[data-settings-modes-current]` с текущим сочетанием. Раздел `sources` переименован в «Область по умолчанию» с ведущим текстом «карточки, граф и ассистент».
- `web/src/i18n/{ru,en}.ts`: аддитивные ключи `settings.modesIndependent`, `settings.modesSummary`, `settings.defaultScope`, `settings.defaultScopeLead`, `settings.defaultScopeLabel`.
- Выбран вариант Б (`design.md`): один сегмент «Генерация / Только источники» отвергнут — генерация действует на карточки и граф, а не только на ответы.

## Проверки (сырые результаты)

- `pytest -q tests/web/test_scope.py tests/web/test_settings_modes.py` → `8 passed in 5.31s` (3 теста — этого изменения).
- `ruff check .` — All checks passed; `ruff format --check .` — 944 files already formatted.
- `lint-imports` — 3 kept, 0 broken.
- `python scripts/check_traceability.py` — 463 из 463.
- `cd web && npm run build` — собрано.

## Известные проблемы

- Пояснение — текст, а не структура: две настройки остаются на экране. Это осознанно (см. `design.md`).
- События журнала у настройки нет: требование чисто визуальное (записано здесь по `working-principles.md` 3.3).

## Следующий шаг

Ревью, судья потока, PR draft.
