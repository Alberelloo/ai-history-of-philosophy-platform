## ADDED Requirements

### Requirement: Semantic-only режим поиска

Поиск SHALL поддерживать semantic-only режим jina-v3 dim1024 с теми же фильтрами active/scope/region и per_chapter limit, что и lexical. В semantic-only режиме кандидаты SHALL ранжироваться по cosine-векторной близости; лексический RRF-вклад MUST NOT добавляться, пока отдельный ablation не покажет его пользу.

#### Scenario: Вариант semantic-only
- **WHEN** поиск выполняется в semantic-only режиме на покрытом документе
- **THEN** учитываются только semantic-кандидаты, без lexical/priority/expansion

### Requirement: Fail-open lexical fallback

Если семантический эмбеддер/индекс недоступен или у документов нет векторов, поиск SHALL не падать и SHALL возвращать lexical-fallback с событием деградации. Документы без вектора MUST NOT удаляться из выдачи. Coverage и версия модели SHALL быть видны в health/метрике.

#### Scenario: Вектора отсутствуют у части длинных документов
- **WHEN** семантический индекс покрывает не все active docs
- **THEN** непокрытые документы доступны через lexical fallback, а отчёт показывает фактическое semantic coverage

### Requirement: Онтология выключена в этом rollout

Semantic rollout MUST NOT включать ontology priority, query expansion или ontology context; эти сигналы не подтвердили incremental H1.

#### Scenario: Включён semantic-only
- **WHEN** режим включён в shadow/staging
- **THEN** онтологические поля запроса остаются пустыми
