# Progress

27.12 — подготовлен proposal/design/spec/tasks. Это только планирование W0.5: код и production-БД не изменялись, новые таблицы не создавались. Реализация ждёт отдельного apply-запроса после завершения W0.

27.12 — W1a–W1c (после явной авторизации владельца продолжать автономно): черновик 100 якорей и Wikidata-проверка QID готовы; 89 QID подтверждены, для 11 отсутствие однозначного QID задокументировано. G1 не пройден; production-схема и БД не менялись. Остаются 6 new candidates, разбор опасных алиасов/слияний и выпуск core-wave0.

27.12 — W1d: выпущен core-wave0 anchor release (100 якорей, canonical-only, 6 new candidates create). Gate G1 пройден; production-схема и БД не менялись. Начат W2.

27.12 — W2a–W2b: машинный fallback-шортлист 190 и GLM-предложение 200 добавлений (+25 reserve) записаны как кандидаты; с якорями ~300. Это не допуск: QID новых, identity, type_change, атрибуция позиций и H2–H4 ещё не проверены.

28.12 — W2c–W2g: roster исправлен, QID39 проверены, факты68 сверены с Wikidata. H2 precision0.7255 <95% — gate не пройден; 14 mismatch (part_of12, lifespan2), 12 no_wikidata_value. Нужны seed-факты и разбор расхождений; admission в production не выполнялся.
