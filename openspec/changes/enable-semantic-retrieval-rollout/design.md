# Решение

## Выбор

Рассмотрены: lexical-only (baseline0.1929); hybrid RRF lexical+semantic (0.2874); semantic-only (0.3228). Для rollout выбран **semantic-only** как лучший H1; hybrid оставить как возможный будущий вариант, не default. Онтология запрещена к включению, пока не будет отдельного положительного increment.

## Runtime

Локальный DirectML оказался нестабильным: многократные `GetDeviceRemovedReason`/device lost после часов работы. Исследовательский индекс собран батчевым путём с checkpoint и восстановлением из оригинального Qdrant; для продукта нужен отдельный embedding worker (CPU/batch или внешний шлюз), не блокирующий процесс поиска. CPU дал ~0.42–0.6 docs/s на длинных документах и стабильно завершил досчёт.

## Покрытие и fallback

Research-покрытие:376160/395526 active docs=95.10%,383600 chunks dim1024, integrity bad0.19366 long docs без векторов. В production-кандидате semantic-кандидаты ограничены доступными векторами; для непокрытых абзацев/документов поиск обязан fallback-ить на lexical (или заранее завершить их индексацию). Нельзя произвольно удалять непокрытые документы. Coverage manifest/версия модели фиксируются вместе с индексом.

## Shadow и production gate

Shadow-прогон: semantic-only retrieval на том же snapshot, замер latency/error rate, candidate coverage, отсутствие пустых ответов из-за пропущенных векторов. Только после успешного R2-отчёта — отдельный production gate. H5 уже положительный для coverage, но с оговоркой по conditional-качеству; production rollout должен сохранить мониторинг этих метрик.
