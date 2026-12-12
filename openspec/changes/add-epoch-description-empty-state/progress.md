# Progress

## Кто ведёт

Одна сессия-субагент (`s5-epochs`): роли совмещены. Судья — отдельный субагент вне сессии.

## Статус

Все пункты `tasks.md` до 4.3 закрыты; 4.4 — вне сессии.

## Что сделано

- `web/src/epochs/EpochsPage.tsx`: блок «Описание» есть у любой эпохи (и датированной, и без датировки). При `summary = null` — `data-summary-empty="true"`, «Описание появится по мере пополнения.» и подсказка, где искать контекст: блок «Контекст эпохи» ниже, справочник и карта. При наличии описания — текст; сгенерированное — с `StatusMark status="generated"` и `data-generated="true"`.
- `web/src/styles/epochs.css`: стили блока описания, заголовка и подсказки.
- `web/src/i18n/ru.ts`, `en.ts`: аддитивные ключи `epochs.description.*` (владелец S0).
- `tests/web/test_epochs.py`: «Описания ещё нет» (+ маркер `visual-design`/«Данных ещё нет»), «Сгенерированное описание помечено» (параметризовано `generated=True/False`).

## Данные

Сервер уже отдаёт `summary: {text, generated} | null` в `GET /v1/epochs` (`EpochList._build`); править `src/philograph/knowledge/epochs.py` не потребовалось. Генерация описаний — дело извлечения, не просмотра страницы.

## Проверки (сырые результаты)

- `pytest -q tests/web/test_epochs.py` — `58 passed in 91.73s`.
- `pytest -q tests/knowledge/test_epochs_list*.py` — в составе `290 passed`.
- `ruff`, `lint-imports` (3 kept / 0 broken), `check_traceability.py` (463 из 463), `npm run build` — зелёные.

## Следующий шаг

Ревью, судья потока, PR draft.
