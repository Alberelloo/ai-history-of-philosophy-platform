# Progress

Ведёт: основная сессия (разработчик).

## Статус

- `Statements._get_many`: пакетная загрузка утверждений, атрибуций и подтверждений — сделано; `_raw` использует её.
- `Mentions`: кеш индекса названий с проверкой подписи и `warm_index()` в `knowledge.main.components` — сделано.
- `library.Internal.paragraph_text`: точечный SELECT текста блока вместо `load_document`; миграция 7 добавляет индекс `library.blocks(id)` — сделано.
- Таймауты assistant→knowledge 20 с и assistant→LLM 120 с (настраиваемые); онтология по умолчанию `none` — сделано.
- Миграция 7 применена к `.stack/stack.library.db`; 7 старых pending/running задач основной очереди закрыты с резервной копией (outbox 118 записей оставлен как операционный долг).
- Тесты: `tests/knowledge/test_service.py` (3 новых регрессии), `tests/library/test_registry.py` (1 новая) — зелёные вместе с `tests/assistant/test_explicit_positions.py`: **38 passed**.
- Ruff check/format изменённых файлов — чисто.

## Замеры

До исправления (журнал knowledge, снимок после GLM): успешные `/internal/assistant/context` — медиана ≈180 с, максимум ≈753 с; в `all` 57/64 ответов `knowledge_unavailable`; `positions_offered_share=0`.
После оптимизаций прямой HTTP-замер 54 вопросов на eval-снимке — context p95 ≈1.86 с (max ≈2.58 с), positions p95 ≈1.24 с (max ≈1.45 с), ошибок нет. В реальном прогоне run38/39 context median2.43 с/p95 4.61 с/max22.4 с, один partial-fallback, ноль skipped.

AI-судья после фикса: вопросы none→all — correctness 0.2308→0.3333, но quality 0.7179→0.4667, faithfulness 0.7436→0.6667, positions_offered 0→0.0741; синтез none→all — correctness 0.5→0.6, preservation_of_disagreement 0.75→0, coverage 0.1→0.05. Оба question-runs помечены I-7. Вывод: производительность исправлена, качество не подтверждено; `all` по умолчанию не включать. Подробный отчёт: `docs/audit/post-glm-fix-2026-12-26.md`, JSON — `docs/research/after-fix-eval-2026-12-26.json`.

Тесты: целевые 38 passed; полные tests/knowledge + tests/library: 2651 passed, 7 failed (test_polities* — Windows lock temp-файла; test_wikidata::test_user_agent... — окружение), 1 skipped. Ruff чисто.

## Известные проблемы

- Таймаут ассистента 5 с сохранён; теперь контекст укладывается в него с запасом на eval-снимке. На проде нужен замер на PostgreSQL.
- Смысловые эмбеддинги по-прежнему неполны — отдельная задача, не относится к этому изменению.
- Очередь/outbox основного стенда не диспетчеризованы; исследовательская копия eval-synthesis имеет замороженную очередь.

## Следующий шаг

Закрыть change в PR/архив после ревью; продолжить отдельными изменениями — курирование онтологии, рефакторинг таймаута/отмены брошенных context-запросов, полные эмбеддинги и калибровка судьи. Обновить docs/current-state при следующем продуктовом изменении.
