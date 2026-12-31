## ADDED Requirements

### Requirement: Батчевый импорт семантических векторов

Индексатор SHALL загружать jina-v3 векторы в штатный VectorStore/Qdrant пачками с id/chunk mapping и payload `paragraph_id,source_id,text_hash,active,regions,scope,lang`. Импорт SHALL быть идемпотентным и checkpoint-friendly; повторный запуск MUST NOT создавать дубли.

#### Scenario: Импорт 383600 chunks
- **WHEN** импорт завершён
- **THEN** число точек/размерность совпадают с manifest, дублей нет, integrity ok

### Requirement: Manifest покрытия и версии

Индекс SHALL иметь манифест: модель jina-v3, dimension1024, task_id, checksum/source, число active docs/chunks, отсутствующие документы и fallback policy. Манифест обновляется только новой версией.

#### Scenario: Обнаружен пропуск вектора
- **WHEN** active doc отсутствует в индексе
- **THEN** он перечислен в coverage gap и обслуживается fallback, а не считается semantic-покрытым
