## ADDED Requirements

### Requirement: Стабильный embedding worker

Семантические embeddings SHALL вычисляться отдельным worker/process с retry/checkpoint и ограничением батча; потеря DirectML-устройства MUST NOT ронять процесс HTTP-поиска. Health SHALL различать semantic available/degraded и lexical fallback.

#### Scenario: GPU device removed
- **WHEN** DirectML вернул ошибку устройства
- **THEN** поиск продолжает отвечать lexical-fallback, worker перезапускается, прогресс сохранён
