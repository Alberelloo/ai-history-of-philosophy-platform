# Решение

## Выбор

Рассматривались: (A) продолжить точечные `common_word`/`no_mentions`-флаги; (B) allowlist из частотного топа; (C) отдельный версионируемый name-level лексикон и ролевое курируемое ядро. Принят **C**. A/B оставили шум, потому что оценивали не все имена, не различали `name_id` и `entity_id`, а допуск сущности автоматически допускал все алиасы; при merge чужие имена наследовались.

## Модель данных (проект)

- `ontology_core_releases`: `version`, `stage`, `status`, `created_at`, `criteria`, `counts_by_role`, `decided_by`, `hash`.
- `ontology_core_members`: `release`, `entity_id`, `role`, `tier`, `rationale`, `source_refs`, `qid`, `qid_status`; один активный член на релиз.
- `mention_lexicon`: `release`, `name_id`, `entity_id`, `surface`, `normalized`, `lang`, `name_kind`, `match_mode` (`exact|lemma|approved_forms|context_only`), `status` (`candidate|approved|restricted|blocked`), `confidence`, `reason`, `decided_by_model`, `decided_at`, `provenance`.
- `mention_builds`: `build_id`, `lexicon_release`, `snapshot`, `status`, `started_at`, `finished_at`, `counts`, `policy_hash`; строки mentions получают `build_id`, `name_id`, `surface`.
- Допуск хранится на `(name_id, entity_id)` и не переносится автоматически на имена, добавленные слиянием. Новые имена всегда `candidate`/`blocked`, пока не одобрены отдельно.

## Статусы и ворота

| Tier | Размер | Условия |
|---|---|---|
| anchor (волна 0) | ~100 | must-have для золотых вопросов; персона/работа — QID или явное «нет QID»; ≥2 независимых источника/канона |
| core (MVP) | 260–320 | ролевой бюджет: person50, work32, concept90, term15, doctrine27, position+conception40, argument16, problem10, прочее10; H2–H4; ≤600 только по насыщению |
| extended | до 1000 | после G4, модульные пакеты по 100–150, замыкание рёбер, повторные H1–H4 |
| periphery | остальные | не индексируются в mentions и не попадают в assistant; только кандидаты |

Кандидат → член ядра только по явному решению с причиной/версией. `sourced`/`generated` не помечаются `verified` автоматически. Модельные проходы GLM фиксируются как модель/версия/промпт-хеш/abstain; человеческая валидация не заявляется.

## Миграция и совместимость

Старые `primary.common_word`/`no_mentions` остаются только как read-only наследие/аварийный сигнал; новые решения в JSON не пишутся. До полного gate production main и outbox не меняются. Shadow-пересчёт — в отдельной БД; переключение после G3/G4. При отсутствии lexicon-записи имя не индексируется.

## Альтернативы

Удалять сущности/утверждения отклонено: теряется материал и история. Сразу включить `all` отклонено: независимый аудит показывает риск quality/faithfulness; semantic неполон. Полная ручная разметка невозможна по решению владельца — используется GLM с default-deny, abstain и выборочным контролем.
